"""What happens to one submitted form (DEVELOPMENT_PLAN.md §19.2).

In this order, and the order is the rule about what counts (§4.2):

1. Read the form. What is not a form is refused and counted against nobody. The same goes for a
   form without the consent to the terms of use: nothing of it is looked at, let alone kept.
2. Take the team name. Without a valid one there is nobody to count against.
3. Count one attempt of this team today, or refuse: ten a day.
4. Check the caps and the CSV's form -- the same check_submission() the scoring uses, against
   the competition's contract (tools/contract.py), never a parser of the service's own (§2,
   §13.6). A refusal here keeps its count.
5. Ask the competition for room: today's 500, the 1000, the bytes. A refusal here is not about
   the file, so the attempt is given back.
6. Hand the submission to the worker's queue.
"""

from __future__ import annotations

import datetime as dt
import secrets
import zoneinfo
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import rules
import sitelib
from sitelib import Problem, Site, t

from service import competitions, multipart, shape, teams
from service.store import Store


@dataclass(frozen=True)
class Response:
    status: int
    html: str


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def as_text(data: bytes) -> bool:
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def read_code(
    parts: list[multipart.Part],
) -> tuple[dict[str, bytes], list[Problem]]:
    """The files of code/: flat, a positive list of names, text only, no archives, no weights."""
    files: dict[str, bytes] = {}
    problems: list[Problem] = []
    seen: set[str] = set()
    for part in parts:
        # A part without a file name was refused before this is called; "" is no name either.
        name = part.filename or ""
        shown = name[:60]
        if not shape.code_name_ok(name):
            problems.append(Problem("sub.code.name", {"name": shown}))
        elif name.lower().endswith(rules.REFUSED_SUFFIXES):
            problems.append(Problem("sub.code.type", {"name": shown}))
        elif name.casefold() in seen:
            problems.append(Problem("sub.code.twice", {"name": shown}))
        elif not as_text(part.data):
            problems.append(Problem("sub.code.binary", {"name": shown}))
        else:
            seen.add(name.casefold())
            files[f"code/{name}"] = part.data
    if len(parts) > rules.CODE_FILES_MAX:
        problems.append(Problem("sub.code.count", {"n": rules.CODE_FILES_MAX}))
    if sum(len(part.data) for part in parts) > rules.CODE_MAX:
        problems.append(
            Problem("sub.code.big", {"kb": rules.kb(rules.CODE_MAX)})
        )
    return files, problems


class App:
    def __init__(
        self,
        store: Store,
        site: Site,
        now: Any = utc_now,
        folder: Path | None = None,
    ) -> None:
        self.store = store
        self.site = site
        self.now = now
        # Where the competitions made on the moderation page lie (service/competitions.py,
        # §43.7). Read again for every submission: one that was switched on takes submissions
        # from that moment, one that was switched off no more.
        self.folder = folder
        self.zone = zoneinfo.ZoneInfo(rules.DAY_ZONE)

    @property
    def competitions(self) -> dict[str, Any]:
        """Every competition the site shows, by slug. Each brings its contract; the service
        checks a file's form against it and never holds a label."""
        return {
            contest.slug: contest
            for contest in competitions.every(self.folder, public_only=True)
        }

    def too_large(self, slug: str) -> Response | None:
        """The answer to a body nobody read because it was over the limit. The page language is
        the competition's first: which one was asked for is inside the body."""
        module = self.competitions.get(slug)
        if module is None:
            return None
        competition = module.COMPETITION
        lang = competition.languages[0]
        html = sitelib.result_page(
            self.site,
            competition=competition,
            lang=lang,
            accepted=False,
            lines=[t(lang, "result.rejected")],
            problems=[
                Problem("sub.toolarge", {"kb": rules.kb(rules.BODY_MAX)})
            ],
        )
        return Response(413, html)

    def submit(
        self,
        slug: str,
        content_type: str,
        body: bytes,
        fetched: str | None = None,
    ) -> Response | None:
        """Answer one POST. None for a competition that does not exist.

        *fetched* is the browser's Sec-Fetch-Site. A browser says where the form stood, and one
        that stood on another page is refused before anything is read or counted: else any page
        could use its visitors' browsers to spend a team's submissions of the day. A client
        that sends no such header (curl, a script) is not a browser on another page, and goes
        on (DEVELOPMENT_PLAN.md §42.3 Nr. 30)."""
        module = self.competitions.get(slug)
        if module is None:
            return None
        competition = module.COMPETITION
        lang = competition.languages[0]

        def answer(
            status: int,
            lines: list[str],
            problems: Sequence[Problem] = (),
            accepted: bool = False,
        ) -> Response:
            html = sitelib.result_page(
                self.site,
                competition=competition,
                lang=lang,
                accepted=accepted,
                lines=lines,
                problems=problems,
            )
            return Response(status, html)

        def refuse(
            status: int, problems: list[Problem], counted: bool = False
        ) -> Response:
            lines = [t(lang, "result.rejected")]
            return answer(
                status,
                lines
                + (
                    [t(lang, "result.counted", n=rules.TEAM_PER_DAY)]
                    if counted
                    else []
                ),
                problems,
            )

        # 0. where the form stood
        if fetched is not None and fetched != "same-origin":
            return refuse(403, [Problem("sub.foreign")])

        # 1. the form
        try:
            parts = multipart.parse(content_type, body)
        except multipart.BadRequest:
            return refuse(400, [Problem("sub.request")])
        fields: dict[str, list[multipart.Part]] = {}
        for part in parts:
            # A file input nothing was chosen in arrives as an empty part with an empty file name.
            if part.filename != "":
                fields.setdefault(part.name, []).append(part)
        asked = [p for p in fields.get("lang", []) if p.filename is None]
        if (
            asked
            and asked[-1].data.decode("ascii", "replace")
            in competition.languages
        ):
            lang = asked[-1].data.decode("ascii")

        known = {"lang", "team", "terms", "submission", "code", "environment"}
        single = {
            name: fields.get(name, [])
            for name in ("team", "terms", "submission", "environment")
        }
        if set(fields) - known or any(
            len(found) > 1 for found in single.values()
        ):
            return refuse(400, [Problem("sub.request")])
        team_field = single["team"][0] if single["team"] else None
        if (
            team_field is None
            or team_field.filename is not None
            or any(p.filename is None for p in fields.get("code", []))
        ):
            return refuse(400, [Problem("sub.request")])

        # The consent: the checkbox of the form carries the wording it stands under. Without it,
        # or with the wording of another day, nothing further is read.
        agreed = [p.data for p in single["terms"] if p.filename is None]
        if agreed != [rules.TERMS_VERSION.encode("ascii")]:
            return refuse(
                422, [Problem("sub.terms", {"version": rules.TERMS_VERSION})]
            )

        # 2. the team
        try:
            raw_team = team_field.data.decode("utf-8")
        except UnicodeDecodeError:
            return refuse(400, [Problem("sub.request")])
        shown, team, problems = teams.normalise(raw_team)
        if problems:
            return refuse(422, problems)

        # 3. one of the team's ten
        received = self.now().astimezone(dt.UTC).replace(microsecond=0)
        day = received.astimezone(self.zone).date().isoformat()
        left = self.store.reserve(slug, team, day)
        if left is None:
            return refuse(
                429, [Problem("sub.quota.team", {"n": rules.TEAM_PER_DAY})]
            )

        # 4. caps and shape
        files: dict[str, bytes] = {}
        named = (
            ("submission", "submission.csv", rules.CSV_MAX),
            ("environment", "UMGEBUNG.md", rules.ENVIRONMENT_MAX),
        )
        for name, stored_as, cap in named:
            for part in single[name]:
                if part.filename is None:
                    problems.append(Problem("sub.request"))
                elif len(part.data) > cap:
                    problems.append(
                        Problem(
                            "sub.big", {"name": stored_as, "kb": rules.kb(cap)}
                        )
                    )
                elif name != "submission" and not as_text(part.data):
                    problems.append(
                        Problem("sub.code.binary", {"name": stored_as})
                    )
                else:
                    files[stored_as] = part.data
        if not single["submission"]:
            problems.append(Problem("sub.csv.missing"))
        code, code_problems = read_code(fields.get("code", []))
        files.update(code)
        problems += code_problems

        sid = f"{received:%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"
        # The CSV is read whenever there is one of a size worth reading, also when something else
        # is already wrong: whoever submits should see everything at once, not one thing per try.
        if "submission.csv" in files:
            self.store.stage(sid, files)
            problems += module.check_submission(files["submission.csv"])
        if problems:
            self.store.discard(sid)
            return refuse(422, problems, counted=True)

        # 5. room in the competition
        size = sum(len(data) for data in files.values())
        refusal = self.store.accept(
            sid=sid,
            slug=slug,
            team=team,
            shown=shown,
            received=received.isoformat(),
            day=day,
            size=size,
        )
        if refusal:
            self.store.discard(sid)
            self.store.release(slug, team, day)
            number = (
                {"n": rules.ALL_PER_DAY} if refusal == "sub.quota.day" else {}
            )
            return refuse(
                507 if refusal == "sub.full" else 429,
                [Problem(refusal, number)],
            )

        # 6. the queue
        self.store.enqueue(
            sid,
            {
                "competition": slug,
                "id": sid,
                "team": shown,
                "key": team,
                "received": received.isoformat(),
                "terms": rules.TERMS_VERSION,
                "bytes": size,
                "files": sorted(files),
            },
        )
        lines = [
            t(
                lang,
                "result.accepted",
                team=shown,
                time=module.fmt_time(received.isoformat(), lang),
            ),
            t(lang, "result.left", n=left),
        ]
        return answer(200, lines, accepted=True)
