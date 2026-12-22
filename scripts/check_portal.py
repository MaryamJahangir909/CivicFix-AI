"""Run the built portal against an isolated in-memory Flask app."""
import os
import subprocess
from threading import Thread
from time import monotonic, sleep
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from backend.app import create_app
from backend.models import Complaint, StatusHistory, db

URL = "http://127.0.0.1:4173"


def exercise(page, app):
    for width in (1366, 390, 900, 320):
        page.set_viewport_size({"width": width, "height": 850})
        for path in ("/", "/report", "/track"):
            page.goto(URL + path)
            page.wait_for_selector("h1")
            page.get_by_role("link", name="Civnava", exact=True).wait_for()
            assert "Civnava" in page.title()
            page.wait_for_function("document.querySelector('header img').naturalWidth > 0")
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.body.scrollWidth <= innerWidth"), (width, path)

    page.goto(URL + "/report")
    page.locator("form button").click()
    assert page.locator(":invalid").count() > 0
    fields = dict(complaint_type="ENCAMPMENT", borough="MANHATTAN", location_type="STREET/SIDEWALK")
    for name, value in fields.items():
        page.locator(f'[name="{name}"]').select_option(value)
    page.locator("form button").click()
    page.get_by_role("heading", name="Your reference").wait_for()
    page.get_by_text("Human review required", exact=False).wait_for()

    # Seed an update without using any real staff credentials.
    with app.app_context():
        case = Complaint.query.one()
        ref = case.reference_number
        case.status = "in_progress"
        db.session.add(StatusHistory(complaint_id=case.id, old_status="submitted",
                                     new_status=case.status, note="Secret detail"))
        db.session.commit()

    page.get_by_text("Track this request").click()
    page.get_by_text("Progress history").wait_for()
    content = page.inner_text("main")
    assert "In Progress" in content and ref in content
    assert "Secret detail" not in content and ref not in page.url
    page.locator("input").fill("invalid")
    page.locator("form button").click()
    page.locator("[role=alert]").wait_for()
    page.get_by_label("Menu").click()
    page.get_by_text("Staff sign in").click()
    page.wait_for_selector("#workspace")
    assert "Civnava" in page.title()


def main():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with make_server("127.0.0.1", 5000, app) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        vite = subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "preview"],
                                cwd="frontend")
        try:
            deadline = monotonic() + 20
            while vite.poll() is None and monotonic() < deadline:
                try:
                    with urlopen(URL, timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    sleep(0.15)
            else:
                raise RuntimeError("Vite preview did not start")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                exercise(browser.new_page(), app)
                browser.close()
            print("Citizen browser checks passed")
        finally:
            vite.terminate()
            vite.wait()
            server.shutdown()


if __name__ == "__main__":
    main()
