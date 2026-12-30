"""Register the example forms for real, in a demo folder: configs/ is not touched.

    run.bat demo-register            all examples in register/examples/
    run.bat demo-register table      only example_table.xlsx

Uses Claude (a few calls per form) and the live websites. Files stay in
data/demo/register-<time>/<example>/.
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime

from demo_site import folders

from datacapture import settings
from datacapture.cli import main as cli


def main() -> int:
    wanted = sys.argv[1:]
    forms = [p for p in sorted((settings.REGISTER_DIR / "examples").glob("*.xlsx"))
             if not wanted or any(w in p.stem for w in wanted)]
    base = settings.DATA_DIR / "demo" / datetime.now().strftime("register-%Y-%m-%d_%H%M%S")
    registered, failed = settings.SOURCE_DIR, 0
    for form in forms:
        folders(base / form.stem)
        for path in registered.glob("*.yaml"):          # the patterns to learn from
            shutil.copy(path, settings.SOURCE_DIR)
        failed += cli(["register", str(form)]) != 0
    print(f"files: {base}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
