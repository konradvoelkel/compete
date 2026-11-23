#!/usr/bin/env bash
# Liefert den fertig gebauten Baum per rsync in den Docroot des Servers. Caddy, Name, Kopfzeilen
# und Zertifikat gehören dem Server-Repo (~/files/work/server, Rolle compete), dieses Skript
# liefert nur Dateien. Es baut nicht selbst: Hochgeladen wird genau der Baum, der geprüft wurde.
# Jeder echte Lauf braucht die Zustimmung des Eigentümers.
#
# Umgebung:
#   VPS_HOST      user@<server>, in der gitignorten site/deploy.local.env
#   VPS_WWW       /srv/compete/www
#   COMPETE_OUT   der gebaute Baum, Vorgabe dist/
#   DRY_RUN=1     zeigt, was rsync täte, lädt nichts hoch
set -euo pipefail
cd "$(dirname "$0")"
# A VPS_HOST from the environment wins over the file: a run aimed at a test machine must not
# land on the server because the file says so (found by the server session, 2026-11-23).
given_host=${VPS_HOST-}
[ -f ./deploy.local.env ] && . ./deploy.local.env
VPS_HOST=${given_host:-${VPS_HOST-}}
VPS_HOST=${VPS_HOST:?VPS_HOST=user@host in site/deploy.local.env setzen}
VPS_WWW=${VPS_WWW:-/srv/compete/www}
out=${COMPETE_OUT:-../dist}

# --delete gegen einen leeren oder halben Baum leert den Docroot.
for f in index.html robots.txt; do
  if [ ! -f "$out/$f" ]; then
    echo "deploy.sh: $out/$f fehlt, erst bauen" >&2
    exit 1
  fi
done

echo "deploy.sh: $out -> $VPS_HOST:$VPS_WWW${DRY_RUN:+ (Probelauf)}"
# Kanonische Zeile aus Playbook §3.10: --chmod ohne --no-perms, kein grep hinter rsync.
rsync -a --chmod=D755,F644 --delete --itemize-changes ${DRY_RUN:+--dry-run} "$out/" "$VPS_HOST:$VPS_WWW/"
