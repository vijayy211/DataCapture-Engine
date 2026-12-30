"""Drive a real Chrome to reach the page, then hand the HTML to the parser.

Why this exists when `zyte` already takes `navigate` steps: some sites will not
be automated by a remote service at all. camsonline.com is the proof -- its
Angular app simply does not respond to clicks in a headless cloud browser, and
it loads a CAPTCHA script. The existing C# works there only because it drives a
visible Chrome on a desktop session.

The important part is what this fetcher does NOT do. It navigates, and then it
stops. Field extraction is left to `kind: text`, so a config needs:

    selectors  ->  only for the CONTROLS you must click
    regex      ->  for every field you read

The existing CAMS app uses 132 FindElement calls, one per control AND one per
field. Here the field selectors go to zero, and a layout change that moves the
table costs nothing. Only a change to the CONTROLS costs an edit, and there are
a handful of those.

The driver is created per fetch and always quit in a finally block: a leaked
chromedriver holds a port and the next run fails for an unrelated reason.
"""
from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlencode

from ..models import FetchResult, NavStep, Source
from .base import FetchError, StaleConfigError

_READY = "return document.readyState === 'complete'"


class SeleniumFetcher:
    name = "selenium"

    def __init__(self, headless: bool | None = None,
                 driver_factory: Any = None) -> None:
        self._headless = headless
        self._driver_factory = driver_factory

    def available(self) -> tuple[bool, str]:
        try:
            import selenium  # noqa: F401
        except ImportError:
            return False, "selenium is not installed (pip install selenium)"
        return True, f"ready (selenium {_version()})"

    # -- driver ------------------------------------------------------------
    def _make_driver(self, source: Source):
        if self._driver_factory is not None:
            return self._driver_factory()
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options

        opts = Options()
        headless = self._headless
        if headless is None:
            headless = not source.fetch.visible_browser
        if headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1600,1200")
        opts.add_argument("--disable-gpu")
        # Chrome announces itself as automated by default; some Angular apps
        # behave differently when it does.
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        for header_name, value in (source.fetch.headers or {}).items():
            if header_name.lower() == "user-agent":
                opts.add_argument(f"--user-agent={value}")
        return webdriver.Chrome(options=opts)

    # -- steps -------------------------------------------------------------
    def _run_step(self, driver, step: NavStep) -> None:
        from selenium.common.exceptions import (NoSuchElementException,
                                                TimeoutException,
                                                WebDriverException)
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        by = By.XPATH if (step.selector_type or "css").lower() == "xpath" else By.CSS_SELECTOR
        wait = WebDriverWait(driver, step.timeout or 15)
        try:
            if step.action == "wait":
                time.sleep(float(step.value or step.timeout or 1))
                return
            if step.action == "wait_for":
                wait.until(EC.presence_of_element_located((by, step.selector)))
                return
            if step.action == "hide":
                # Sticky banners and chat widgets sit over the control you
                # need. camsonline.com floats CAMS_website.jpg across its tab
                # strip, so BOTH a real click and a JS click fail -- the real
                # one is intercepted, and the JS one does not drive Angular
                # Material's tab handler. Taking the overlay out of the way
                # lets the real click through, which is what the framework
                # actually listens for.
                driver.execute_script(
                    "document.querySelectorAll(arguments[0])"
                    ".forEach(function(e){e.style.display='none';});", step.selector)
                return
            if step.action == "scroll":
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
                return

            element = wait.until(EC.presence_of_element_located((by, step.selector)))
            driver.execute_script(
                "arguments[0].scrollIntoView({block:'center'});", element)
            if step.action == "click":
                try:
                    wait.until(EC.element_to_be_clickable((by, step.selector))).click()
                except (TimeoutException, WebDriverException):
                    # Angular overlays intercept the real click constantly.
                    # A bare element.click() is NOT enough: Angular Material
                    # tabs ignore it entirely -- the click "succeeds", the tab
                    # never changes, and you parse the previous tab's table
                    # believing you switched. Dispatch the full pointer
                    # sequence the framework actually listens for.
                    driver.execute_script("""
                        var el = arguments[0];
                        var r = el.getBoundingClientRect();
                        var o = {bubbles:true, cancelable:true, view:window,
                                 clientX:r.left + r.width/2,
                                 clientY:r.top + r.height/2};
                        ['pointerdown','mousedown','pointerup','mouseup','click']
                          .forEach(function(t){
                            var E = t.indexOf('pointer') === 0 ? PointerEvent : MouseEvent;
                            el.dispatchEvent(new E(t, o));
                          });
                    """, element)
            elif step.action == "type":
                element.clear()
                element.send_keys(step.value)
            elif step.action == "press":
                # An autocomplete (ng-select, typeahead) holds NO value until a
                # key commits the highlighted option. Typing alone leaves the
                # control empty, the form submits nothing, and the failure
                # surfaces far away -- as a missing element on the NEXT page.
                from selenium.webdriver.common.keys import Keys
                key = getattr(Keys, (step.value or "ENTER").upper(), None)
                if key is None:
                    raise FetchError(f"unknown key '{step.value}' in press step")
                element.send_keys(key)
            elif step.action == "select":
                from selenium.webdriver.support.ui import Select
                Select(element).select_by_visible_text(step.value)
            else:
                raise FetchError(f"unknown navigate action '{step.action}'")
        except (TimeoutException, NoSuchElementException) as exc:
            if step.optional:
                return
            raise StaleConfigError(
                f"navigate step '{step.action}' found nothing for "
                f"{step.selector_type or 'css'} selector {step.selector!r} "
                f"within {step.timeout or 15}s"
            ) from exc

    # -- fetch -------------------------------------------------------------
    def fetch(self, source: Source, url: str,
              params: dict[str, Any] | None = None) -> FetchResult:
        ok, why = self.available()
        if not ok:
            raise FetchError(why)

        started = time.monotonic()
        driver = None
        try:
            driver = self._make_driver(source)
            driver.set_page_load_timeout(source.fetch.timeout or 60)
            driver.get(url + (("&" if "?" in url else "?") + urlencode(params)
                              if params else ""))
            try:
                from selenium.webdriver.support.ui import WebDriverWait
                WebDriverWait(driver, 20).until(lambda d: d.execute_script(_READY))
            except Exception:
                pass            # readyState is a courtesy, not a requirement

            for step in source.fetch.navigate:
                self._run_step(driver, step)

            html = driver.page_source or ""
            return FetchResult(
                source_key=source.key,
                url=driver.current_url or url,
                status_code=200,
                content=html.encode("utf-8"),
                fetcher=self.name,
                elapsed_s=round(time.monotonic() - started, 3),
                cost_note=f"local browser, {len(source.fetch.navigate)} step(s)",
            )
        except StaleConfigError as exc:
            # The page at the moment the control was missing. Once the driver
            # quits it is gone, and it is the only evidence of what changed.
            try:
                exc.content = (driver.page_source or "").encode("utf-8")
            except Exception:
                pass
            raise
        except FetchError:
            raise
        except Exception as exc:
            raise FetchError(f"selenium: {type(exc).__name__}: {exc}") from exc
        finally:
            if driver is not None:
                try:
                    driver.quit()
                except Exception:
                    pass


def _version() -> str:
    try:
        import selenium
        return selenium.__version__
    except Exception:            # pragma: no cover
        return "?"
