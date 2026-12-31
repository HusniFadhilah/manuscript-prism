"""Browser end-to-end test. Build the frontend first; the script starts its own server.

    python e2e/run_e2e.py [--shots DIR] [--online]

Set E2E_BASE_URL (and E2E_PASSWORD) to test a server that is already running instead.
"""
import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "tests"))
from sample import RESPONSE, REVIEWS, REVISED, SAMPLE_EN  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--shots", default="")
ap.add_argument("--online", action="store_true", help="also query Crossref/doi.org")
args = ap.parse_args()

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
tmp = Path(tempfile.mkdtemp())
(tmp / "manuscript.md").write_text(SAMPLE_EN)
(tmp / "revised.md").write_text(REVISED)
external = os.environ.get("E2E_BASE_URL", "").rstrip("/")
password = os.environ.get("E2E_PASSWORD", "")
server = None if external else subprocess.Popen([sys.executable, "-m", "uvicorn", "prism.api:app", "--port", str(port)], cwd=ROOT / "backend",
                          env={**os.environ, "PRISM_DATA_DIR": str(tmp / "data")}, stdout=(tmp / "server.log").open("w"), stderr=subprocess.STDOUT)
base = external or f"http://127.0.0.1:{port}"
problems = []


def shot(page, name):
    if args.shots:
        page.screenshot(path=f"{args.shots}/{name}.png")


def no_sideways_scroll(page, where):
    over = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if over > 1:
        problems.append(f"{where}: horizontal overflow {over}px")


try:
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/health")
            break
        except OSError:
            time.sleep(0.1)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True, locale="en-US",
                                  http_credentials={"username": "me", "password": password} if password else None)
        page = ctx.new_page()
        page.on("pageerror", lambda e: problems.append(f"page error: {e}"))
        page.on("console", lambda m: m.type == "error" and problems.append(f"console: {m.text}"))
        page.on("dialog", lambda d: d.accept())

        page.goto(base + "/")
        shot(page, "home")
        page.get_by_role("link", name="Upload a manuscript").click()
        page.get_by_test_id("file").set_input_files(str(tmp / "manuscript.md"))
        page.get_by_test_id("profile").select_option("machine_learning")
        if args.online:
            page.get_by_test_id("online").check()
        page.get_by_test_id("start").click()
        page.wait_for_url("**/review/?doc=*", timeout=90_000)
        expect(page.get_by_test_id("summary")).to_contain_text("findings")
        print("summary:", page.get_by_test_id("summary").inner_text())

        # list -> detail -> highlight
        card = page.get_by_test_id("finding").filter(has_text="Statistical Prism").first
        card.click()
        expect(page.get_by_test_id("detail")).to_contain_text("Original text")
        expect(page.locator("mark.hl.on").first).to_be_in_viewport()
        shot(page, "review-desktop")
        # highlight -> detail
        other = page.locator("mark.hl:not(.on)").first
        label = other.get_attribute("aria-label")
        other.click()
        expect(page.get_by_test_id("detail")).to_contain_text(label.split(":")[0].split(",")[0])
        # review persists across reload
        card.click()
        page.get_by_role("button", name="Accepted", exact=True).click()
        page.wait_for_load_state("networkidle")
        page.reload()
        page.get_by_label("All review states").select_option("accepted")
        expect(page.get_by_test_id("finding")).to_have_count(1)
        page.get_by_label("All review states").select_option("")
        for name in ("Coverage", "References", "Statistics"):
            page.get_by_role("button", name=name, exact=True).click()
            shot(page, f"view-{name.lower()}")
        page.get_by_role("button", name="Text", exact=True).click()
        for fmt in ("pdf", "docx", "xlsx", "csv", "md", "json"):
            with page.expect_download() as d:
                page.get_by_test_id("export").select_option(fmt)
            out = tmp / f"report.{fmt}"
            d.value.save_as(out)
            assert out.stat().st_size > 500, fmt
            if args.shots and fmt in ("pdf", "xlsx", "docx"):
                d.value.save_as(f"{args.shots}/sample-audit-report.{fmt}")
        print("exports ok")

        # language and theme
        page.get_by_role("button", name="Switch to Indonesian").click()
        expect(page.get_by_test_id("summary")).to_contain_text("temuan")
        page.get_by_role("button", name="Ganti mode gelap").click()
        page.get_by_test_id("finding").first.click()
        shot(page, "review-dark-id")
        page.get_by_role("button", name="Ganti ke bahasa Inggris").click()
        page.get_by_role("button", name="Toggle dark mode").click()

        # revision tracker
        page.goto(base + "/revision/")
        page.get_by_label("Original version").select_option(label="manuscript.md (v1)")
        page.get_by_test_id("revision-file").set_input_files(str(tmp / "revised.md"))
        expect(page.get_by_label("Revised version")).not_to_have_value("")
        page.get_by_label("Reviewer comments (optional)").fill(REVIEWS)
        page.get_by_label("Response to reviewers (optional)").fill(RESPONSE)
        page.get_by_test_id("compare").click()
        expect(page.get_by_test_id("compare-result")).to_contain_text("Response matrix")
        with page.expect_download():
            page.get_by_role("button", name="CSV", exact=True).click()
        shot(page, "revision")

        # phone layout, same workspace
        page.set_viewport_size({"width": 390, "height": 844})
        for path in ("/", "/workspace/", "/revision/", "/methodology/", "/modules/", "/privacy/", "/pricing/", "/help/"):
            page.goto(base + path)
            page.wait_for_load_state("networkidle")
            no_sideways_scroll(page, path)
        page.goto(base + "/workspace/")
        shot(page, "workspace-mobile")
        page.get_by_role("link", name="Open").last.click()
        page.get_by_test_id("finding").first.wait_for()
        no_sideways_scroll(page, "review list")
        shot(page, "mobile-list")
        page.get_by_test_id("finding").filter(has_text="Statistical Prism").first.click()
        expect(page.get_by_test_id("detail")).to_be_visible()
        no_sideways_scroll(page, "review detail")
        shot(page, "mobile-detail")
        page.get_by_role("button", name="Show in text").click()
        expect(page.locator("mark.hl.on").first).to_be_in_viewport()
        no_sideways_scroll(page, "review document")
        shot(page, "mobile-document")

        # deletion
        page.goto(base + "/privacy/")
        page.get_by_role("button", name="Delete my whole workspace").click()
        expect(page.get_by_role("status")).to_contain_text("deleted")
        page.goto(base + "/workspace/")
        expect(page.get_by_text("Nothing uploaded yet.")).to_be_visible()
        browser.close()
    log = (tmp / "server.log").read_text() if server else ""
    if "Predicting Student Dropout" in log or "Traceback" in log:
        problems.append("server log contains manuscript text or a traceback")
finally:
    if server:
        server.terminate()
        server.wait(10)

print("problems:", problems or "none")
sys.exit(1 if problems else 0)
