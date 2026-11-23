#!/usr/bin/env bash
# Liefert den Abgabedienst nach /srv/compete/app, richtet seine Python-Umgebung nach
# service/requirements.txt ein und startet compete-web neu, dazu compete-mod (die Moderationsseite,
# DEVELOPMENT_PLAN.md §22), sobald die Rolle diese Unit eingerichtet hat. Der Worker ist eine
# Oneshot-Unit und nimmt den neuen Stand beim nächsten Lauf. Benutzer, Units, Caddy und der Schlüssel des Workers
# gehören dem Server-Repo (~/files/work/server, Rolle compete); dieses Skript fasst nichts davon an
# und nie den Zustand des Dienstes (Zähler, Hauptbuch, Warteschlange).
# Jeder echte Lauf braucht die Zustimmung des Eigentümers, zuerst immer der Probelauf.
#
# Geliefert wird eine Positivliste (tools/app_files.py), nicht das Depot: Die verborgenen Labels
# stehen nicht darauf und kommen nicht darauf.
#
# Alle Schritte laufen über eine einzige SSH-Verbindung: `ufw limit` zählt neue Verbindungen auf
# Port 22 und weist die dritte ab (hainrich2, 2026-11-16). Scheitert ein Schritt, sagt die letzte
# Zeile, was schon auf dem Server liegt.
#
# Umgebung:
#   VPS_HOST   user@<server>, in der gitignorten site/deploy.local.env
#   VPS_APP    /srv/compete/app
#   VPS_VENV   /srv/compete/venv
#   VPS_UV     uv auf dem Server. Die Rolle legt es als festgenageltes Binary von Astral nach
#              /usr/local/bin (Server-Repo, seit 2026-11-19; vorher per pipx unter
#              ~admin/.local/bin). Es läge damit auch im Pfad; der volle Pfad bleibt eindeutiger.
#   DRY_RUN=1  zeigt, was rsync täte; lädt nichts hoch, installiert nichts, startet nichts neu.
#              Jeder andere Wert wird abgelehnt: DRY_RUN=0 wäre sonst auch ein Probelauf.
set -euo pipefail
cd "$(dirname "$0")/.."

case "${DRY_RUN-}" in
  '' | 1) ;;
  *)
    echo "deploy-app.sh: DRY_RUN kennt nur den Wert 1. Für den echten Lauf die Variable weglassen (env -u DRY_RUN)." >&2
    exit 2
    ;;
esac

# A VPS_HOST from the environment wins over the file: a run aimed at a test machine must not
# land on the server because the file says so (found by the server session, 2026-11-23).
given_host=${VPS_HOST-}
[ -f site/deploy.local.env ] && . site/deploy.local.env
VPS_HOST=${given_host:-${VPS_HOST-}}
VPS_HOST=${VPS_HOST:?VPS_HOST=user@host in site/deploy.local.env setzen}
VPS_APP=${VPS_APP:-/srv/compete/app}
VPS_VENV=${VPS_VENV:-/srv/compete/venv}
VPS_UV=${VPS_UV:-/usr/local/bin/uv}

out=$(mktemp -d)
ctl=$(mktemp -d)
# Der erste Aufruf öffnet die Verbindung, alle weiteren nehmen sie über den Socket.
SSH=(ssh -o ControlMaster=auto -o "ControlPath=$ctl/v" -o ControlPersist=30)
schritt='Zusammenstellen'
lage='nichts übertragen'
# was auf dem Server liegt, falls der nächste Schritt scheitert; im Probelauf ändert sich dort nichts
stand() { if [ -n "${DRY_RUN-}" ]; then lage='Probelauf, auf dem Server ist nichts verändert'; else lage=$1; fi; }
ende() {
  local status=$?
  "${SSH[@]}" -O exit "$VPS_HOST" 2>/dev/null || true
  rm -rf "$out" "$ctl"
  [ "$status" -eq 0 ] || echo "deploy-app.sh: gescheitert bei „$schritt“ (Status $status): $lage." >&2
}
trap ende EXIT

uv run --frozen python tools/app_files.py --copy "$out"

schritt='Verbindung'
lage='nichts übertragen. Bei „Connection refused“ ist es fast immer ufw limit: eine Minute warten, nicht nachproben'
"${SSH[@]}" "$VPS_HOST" true

echo "deploy-app.sh: $out -> $VPS_HOST:$VPS_APP${DRY_RUN:+ (Probelauf)}"
schritt='Code'
stand 'der Code kann halb übertragen sein, compete-web läuft mit dem alten weiter: noch einmal starten'
# Kanonische Zeile aus Playbook §3.10: --chmod ohne --no-perms, kein grep hinter rsync.
rsync -a -e "${SSH[*]}" --chmod=D755,F644 --delete --itemize-changes ${DRY_RUN:+--dry-run} "$out/" "$VPS_HOST:$VPS_APP/"

if [ -n "${DRY_RUN-}" ]; then
  echo "deploy-app.sh: compete-web ist $("${SSH[@]}" "$VPS_HOST" systemctl is-active compete-web || true), im Probelauf keine Installation und kein Neustart"
  exit 0
fi

schritt='Python-Umgebung'
stand "der Code ist übertragen, die Umgebung $VPS_VENV vielleicht nicht vollständig, compete-web läuft mit dem alten Stand weiter: noch einmal starten"
# Das Python des Systems, nie ein nachgeladenes; installiert wird nur, was mit seinem Hash in
# service/requirements.txt steht, und nur als fertiges Rad (--no-build): Dieser Schritt läuft als
# admin, und beim Bauen eines Quellpakets liefe fremder Code mit dessen Rechten.
# Danach muss sich der Dienst mit genau dieser Umgebung laden lassen.
"${SSH[@]}" "$VPS_HOST" "set -eu
  export UV_PYTHON_DOWNLOADS=never
  '$VPS_UV' venv --quiet --allow-existing --python /usr/bin/python3 '$VPS_VENV'
  '$VPS_UV' pip sync --quiet --require-hashes --no-build --python '$VPS_VENV/bin/python' '$VPS_APP/service/requirements.txt'
  cd '$VPS_APP' && PYTHONDONTWRITEBYTECODE=1 '$VPS_VENV/bin/python' -c 'import service.app, service.mod, service.score, service.web, service.worker'"

schritt='Neustart'
stand "Code und Umgebung sind übertragen, aber compete-web ist nicht neu gestartet oder läuft nicht stabil: ssh $VPS_HOST sudo systemctl restart compete-web"
# Die Unit ist vom Typ simple mit Restart=always: Ein Prozess, der beim Start stirbt, sieht
# zwischendurch aktiv aus. Die Zahl der automatischen Neustarts verrät ihn.
"${SSH[@]}" "$VPS_HOST" 'sudo systemctl restart compete-web && sleep 5 && systemctl is-active --quiet compete-web && [ "$(systemctl show -p NRestarts --value compete-web)" = 0 ]'
echo 'deploy-app.sh: compete-web neu gestartet, nach fünf Sekunden aktiv und ohne automatischen Neustart'

schritt='Neustart der Moderationsseite'
stand "Code und Umgebung sind übertragen, compete-web läuft neu, aber compete-mod ist nicht neu gestartet oder läuft nicht stabil: ssh $VPS_HOST sudo systemctl restart compete-mod"
# Die Unit gibt es erst, wenn die Rolle sie eingerichtet hat (und admin sie neu starten darf).
# Bis dahin ist hier nichts zu tun; danach gilt dieselbe Probe wie oben.
if "${SSH[@]}" "$VPS_HOST" 'systemctl cat compete-mod >/dev/null 2>&1'; then
  "${SSH[@]}" "$VPS_HOST" 'sudo systemctl restart compete-mod && sleep 5 && systemctl is-active --quiet compete-mod && [ "$(systemctl show -p NRestarts --value compete-mod)" = 0 ]'
  echo 'deploy-app.sh: compete-mod neu gestartet, nach fünf Sekunden aktiv und ohne automatischen Neustart'
else
  echo 'deploy-app.sh: compete-mod gibt es auf dem Server noch nicht, die Moderationsseite ist geliefert, aber nicht gestartet'
fi

schritt='Lauf des Ziehens'
stand "Code und Umgebung sind uebertragen und die Dienste laufen neu, aber das Ziehen ist nicht gelaufen: ssh $VPS_HOST sudo systemctl start compete-draw"
# Das Ziehen (service/draw.py, DEVELOPMENT_PLAN.md §40) holt zuerst nach, was ein frueherer Lauf
# halb liess, und fuehrt dann die Auftraege der Moderationsseite aus. Ohne beides tut es nichts.
# Die Unit gibt es erst, wenn die Rolle sie eingerichtet hat.
if "${SSH[@]}" "$VPS_HOST" 'systemctl cat compete-draw >/dev/null 2>&1'; then
  "${SSH[@]}" "$VPS_HOST" 'sudo systemctl start compete-draw'
  echo 'deploy-app.sh: compete-draw ist einmal gelaufen'
else
  echo 'deploy-app.sh: compete-draw gibt es auf dem Server noch nicht, neue Durchlaeufe zieht dort niemand'
fi

schritt='Lauf des Bewerters'
stand "Code und Umgebung sind uebertragen und die Dienste laufen neu, aber der Bewerter ist nicht gelaufen: ssh $VPS_HOST sudo systemctl start compete-score"
# Der Bewerter (service/score.py, DEVELOPMENT_PLAN.md §24) schreibt die Seiten des Wettbewerbs.
# Nach neuem Code laeuft er einmal, damit sie mit diesem Code geschrieben sind. Die Unit gibt
# es erst, wenn die Rolle sie eingerichtet hat.
if "${SSH[@]}" "$VPS_HOST" 'systemctl cat compete-score >/dev/null 2>&1'; then
  "${SSH[@]}" "$VPS_HOST" 'sudo systemctl start compete-score'
  echo 'deploy-app.sh: compete-score ist einmal gelaufen'
else
  echo 'deploy-app.sh: compete-score gibt es auf dem Server noch nicht, bewertet wird dort nicht'
fi
