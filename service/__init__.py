"""The submit service (DEVELOPMENT_PLAN.md §19).

Two processes, as in §15.5.3: `service.web` takes the form and holds neither a key nor a way out;
`service.worker` turns what is queued into commits in the submissions repository and is the only
one that talks to the outside. Nothing here ever sees a label: scoring is tools/moderate.py, on
the owner's machine.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))
