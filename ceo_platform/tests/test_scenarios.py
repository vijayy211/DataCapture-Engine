"""Each demo must end the way the platform says it ends."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data.scenarios import ALL                      # noqa: E402
from services.engine import Box, settings           # noqa: E402


@pytest.mark.parametrize("key", ALL)
def test_scenario(key):
    case = ALL[key]
    box = Box(f"test_{key}", "tests")
    box.reset()
    folder = settings.SOURCE_DIR
    box.register(case.source, case.yaml)
    box.site = case.before
    first = box.run(case.source)
    assert first.outcome == "published", first.issues
    box.site = case.after
    second = box.run(case.source)
    print("\n", key, case.ends, second.outcome, second.changes, second.questions)
    for i in second.issues:
        print("   ", i)
    print("   ", second.notes)
    assert second.delivered == (case.ends == "auto"), second.issues
    if case.ends == "auto":
        assert second.outcome == "published"
        assert box.run(case.source).questions == [], "the next day must need no help"
    assert settings.SOURCE_DIR == folder, "the project's own folders must be back"
    box.reset()
