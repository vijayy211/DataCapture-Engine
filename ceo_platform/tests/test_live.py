"""The live demos, with a stand-in for the internet: no test calls a real website."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data import demo_data as d                                     # noqa: E402
from data.live import AMFI_OLD, AMFI_URL, LIVE, SBI_OLD, SBI_URL    # noqa: E402
from services import candidates, live, onboarding                   # noqa: E402
from services.play import Play                                      # noqa: E402

SBI = d.page("Rates", "<h2>Revision in Interest Rates on Retail Domestic Term Deposits</h2>"
             + d.html_table(["Tenors", "Public", "Senior Citizen"],
                            [[f"{n} years", 6 + n / 10, f"{6.5 + n / 10}*"] for n in range(1, 8)]))
TER = d.api(["NSDLSchemeCode", "Scheme_Name", "TER_Year", "TER_Date", "R_BER", "R_TER", "D_BER",
             "D_TER"], [[f"C{n}", f"Fund {n}", "2026-2027", "2026-12-01", 1.5 + n / 10, 2.5, .5, .9]
                        for n in range(8)])
MENU = d.page("Menu", f"<a href='/en{SBI_URL[22:]}'>Term deposits</a><a href='{SBI_URL}'>Term "
              "deposits</a><a href='#x'>Term deposits</a><a href='/web/other'>Other</a>"
              "<script>f('/api/populate-te-rdata-revised?MF_ID=');f('/api/populate-ter-month')"
              "</script>")


@pytest.fixture(autouse=True)
def internet(monkeypatch):
    state = SimpleNamespace(on=True)

    def get(url, **_):
        if not state.on:
            raise requests.ConnectionError("no network")
        body = {SBI_URL: SBI, AMFI_URL: TER, SBI_OLD: 404, AMFI_OLD: 404}.get(url, MENU)
        code = body if isinstance(body, int) else 200
        return SimpleNamespace(status_code=code, ok=code == 200,
                               content=b"not found" if code != 200 else body)
    monkeypatch.setattr(live.requests, "get", get)
    monkeypatch.setattr("data.live.WEB._kept", {})
    return state


@pytest.mark.parametrize("key", LIVE)
def test_live(key):
    play = Play(LIVE[key], "tests").start()
    assert play.normal.outcome == "published", play.normal.issues
    report = play.detect()
    assert play.status == "Solved automatically", report.issues
    assert play.box.yaml(play.scenario.source).count("synonyms") == (key == "live_field")
    if key != "live_field":
        assert play.box.yaml(play.scenario.source) == play.scenario.yaml, "the right address again"
        assert [c["used"] for c in candidates.examine(play)][0]


@pytest.mark.parametrize("key", LIVE)
def test_no_internet(key, internet):
    internet.on = False
    play = Play(LIVE[key], "tests").start()
    assert not play.normal.delivered and "could not be reached" in play.normal.issues[0][2]


def test_register_a_real_page(monkeypatch, internet):
    monkeypatch.setattr(live, "public", lambda url: True)
    layout = onboarding.analyse(onboarding.open_real(SBI_URL))
    assert layout.headers == ["Tenors", "Public", "Senior Citizen"]
    with pytest.raises(onboarding.CannotRead, match="404"):
        onboarding.open_real(SBI_OLD)
    internet.on = False
    with pytest.raises(onboarding.CannotRead, match="did not answer"):
        onboarding.open_real(SBI_URL)


@pytest.mark.parametrize("url", ["https://localhost/x", "https://127.0.0.1/", "https://10.0.0.5/a",
                                 "https://192.168.1.1/", "https://169.254.169.254/"])
def test_own_network_is_refused(url):
    with pytest.raises(onboarding.CannotRead):
        onboarding.open_real(url)
