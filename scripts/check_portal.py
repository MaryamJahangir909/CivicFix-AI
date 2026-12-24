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

    # The examples are public and must never create a request.
    page.goto(URL + "/")
    page.get_by_text("Agency suggested", exact=True).wait_for()
    page.get_by_role("button", name="Encampment").click()
    page.get_by_text("Human review required", exact=True).wait_for()
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.get_by_role("link", name="Data & privacy").click()
    assert page.locator("#privacy").evaluate("el => el.open")
    with app.app_context():
        assert Complaint.query.count() == 0
    page.get_by_role("link", name="Report an issue").last.click()
    page.wait_for_url(URL + "/report")
    page.locator("form button").click()
    assert page.locator(":invalid").count() > 0
    fields = dict(complaint_type="ENCAMPMENT", borough="MANHATTAN", location_type="STREET/SIDEWALK")
    for name, value in fields.items():
        page.locator(f'[name="{name}"]').select_option(value)
    page.locator("form button").click()
    page.get_by_role("heading", name="Your reference").wait_for()
    page.get_by_text("Human review required", exact=False).wait_for()

    page.get_by_text("past agency assignments varied", exact=False).wait_for()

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
    page.get_by_text("Routing at submission").wait_for()
    page.get_by_role("button", name="Refresh status").click()
    page.get_by_text("Status unchanged", exact=False).wait_for()
    assert page.locator("main ol li").count() == 2
    page.locator("input").fill("invalid")
    assert not page.get_by_text("Progress history").count()
    page.locator("form button").click()
    page.locator("[role=alert]").wait_for()
    page.get_by_label("Menu").click()
    page.get_by_text("Staff sign in").click()
    page.wait_for_selector("#username")
    page.evaluate("document.fonts.ready")
    for width, height in [(320, 640), (390, 780), (1280, 600), (1366, 610), (1440, 900)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        if width >= 1280:
            assert page.evaluate("document.documentElement.scrollHeight <= innerHeight"), height
    page.locator("#username").focus()
    assert page.locator("#username").evaluate("el => getComputedStyle(el).outlineStyle") == "none"
    assert page.locator("#username").evaluate(
        "el => getComputedStyle(el.parentElement).outlineStyle") == "solid"
    page.set_viewport_size({"width": 1366, "height": 850})
    page.get_by_role("button", name="Show password").click()
    assert page.locator("#password").get_attribute("type") == "text"
    page.get_by_role("button", name="Hide password").click()
    assert "Civnava" in page.title()

    # Verify the React admin login redirect and actions using disposable identities.
    from secrets import token_urlsafe
    from backend.models import User, Department, StaffAccess
    from backend.services.identity import set_password
    password = token_urlsafe(24)
    with app.app_context():
        admin = User(username="demo_admin", email="demo@example.invalid", role="system_admin")
        set_password(admin, password)
        db.session.add(StaffAccess(user=admin, enabled=True))
        ops = Department(code="OPS", name="Civic operations")
        for username, role in [("ops_manager", "department_admin"), ("ops_staff", "staff")]:
            user = User(username=username, role=role, email=username+"@example.invalid")
            set_password(user, password)
            db.session.add(StaffAccess(user=user, enabled=True, department=ops))
        db.session.commit()
    page.fill("#username", "demo_admin")
    page.fill("#password", "wrong")
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_role("alert").wait_for()
    page.fill("#password", password)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_url(URL + "/operations")
    page.get_by_role("heading", name="Service overview").wait_for()
    assert page.get_by_text("Classic dashboard", exact=True).count() == 0
    page.get_by_role("link", name="Departments", exact=True).click()
    page.wait_for_url(URL + "/team")
    page.get_by_text("New department").click()
    page.fill("input[name=code]", "ROAD")
    page.fill("input[name=name]", "Road maintenance")
    page.get_by_text("Create department", exact=True).click()
    page.get_by_text("Created ROAD.", exact=True).wait_for()
    page.get_by_role("link", name="Civnava", exact=True).click()
    page.wait_for_url(URL + "/operations")
    page.get_by_text("Insights", exact=True).click()
    page.get_by_role("heading", name="Model monitoring").wait_for()
    page.get_by_text("Sensitive category", exact=True).wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_text("Monthly submissions").wait_for()
    page.get_by_role("link", name="Civnava", exact=True).click()
    page.get_by_role("heading", name="Service overview").wait_for()
    page.get_by_role("link", name="Citizen portal", exact=True).click()
    page.wait_for_url(URL + "/")
    page.wait_for_selector("#how")
    page.goto(URL + "/admin")
    page.wait_for_url(URL + "/operations")
    page.get_by_role("heading", name="Service overview").wait_for()
    for width in (1366, 1024, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.body.scrollWidth <= innerWidth"), width
    page.get_by_role("button", name="Open " + ref).click()
    page.get_by_text("Secret detail").wait_for()
    page.get_by_text("Encampment reports always go", exact=False).wait_for()
    assert page.get_by_text("Raw model score").count() == 0
    page.locator("select[name=department]").select_option(index=1)
    page.get_by_text("Route request", exact=True).click()
    page.get_by_text("Routed to OPS.", exact=True).wait_for()
    exercise_team(page.context.browser, password, ref)
    page.get_by_role("button", name="Refresh", exact=True).click()
    page.get_by_text("ops_staff", exact=True).wait_for()
    page.get_by_role("button", name="Open " + ref).click()
    page.locator("select[name=status]").select_option("resolved")
    page.locator("textarea[name=note]").fill("Verified by staff")
    page.get_by_text("Save update", exact=True).click()
    page.get_by_text("Complaint status updated successfully.", exact=True).wait_for()
    page.get_by_label("Status filter").select_option("in_progress")
    page.get_by_text("No requests match these filters.").wait_for()
    page.get_by_text("Reset", exact=True).click()
    page.get_by_role("button", name="Open " + ref).wait_for()
    page.get_by_role("button", name="Workspace menu").click()
    page.get_by_text("Insights", exact=True).click()
    page.get_by_text("Monthly submissions").wait_for()
    page.get_by_text("Age of open requests").wait_for()
    with page.expect_download() as download:
        page.get_by_role("button", name="Export CSV").click()
    csv = download.value.path().read_text(encoding="utf-8-sig")
    assert '"Category","ENCAMPMENT","1"' in csv
    assert '"Review reason","sensitive_category","1"' in csv
    assert ref not in csv and "Secret detail" not in csv
    page.get_by_role("button", name="Workspace menu").click()
    page.get_by_text("Sign out", exact=True).click()
    page.wait_for_url(URL + "/login?portal=react")
    page.goto(URL + "/operations")
    page.wait_for_url(URL + "/login?portal=react")
    page.goto(URL + "/track")
    page.get_by_label("Reference number").fill(ref.lower())
    page.get_by_role("button", name="Check status").click()
    page.get_by_role("heading", name="Current status · Resolved").wait_for()
    assert "Human review required" not in page.inner_text("main")
    assert "Verified by staff" not in page.inner_text("main")


def exercise_team(browser, password, ref):
    manager, staff = browser.new_page(), browser.new_page()
    for person, username in [(manager, "ops_manager"), (staff, "ops_staff")]:
        person.goto(URL + "/login")
        person.fill("#username", username)
        person.fill("#password", password)
        person.get_by_role("button", name="Sign in", exact=True).click()
        person.wait_for_url(URL + "/team")
        person.get_by_text(username, exact=True).first.wait_for()
    staff.get_by_text("No requests assigned yet").wait_for()
    assert ref not in staff.inner_text("main")
    manager.locator("select[name=member]").select_option(label="ops_staff")
    manager.get_by_text("Assign request", exact=True).click()
    manager.get_by_text("Assigned to ops_staff.", exact=True).wait_for()
    staff.get_by_text("Refresh", exact=True).click()
    staff.get_by_text(ref, exact=True).first.wait_for()
    for person in (manager, staff):
        assert "Secret detail" not in person.inner_text("main")
        for width in (1366, 390, 320):
            person.set_viewport_size({"width": width, "height": 850})
            assert person.evaluate("document.body.scrollWidth <= innerWidth")
    staff.get_by_role("button", name="Encampment", exact=False).click()
    staff.locator("select[name=status]").select_option("under_review")
    staff.get_by_text("Update status", exact=True).click()
    staff.get_by_text("Status updated to under review.", exact=True).wait_for()
    manager.get_by_text("Refresh", exact=True).click()
    manager.get_by_text("Under Review", exact=True).first.wait_for()
    assert staff.locator("select[name=member]").count() == 0
    manager.close()
    staff.close()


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
            print("Citizen, administrator, manager and staff browser checks passed")
        finally:
            vite.terminate()
            vite.wait()
            server.shutdown()


if __name__ == "__main__":
    main()
