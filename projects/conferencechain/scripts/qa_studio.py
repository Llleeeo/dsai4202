"""Optional real-browser integration check using installed Chrome and Playwright.

Run with .venv/bin/python scripts/qa_studio.py after installing playwright into
that development environment. The application itself does not need Playwright.
"""

import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playwright.sync_api import sync_playwright

from conference.v2.app import Studio, StudioServer


def main():
    root = Path(__file__).resolve().parents[1]
    output = Path(tempfile.mkdtemp(prefix="browser-qa-", dir=root / "data"))
    studio = Studio(output / "studio")
    server = StudioServer(("127.0.0.1", 0), studio)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    requests, errors = [], []
    try:
        with sync_playwright() as runner:
            browser = runner.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
            context = browser.new_context(viewport={"width": 1440, "height": 1100}, accept_downloads=True)
            page = context.new_page()

            def wait(expression, timeout=30000):
                deadline = time.monotonic() + timeout / 1000
                while time.monotonic() < deadline:
                    if page.evaluate("() => (" + expression + ")"):
                        return
                    page.wait_for_timeout(100)
                page.screenshot(path=str(output / "failure.png"), full_page=True)
                raise AssertionError("Browser condition timed out: " + expression
                                     + " | toast=" + page.locator("#toast").inner_text())
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: requests.append(request.post_data)
                    if request.url.endswith("/api/tx") else None)
            page.goto(f"http://127.0.0.1:{server.server_address[1]}")
            wait("document.querySelector('#metric-blocks').textContent === '1'")
            page.screenshot(path=str(output / "01-attendee.png"), full_page=True)

            page.locator("#wallet-name").fill("Alice 陳")
            page.locator("#wallet-email").fill("alice@example.edu")
            page.locator("#wallet-password").fill("browser-test-passphrase")
            with page.expect_download() as downloaded:
                page.locator("#wallet-create button").click()
            backup = output / "alice.ccwallet"
            downloaded.value.save_as(str(backup))
            page.locator("#register-button").click()
            wait("document.querySelector('#identity-status').textContent === 'REGISTRATION PENDING'")

            page.locator("#unlock-button").click()
            page.locator("#organizer-token").fill(studio.token)
            page.locator("#unlock-form button").click()
            wait("!document.querySelector('#unlock-dialog').open")
            page.locator('[data-tab="explorer"]').click()
            page.locator("#mine-button").click()
            wait("document.querySelector('#metric-attendees').textContent === '1'")
            page.locator('[data-tab="attendee"]').click()
            page.locator('[data-checkin="S1"]').click()
            wait("document.querySelector('#my-attendance').textContent.includes('PENDING')")
            page.locator('[data-tab="explorer"]').click()
            page.locator("#mine-button").click()
            wait("document.querySelector('#metric-checkins').textContent === '1'")
            page.locator('[data-tab="attendee"]').click()
            page.locator("#my-attendance [data-receipt]").click()
            page.locator("#receipt-verify").click()
            wait("document.querySelectorAll('#receipt-checks .check').length >= 6")
            assert page.locator("#receipt-checks .fail").count() == 0
            page.screenshot(path=str(output / "02-receipt.png"), full_page=True)
            with page.expect_download() as downloaded_receipt:
                page.locator("#receipt-download").click()
            receipt_path = output / "receipt.json"
            downloaded_receipt.value.save_as(str(receipt_path))
            page.locator('[data-close="receipt-dialog"]').click()

            # Lock/reimport, including a failed password attempt, without private
            # key or wallet ciphertext ever crossing the HTTP transaction API.
            page.locator("#wallet-lock").click()
            page.locator("#wallet-file").set_input_files(str(backup))
            page.locator("#import-password").fill("wrong-password")
            page.locator("#wallet-import button").click()
            wait("document.querySelector('#toast').textContent.includes('Incorrect password')")
            page.locator("#import-password").fill("browser-test-passphrase")
            page.locator("#wallet-import button").click()
            wait("!document.querySelector('#wallet-loaded').hidden")
            assert page.locator("#identity-name").inner_text() == "Alice 陳"

            page.locator('[data-tab="organizer"]').click()
            identity = studio.state()["view"]["attendees"][0]["attendee_id"]
            page.locator("#query-attendee").select_option(identity)
            page.locator("#query-session").select_option("S1")
            assert "Alice 陳" in page.locator("#query-session-result").inner_text()
            page.screenshot(path=str(output / "03-organizer.png"), full_page=True)

            page.locator('[data-tab="explorer"]').click()
            page.locator('[data-node="2"]').click()
            wait("document.querySelector('[data-node=\"2\"]').textContent.includes('Reconnect')")
            page.locator("#mine-button").click()
            wait("document.querySelector('#metric-blocks').textContent === '4'")
            assert studio.cluster.nodes[2].blocks[-1]["height"] == 3
            page.screenshot(path=str(output / "04-node-offline.png"), full_page=True)
            page.locator('[data-node="2"]').click()
            wait("document.querySelector('[data-node=\"2\"]').textContent.includes('Take offline')")
            assert studio.cluster.validate()["synchronized"]
            page.locator("#attack-button").click()
            wait("document.querySelectorAll('.attack-result').length === 5")
            assert page.locator(".attack-results").inner_text().count("BLOCKED") == 5
            page.screenshot(path=str(output / "05-network-attacks.png"), full_page=True)

            tampered = json.loads(receipt_path.read_text())
            tampered["record"]["payload"]["session_id"] = "S2"
            tampered_path = output / "tampered-receipt.json"
            tampered_path.write_text(json.dumps(tampered))
            page.locator("#receipt-file").set_input_files(str(tampered_path))
            page.locator("#receipt-verify").click()
            wait("document.querySelectorAll('#receipt-checks .fail').length >= 2")
            page.locator('[data-close="receipt-dialog"]').click()

            page.locator('[data-tab="lab"]').click()
            page.locator("#lab-start").click()
            wait("document.querySelector('#lab-status').textContent.includes('Experiment complete')", timeout=90000)
            assert studio.lab.snapshot()["progress"] == 120
            page.screenshot(path=str(output / "06-difficulty-lab.png"), full_page=True)
            page.locator("#lab-start").click()
            wait("document.querySelector('#lab-status').textContent.includes('Mining real')")
            page.locator("#lab-stop").click()
            wait("document.querySelector('#lab-status').textContent.includes('Stopped')", timeout=10000)

            page.set_viewport_size({"width":390,"height":844})
            page.locator('[data-tab="attendee"]').click()
            page.screenshot(path=str(output / "07-mobile.png"), full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
            for body in requests:
                assert "pkcs8" not in body.lower() and "password" not in body.lower() and "ciphertext" not in body.lower()
            result = {"passed":True, "browser_errors":errors, "signed_http_transactions":len(requests),
                      "checks":["browser wallet creation and encrypted download", "WebCrypto/Python Unicode signature interoperability",
                                "registration and check-in confirmation", "both organizer queries", "browser receipt verification",
                                "tampered receipt rejection", "wrong password and wallet reimport", "offline catch-up",
                                "five attack probes", "120-block real PoW experiment", "responsive experiment cancellation",
                                "mobile overflow", "no private wallet fields in HTTP transaction bodies"]}
            (output / "browser-qa.json").write_text(json.dumps(result,indent=2))
            print(json.dumps({"passed":True,"evidence":str(output),"checks":len(result["checks"])}))
            browser.close()
    finally:
        studio.lab.stop()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


if __name__ == "__main__":
    main()
