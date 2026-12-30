"""The control panel with the REAL engine, on a copy of the project in runtime/.
The website is a small server on this computer. No key, no Claude, no internet."""
import json
import os
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
import yaml
from streamlit.testing.v1 import AppTest

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME))

from services import control                                 # noqa: E402
from datacapture import settings                            # noqa: E402

ROWS = [{"Code": f"F{i:03}", "Fund": f"Fund {i}", "Ter": f"1.{i:02}", "Gst": f"0.{i:02}"}
        for i in range(1, 21)]
YAML = """# a comment that must survive
key: demo_api
name: "Demo API"
kind: json_api
fetch:
  url: "http://127.0.0.1:%d/api"
  retries: 1
  timeout: 5
  params: { month: "{mm_yyyy}", size: 100 }
parse:
  root: "data"

fields:
  # our own code
  - { target: "Code", source: "Code", required: true }
  - { target: "Fund Name", source: "Fund", required: true,
      synonyms: ["Scheme"], pattern: "fund" }     # wraps
  - target: "Total TER"
    source: "Ter"
    type: decimal
    required: true

# the rules
validation:
  min_rows: 5
  unique_key: ["Code"]
  numeric_ranges:
    "Total TER": [0, 5]
"""


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"data": ROWS}).encode()
        self.send_response(200 if self.path.startswith("/api") else 404)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def port():
    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()


@pytest.fixture
def project(port, monkeypatch, request):
    root = HOME / "runtime" / "tests" / f"control_{os.getpid()}_{abs(hash(request.node.name))}"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(HOME.parent / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "configs/sources").mkdir(parents=True)
    (root / "configs/sources/demo_api.yaml").write_bytes((YAML % port).encode())
    (root / ".env").write_text("LLM_ENABLED=false\nDC_AUTO_APPLY=true\nDC_AUTO_APPLY_MIN_CONFIDENCE=0.90\nSEMANTIC_SEARCH=off\n")
    for name, value in (("PROJECT", root), ("SOURCES", root / "configs/sources"),
                        ("DATA", root / "data"), ("REGISTER", root / "register")):
        monkeypatch.setattr(control, name, value)
    clean = {k: v for k, v in control.TERMINAL_ENV.items()
             if not k.startswith(("LLM_", "DC_", "ANTHROPIC", "SEMANTIC"))}
    monkeypatch.setattr(control, "TERMINAL_ENV", {**clean, "NO_PROXY": "127.0.0.1"})
    monkeypatch.setattr(settings, "SOURCE_DIR", root / "configs/sources")
    monkeypatch.setattr(settings, "CONFIG_HISTORY_DIR", root / "data/config_history")
    monkeypatch.setattr(settings, "FIXLOG_PATH", root / "data/fix_log.jsonl")
    monkeypatch.setenv("ENGINE_PYTHON", sys.executable)
    control.JOBS.last = None
    yield root
    wait()
    control.JOBS.last = None
    shutil.rmtree(root, ignore_errors=True)


def wait():
    end = time.time() + 60
    while control.JOBS.running and time.time() < end:
        time.sleep(.1)
    assert not control.JOBS.running
    return control.JOBS.last


def loaded():
    return yaml.safe_load(control.text_of("demo_api"))


def engine(**options):
    control.run("demo_api", **options)
    return wait()


def test_add_a_field_and_run(project):
    lines = control.save("demo_api", lambda t: control.add_field(t, {
        "target": "GST", "source": "Gst", "type": "decimal", "required": True,
        "synonyms": ["Tax: \"x\""]}), "add")
    assert len(lines) == 1 and lines[0].startswith("+")
    assert loaded()["fields"][-1] == {"target": "GST", "source": "Gst", "type": "decimal",
                                      "required": True, "synonyms": ['Tax: "x"']}
    assert "# a comment that must survive" in control.text_of("demo_api")
    job = engine()
    assert job.said("outcome") == "published" and job.said("rows") == "20", job.text
    _, rows, when = control.last_output(control.sources()["demo_api"])
    assert rows[0]["GST"] == "0.01" and when
    assert "Gst" in control.site_names(control.sources()["demo_api"])


@pytest.mark.parametrize("target", ["Code", "Fund Name", "Total TER"])
def test_change_and_remove_every_style(project, target):
    text = control.text_of("demo_api")
    assert control.change_field(text, target, {}) == text
    new = control.change_field(text, target, {
        "target": "New: name", "source": "It's", "synonyms": ["a", "b"], "required": False,
        "type": "integer", "description": "what # it is"})
    field = next(f for f in yaml.safe_load(new)["fields"] if f["target"] == "New: name")
    assert (field["source"], field["synonyms"], field["type"]) == ("It's", ["a", "b"], "integer")
    assert field["description"] == "what # it is" and field["required"] is False
    settings_ = yaml.safe_load(new)["validation"]
    assert target not in settings_["unique_key"] and target not in settings_["numeric_ranges"]
    left = yaml.safe_load(control.remove_field(text, target))["fields"]
    assert target not in [f["target"] for f in left] and len(left) == 2
    for comment in ("# our own code", "# the rules", "# a comment that must survive"):
        assert comment in new


def test_windows_line_ends_stay(project):
    text = control.text_of("demo_api").replace("\n", "\r\n")
    new = control.add_field(text, {"target": "GST", "source": "Gst"})
    new = control.change_field(new, "Code", {"synonyms": ["c"]})
    assert "\n" not in new.replace("\r\n", "") and len(yaml.safe_load(new)["fields"]) == 4


def test_website(project):
    text = control.text_of("demo_api")
    same = {"name": "Demo API", "params": {"month": "{mm_yyyy}", "size": "100"}, "min_rows": 5,
            "enabled": True, "data_requirement": "", "only": None, "same_records": True}
    assert control.change_website(text, same) == text
    new = yaml.safe_load(control.change_website(text, {
        **same, "url": "https://a.b/c", "min_rows": 7, "enabled": False, "data_requirement": "All: x",
        "same_records": False, "params": {"size": "100", "q": "1"}}))
    assert new["fetch"]["url"] == "https://a.b/c" and new["fetch"]["params"] == {"size": 100, "q": "1"}
    assert new["compare"] == {"same_records": False}
    assert (new["validation"]["min_rows"], new["enabled"], new["data_requirement"]) == (7, False, "All: x")


def test_a_mistake_is_not_saved(project):
    before = control.text_of("demo_api")
    for change in (lambda t: control.add_field(t, {"target": "Code", "source": "x"}),   # twice
                   lambda t: control.remove_field(t, "Code"),                 # used as the key
                   lambda t: t + "\n: : ["):
        with pytest.raises(control.SaveError):
            control.save("demo_api", change, "x")
    assert control.text_of("demo_api") == before and not control.versions("demo_api")
    with pytest.raises(control.SaveError, match="meanwhile"):
        control.replace_text("other", before)(before)


def test_engine_repairs_and_undo(project):
    assert engine().said("outcome") == "published"
    good = control.text_of("demo_api")
    # wrong name, the right one is a known other name
    control.save("demo_api", lambda t: control.change_field(t, "Fund Name", {"source": "Old_Fund"}), "x")
    job = engine()
    assert job.said("outcome") == "published" and job.said("repaired"), job.text
    assert any('source: "Fund"' in line for line in job.yaml_changes if line[0] == "+")
    control.save("demo_api", control.replace_text(control.text_of("demo_api"), good), "back")
    assert control.text_of("demo_api") == good and len(control.versions("demo_api")) == 3


def test_held_for_a_person_then_approved(project):
    engine()
    control.save("demo_api", lambda t: control.change_field(t, "Fund Name", {"source": "Old_Fund"}), "x")
    job = engine(write_yaml=False)
    assert not job.yaml_changes and control.pending("demo_api"), job.text
    control.decide("demo_api", True)
    assert wait().code == 0 and not control.pending("demo_api")
    assert loaded()["fields"][1]["source"] == "Fund"


def test_only_one_run_and_stop(project):
    job = control.run("demo_api")
    with pytest.raises(control.SaveError):
        control.run("demo_api")
    with pytest.raises(control.SaveError):
        control.save("demo_api", lambda t: t + "\n", "x")
    control.JOBS.stop()
    wait()
    assert job.stopped


def test_form_check(project):
    site = {"name": "My Site", "url": "https://example.org/", "wanted": "rates", "room": "4",
            "browser": "auto", "paid": "yes"}
    control.register(site, [{"target": "Rate", "meaning": "the rate", "type": "decimal"}], [], check=True)
    job = wait()
    assert job.code == 0 and "form is complete" in job.text, job.text
    control.register(site, [], [], check=True)
    assert wait().code != 0
    with pytest.raises(control.SaveError):
        control.register({"name": ""}, [], [], check=True)


def test_claude_switch_reads_the_env(project):
    assert not control.claude_ready() and control.auto_write()
    (project / ".env").write_text("LLM_ENABLED=true\nANTHROPIC_API_KEY=x\n")
    assert control.claude_ready() and not control.auto_write()


def panel():
    at = AppTest.from_file(str(HOME / "app.py"), default_timeout=60).run()
    assert not at.exception, at.exception
    return at


def tab(at, name):
    picker = next(c for c in at.button_group if c.label == "Settings")
    at.session_state[picker.key] = name
    at.run()
    assert not at.exception, at.exception


def press(at, label):
    next(b for b in at.button if b.label == label).click()
    at.run()
    assert not at.exception, at.exception


def test_page_every_tab(project):
    at = panel()
    for name in ("Fields", "Add a field", "Change a field", "Remove a field", "Website and rules",
                 "Settings file", "Earlier versions"):
        tab(at, name)


def test_page_add_and_run(project):
    engine()                            # so that the names of the website are known
    at = panel()
    tab(at, "Add a field")
    next(t for t in at.text_input if t.label == "Output column *").set_value("GST")
    next(s for s in at.selectbox if s.label == "Name on the website").set_value("Gst")
    press(at, "Save and run the engine")
    job = wait()
    assert job.said("outcome") == "published", job.text
    at.run()
    assert not at.exception, at.exception
    assert "GST" in at.dataframe[0].value.columns
    assert loaded()["fields"][-1]["source"] == "Gst"


def test_new_website_page_opens(project):
    at = panel().switch_page("views/new_website.py").run()
    assert not at.exception, at.exception


def test_the_real_sources_are_all_there():
    """Reads only. Every settings file of the project is in the panel and loads."""
    found = control.sources()
    assert set(found) == {p.stem for p in control.SOURCES.glob("[!_]*.yaml")}
    assert not [k for k, v in found.items() if isinstance(v, str)]


def test_page_with_a_broken_file(project):
    (project / "configs/sources/demo_api.yaml").write_text("key: [", encoding="utf-8")
    at = panel()
    assert not at.exception
