"""The submit service (DEVELOPMENT_PLAN.md §19).

Two processes, as in §15.5.3: `service.web` takes the form and holds neither a key nor a way out;
`service.worker` turns what is queued into commits in the submissions repository and is the only
one that talks to the outside. Beside them `service.mod`, the moderation page, and
`service.score`, the one process on the server that reads the labels (§24); the other three
never see one.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

# polars and numpy's OpenBLAS each start threads by the number of CPUs when they are loaded, and
# a unit on the server may only have so many tasks: at that limit polars does not refuse a
# request, it panics and the process is gone (DEVELOPMENT_PLAN.md §24.10). The files here have a
# few thousand rows, and one thread checks one as fast as sixteen do. Both libraries read their
# variable once, when they are loaded, so this stands before anything of the service imports
# them. What the unit sets itself wins.
THREADS = {"POLARS_MAX_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
for _name, _value in THREADS.items():
    os.environ.setdefault(_name, _value)
