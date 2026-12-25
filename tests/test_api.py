import os
from uuid import uuid4

import pytest
from flask_migrate import upgrade
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from backend.models import db

from backend.app import create_app


@pytest.fixture
def client():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
        with app.test_client() as client:
            yield client
        return

    target = make_url(url)
    if target.database != "civicfix_test" or target.get_backend_name() != "postgresql":
        pytest.fail("Use a dedicated civicfix_test PostgreSQL database")
    if url == os.environ.get("DATABASE_URL"):
        pytest.fail("Development and test URLs must differ")

    schema = "test_" + uuid4().hex
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": url,
            "SQLALCHEMY_ENGINE_OPTIONS": {
                "connect_args": {"options": f"-csearch_path={schema}"}
            },
        })
        with app.app_context():
            upgrade()
        with app.test_client() as client:
            yield client
        with app.app_context():
            db.engine.dispose()
    finally:
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        engine.dispose()


def test_home_endpoint(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b'id="complaintForm"' in response.data
    assert b'id="trackButton"' in response.data


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json["project"] == "CivicFix AI"
    assert response.json["status"] == "active"


def test_normal_complaint_prediction(client):
    response = client.post(
        "/api/predict",
        json={
            "complaint_type": "HEAT/HOT WATER",
            "descriptor": "NO HEAT",
            "location_type": "RESIDENTIAL BUILDING",
            "borough": "BROOKLYN"
        }
    )

    assert response.status_code == 200
    assert response.json["status"] == "predicted"
    assert response.json["recommended_agency"] == "HPD"


def test_encampment_requires_human_review(client):
    response = client.post(
        "/api/predict",
        json={
            "complaint_type": "ENCAMPMENT",
            "descriptor": "N/A",
            "location_type": "STREET/SIDEWALK",
            "borough": "MANHATTAN"
        }
    )

    assert response.status_code == 200
    assert response.json["status"] == "human_review"
    assert response.json["recommended_agency"] is None


def test_missing_complaint_type(client):
    response = client.post(
        "/api/predict",
        json={"descriptor": "NO HEAT"}
    )

    assert response.status_code == 400
    assert "error" in response.json


def test_invalid_json(client):
    response = client.post(
        "/api/predict",
        data="invalid json",
        content_type="application/json"
    )

    assert response.status_code == 400
    assert "error" in response.json


def test_testing_requires_explicit_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///development.db")
    with pytest.raises(ValueError, match="separate database"):
        create_app({"TESTING": True})


def test_review_lifecycle(client):
    login_admin(client)
    assert client.get("/api/admin/dashboard").json["total_complaints"] == 0
    submitted = client.post("/api/complaints", json={
        "complaint_type": " encampment ",
        "description": "Private detail",
    })
    assert submitted.status_code == 201
    record = submitted.json
    assert record["prediction"]["status"] == "human_review"
    assert record["prediction"]["recommended_agency"] is None
    path = f"/api/admin/complaints/{record['complaint_id']}"
    track = f"/api/complaints/track/{record['reference_number'].lower()}"
    assert client.get(track).json["status"] == "submitted"
    assert client.get(path + "/history").json["assignments"] == []
    assert client.get("/api/admin/dashboard").json["human_review_count"] == 1

    assert client.patch(path + "/assign", json={"agency": "test"}).status_code == 200
    assert client.patch(path + "/status", json={"status": "bad"}).status_code == 400
    updated = client.patch(path + "/status", json={
        "status": "in_progress", "note": "Internal note"
    })
    assert updated.status_code == 200
    history = client.get(path + "/history").json
    assert [a["agency"] for a in history["assignments"]] == ["TEST"]
    change, = history["status_history"]
    assert (change["old_status"], change["new_status"]) == ("submitted", "in_progress")
    assert change["note"] == "Internal note"
    from backend.models import Assignment, StatusHistory
    with client.session_transaction() as signed_in:
        actor = signed_in["uid"]
    assert Assignment.query.one().assigned_by == actor
    assert StatusHistory.query.one().changed_by == actor
    public = client.get(track)
    assert public.json["status"] == "in_progress"
    assert b"Internal note" not in public.data
    assert b"Private detail" not in public.data
    dashboard = client.get("/api/admin/dashboard").json
    assert dashboard["complaints_by_status"] == {"in_progress": 1}
    assert dashboard["complaints_by_predicted_agency"] == {}


def test_prediction_failure_does_not_leave_partial_record(client, monkeypatch):
    login_admin(client)
    def unavailable(data):
        raise RuntimeError("unavailable")

    monkeypatch.setattr("backend.app.predict_agency", unavailable)
    response = client.post("/api/complaints", json={"complaint_type": "HEAT/HOT WATER"})
    assert response.status_code == 500
    assert client.get("/api/admin/complaints").json["total"] == 0


def test_invalid_prediction_rolls_back_flushed_complaint(client, monkeypatch):
    login_admin(client)
    monkeypatch.setattr("backend.app.predict_agency", lambda data: {})
    response = client.post("/api/complaints", json={"complaint_type": "HEAT/HOT WATER"})
    assert response.status_code == 500
    assert client.get("/api/admin/complaints").json["total"] == 0


def test_recommendation_is_not_assignment(client):
    login_admin(client)
    response = client.post("/api/complaints", json={
        "complaint_type": "HEAT/HOT WATER",
        "descriptor": "NO HEAT",
        "location_type": "RESIDENTIAL BUILDING",
        "borough": "BROOKLYN",
    })
    assert response.status_code == 201
    record = response.json
    assert record["prediction"]["recommended_agency"] == "HPD"
    path = f"/api/admin/complaints/{record['complaint_id']}"
    assert client.get(path + "/history").json["assignments"] == []
    assert client.patch(path + "/assign", json={"agency": "OTHER"}).status_code == 200
    assert client.get(path + "/history").json["assignments"][0]["agency"] == "OTHER"
    assert client.get("/api/admin/dashboard").json["complaints_by_predicted_agency"] == {"HPD": 1}


def test_staff_identity(client):
    from backend.models import Department, StaffAccess, User
    from backend.services.identity import authenticate, eligible, set_password

    with client.application.app_context():
        password = "temporary fixture password"
        user = User(username="operator", email="staff@example.invalid", role="staff")
        set_password(user, password)
        assert password not in user.password_hash
        db.session.add(user)
        db.session.commit()
        assert not eligible(user)
        access = StaffAccess(user=user)
        db.session.add(access)
        db.session.commit()
        assert not access.enabled
        access.enabled = True
        assert not eligible(user)
        access.department = Department(code="OPS", name="Operations")
        db.session.commit()
        assert authenticate("operator", password) is user
        assert authenticate("operator", "incorrect") is None
        assert authenticate("unknown", password) is None
        access.department.active = False
        assert authenticate("operator", password) is None
        access.department.active = True
        user.role = "department_admin"
        assert eligible(user)
        for role in ("citizen", "unknown", "system_admin"):
            user.role = role
            assert not eligible(user)
        access.department = None
        db.session.commit()
        assert authenticate("operator", password) is user
        access.enabled = False
        assert not eligible(user)
        with pytest.raises(ValueError):
            set_password(user, "short")


def csrf(client):
    with client.session_transaction() as state:
        return state["csrf"]


def login_admin(client):
    from backend.models import User, StaffAccess
    from backend.services.identity import set_password

    password = "temporary administrator fixture"
    with client.application.app_context():
        user = User(username="admin", email="admin@example.invalid", role="system_admin")
        set_password(user, password)
        db.session.add(StaffAccess(user=user, enabled=True))
        db.session.commit()
    assert client.get("/login").status_code == 200
    initial = csrf(client)
    response = client.post("/login", data={
        "csrf": initial, "username": "admin", "password": password
    })
    assert response.status_code == 303
    assert csrf(client) != initial
    client.environ_base["HTTP_X_CSRF_TOKEN"] = csrf(client)


def test_workspace_requires_login(client):
    assert client.get("/admin").location == "/login"
    for path in ("dashboard", "operations", "complaints", "complaints/1/history"):
        assert client.get("/api/admin/" + path).status_code == 401
    for action in ("assign", "status"):
        assert client.patch("/api/admin/complaints/1/" + action).status_code == 401
    assert client.post("/login").status_code == 403
    assert client.get("/login").status_code == 200
    assert client.post("/login", data={
        "csrf": csrf(client), "username": "unknown", "password": "wrong"
    }).status_code == 401


def test_admin_csrf_and_signout(client):
    login_admin(client)
    page = client.get("/admin")
    assert page.status_code == 200
    assert page.cache_control.no_store
    token = client.environ_base.pop("HTTP_X_CSRF_TOKEN")
    assert client.patch("/api/admin/complaints/1/status").status_code == 403
    assert client.post("/logout").status_code == 403
    assert client.post("/logout", data={"csrf": token}).status_code == 303
    assert client.get("/api/admin/dashboard").status_code == 401


def test_disabled_access_revokes_session(client):
    from backend.models import StaffAccess
    login_admin(client)
    with client.application.app_context():
        StaffAccess.query.one().enabled = False
        db.session.commit()
    assert client.get("/api/admin/dashboard").status_code == 401


def test_department_user_cannot_open_global_dashboard(client):
    from backend.models import Department, StaffAccess, User
    from backend.services.identity import set_password
    with client.application.app_context():
        user = User(username="lead", email="lead@example.invalid", role="department_admin")
        set_password(user, "temporary test password")
        db.session.add(StaffAccess(user=user, enabled=True,
                                   department=Department(code="OPS", name="Operations")))
        db.session.commit()
    client.get("/login")
    assert client.post("/login", data={
        "csrf": csrf(client), "username": "lead", "password": "temporary test password"
    }).status_code == 401
    assert client.get("/admin").location == "/login"


@pytest.mark.parametrize("same_department", [False, True], ids=["transfer", "return-to-queue"])
def test_department_routing_and_revocation(client, same_department):
    from backend.models import Assignment
    from backend.models import Department, StaffAccess, User
    from backend.services.identity import set_password

    login_admin(client)
    assert client.get("/team").status_code == 200
    for code in ("OPS", "ROAD"):
        assert client.post("/team/departments", data={"name": code, "code": code}).status_code == 303
    assert client.post("/team/departments", data={"name":"Copy", "code":"ops"}).status_code == 409
    with client.application.app_context():
        ops = Department.query.filter_by(code="OPS").one()
        road = Department.query.filter_by(code="ROAD").one()
        ids = {}
        for name, role, department in [
            ("lead", "department_admin", ops), ("worker", "staff", ops),
            ("other", "staff", road), ("peer", "staff", ops)
        ]:
            user = User(username=name, email=name+"@example.invalid", role=role)
            set_password(user, "temporary team password")
            db.session.add(StaffAccess(user=user, enabled=True, department=department))
            db.session.flush()
            ids[name] = user.id
        ops_id, road_id = ops.id, road.id
        db.session.commit()

    def sign_in(name):
        browser = client.application.test_client()
        browser.get("/login")
        result = browser.post("/login", data={
            "username": name, "password": "temporary team password",
            "workspace": "team", "csrf": csrf(browser)
        })
        assert result.location == "/team"
        browser.environ_base["HTTP_X_CSRF_TOKEN"] = csrf(browser)
        return browser

    lead, worker, peer = map(sign_in, ("lead", "worker", "peer"))
    assert lead.get("/api/admin/dashboard").status_code == 403
    assert lead.get("/api/admin/operations").status_code == 403
    assert worker.get("/api/admin/operations").status_code == 403
    assert worker.get("/admin").status_code == 403
    assert lead.post("/team/departments", data={"code":"AB", "name":"Other"}).status_code == 403
    record = client.post("/api/complaints", json={"complaint_type":"ENCAMPMENT"}).json
    ref = record["reference_number"].encode()
    cid = record["complaint_id"]
    path = f"/team/cases/{cid}"
    status = {"action":"status", "status":"in_progress"}
    assert client.patch(f"/api/admin/complaints/{cid}/assign", json={"agency":"OPS"}).status_code == 200
    assert ref not in lead.get("/team").data
    assert lead.post(path, data=status).status_code == 404
    assert client.post(path, data={"action":"route", "department":ops_id}).status_code == 303
    assert ref in lead.get("/team").data
    assert ref not in worker.get("/team").data
    api = "/api/v1/team"
    assert worker.get(api).json["total"] == 0
    assert lead.get(api + "?status=waiting").json["total"] == 1
    assert lead.get(api + "?q=camp").json["requests"][0]["id"] == cid
    assert {e["username"] for e in lead.get(api).json["employees"]} == {"worker", "peer"}
    assert lead.post(api + "/departments", data={"code":"XY","name":"Other"}).status_code == 403
    assert lead.post(api + "/cases/" + str(cid), data={"action":"delegate","member":ids["other"]}).status_code == 400
    assert lead.post(path, data={"action":"delegate", "member":ids["other"]}).status_code == 400
    assert lead.post(path, data={"action":"delegate", "member":ids["worker"]}).status_code == 303
    assert ref in worker.get("/team").data
    mine = worker.get(api).json
    assert mine["requests"][0]["staff_id"] == ids["worker"]
    assert not mine["employees"] and not mine["departments"]
    assert peer.get(api + "?q=camp").json["counts"]["all"] == 0
    assert peer.post(api + "/cases/" + str(cid), data=status).status_code == 404
    assert worker.post(path, data={"action":"delegate", "member":ids["peer"]}).status_code == 403
    assert peer.post(path, data=status).status_code == 404
    assert worker.post(path, data=status).status_code == 303
    assert client.get("/api/complaints/track/"+ref.decode()).json["status"] == "in_progress"
    if same_department:
        route = {"action": "route", "department": ops_id}
        assert client.post(path, data=route).status_code == 303
        assert ref in lead.get("/team").data
        assert ref not in worker.get("/team").data
        assert worker.post(path, data={"action": "status", "status": "resolved"}).status_code == 404
        assert client.get("/api/complaints/track/"+ref.decode()).json["status"] == "in_progress"
        assert client.post(path, data=route).status_code == 303
        with client.application.app_context():
            # Free-text agency, OPS, worker, then back to OPS. Ignore the retry.
            assert Assignment.query.filter_by(complaint_id=cid).count() == 4
        assert b"Already routed to OPS" in client.get("/team").data
        assert b"Current department: OPS" in client.get("/team").data
        delegate = {"action": "delegate", "member": ids["worker"]}
        assert lead.post(path, data=delegate).status_code == 303
        assert lead.post(path, data=delegate).status_code == 303
        with client.application.app_context():
            assert Assignment.query.filter_by(complaint_id=cid).count() == 5
        assert ref in worker.get("/team").data
        return
    assert client.post(path, data={"action":"route", "department":road_id}).status_code == 303
    for browser in (lead, worker):
        assert browser.get(api).json["total"] == 0
        assert browser.post(api + "/cases/" + str(cid), data=status).status_code == 404
        assert ref not in browser.get("/team").data
        assert browser.post(path, data=status).status_code == 404
    with client.application.app_context():
        db.session.get(Department, ops_id).active = False
        db.session.commit()
    assert worker.get("/team").location == "/login"


def test_public_validation(client):
    for prefix in ("/api", "/api/v1"):
        for path in ("/predict", "/complaints"):
            for invalid in ({"complaint_type": []}, {"borough": 1}, {"description": "a\x00b"},
                            {"descriptor": "x" * 256}, {"complaint_type": "ß" * 80}):
                result = client.post(prefix + path, json={"complaint_type": "ENCAMPMENT", **invalid})
                assert result.status_code == 400 and result.json["error"]
    large = client.post("/api/v1/complaints", json={"description": "x" * 66000})
    assert large.status_code == 413 and large.is_json
    from backend.models import Complaint
    with client.application.app_context():
        assert Complaint.query.count() == 0


def test_v1_public_timeline_and_private_actors(client):
    login_admin(client)
    record = client.post("/api/v1/complaints", json={
        "complaint_type": "ENCAMPMENT", "description": "Private text", "status": "resolved"
    }).json
    assert record["status"] == "submitted"
    path = f"/api/admin/complaints/{record['complaint_id']}"
    assert client.patch(path + "/assign", json={"agency": "OPS"}).status_code == 200
    for status in ("under_review", "in_progress"):
        assert client.patch(path + "/status", json={"status": status, "note": "Private"}).status_code == 200
    history = client.get(path + "/history").json
    assert history["assignments"][0]["assigned_by"] == "admin"
    assert history["status_history"][0]["changed_by"] == "admin"
    guest = client.application.test_client()
    assert guest.get(path + "/history").status_code == 401
    for prefix in ("/api", "/api/v1"):
        result = guest.get(prefix + "/complaints/track/" + record["reference_number"].lower())
        assert result.headers["Cache-Control"] == "no-store"
        assert b"Private" not in result.data and b"admin" not in result.data
        changes = result.json["status_history"]
        assert [item["status"] for item in changes] == ["under_review", "in_progress"]
        assert all(set(item) == {"status", "changed_at"} for item in changes)


def test_operations_filters_and_latest_assignment(client):
    login_admin(client)
    path = "/api/admin/operations"
    assert client.get(path).json["total"] == 0
    for invalid in ("days=2", "page=-1", "page=no", "status=bad", "queue=bad"):
        assert client.get(path + "?" + invalid).status_code == 400
    record = client.post("/api/complaints", json={"complaint_type": "ENCAMPMENT",
                         "borough": "QUEENS", "description": "private"}).json
    cid = record["complaint_id"]
    response = client.get(path + "?days=7&queue=review&q=camp")
    assert response.cache_control.no_store and response.json["csrf"] == csrf(client)
    assert response.json["review"] == response.json["unassigned"] == 1
    assert response.json["boroughs"] == {"QUEENS": 1}
    assert response.json["months"][0]["count"] == 1
    assert b"private" not in response.data
    assert client.get(path + "?q=%25").json["total"] == 0
    assert client.get(path + "?page=2").json["requests"] == []
    admin = f"/api/admin/complaints/{cid}"
    assert client.patch(admin + "/assign", json={"agency": "OLD"}).status_code == 200
    assert client.get(path).json["workload"] == {"Agency · OLD": 1}
    assert client.post("/team/departments", data={"name": "Operations", "code": "OPS"}).status_code == 303
    dep = client.get(path).json["departments"][0]
    routed = client.post(f"/team/cases/{cid}", data={"action": "route", "department": dep["id"]},
                         headers={"Accept": "application/json"})
    assert routed.json["message"] == "Routed to OPS."
    data = client.get(path + "?department=OPS&queue=pending&category=ENCAMPMENT").json
    assert data["workload"] == {"OPS": 1}
    assert data["total"] == 1 and data["unassigned"] == 0
    assert client.get(path + "?queue=unassigned").json["total"] == 0
    assert client.patch(admin + "/status", json={"status": "resolved"}).status_code == 200
    assert client.get(path).json["workload"] == {}
    assert client.get(path + "?status=resolved").json["review"] == 1


def test_react_session_and_team_api(client):
    path = "/api/v1/session"
    queue = "/api/v1/team"
    assert client.get(queue).status_code == 401
    anonymous = client.get(path)
    assert anonymous.cache_control.no_store and anonymous.json["role"] is None
    assert client.post(path, data={"username":"admin"}).status_code == 403
    login_admin(client)
    token = client.environ_base.pop("HTTP_X_CSRF_TOKEN")
    assert client.post("/logout", data={"csrf":token}).status_code == 303
    initial = client.get(path).json["csrf"]
    result = client.post(path, data={"username":"admin", "password":"temporary administrator fixture",
                                     "csrf":initial, "workspace":"team"})
    assert result.json["role"] == "system_admin" and result.json["csrf"] != initial
    assert client.get(path).json["username"] == "admin"
    assert client.post(queue + "/departments", data={"csrf":initial}).status_code == 403
    create = {"csrf":result.json["csrf"], "code":"OPS","name":"Operations"}
    assert client.post(queue + "/departments", data=create).status_code == 201
    assert client.post(queue + "/departments", data=create).status_code == 409
    response = client.get(queue)
    assert response.cache_control.no_store and response.json["departments"][0]["code"] == "OPS"
    assert client.get(queue + "?page=abc").status_code == 400
    assert client.post("/logout", data={"csrf":result.json["csrf"]}).status_code == 303
    assert client.get(queue).status_code == 401


def test_insights_include_all_pages_and_only_valid_resolutions(client):
    from datetime import datetime, timedelta, timezone
    from backend.models import Complaint, StatusHistory

    login_admin(client)
    url = "/api/admin/operations?insights=1"
    assert client.get(url).json["insights"]["mean_seconds"] is None
    start = datetime.now(timezone.utc) - timedelta(days=10)
    with client.application.app_context():
        for i in range(15):
            row = Complaint(reference_number=f"TEST-{i}", complaint_type="Fixture",
                            created_at=start, status="resolved" if i < 3 else
                            "rejected" if i == 3 else "in_progress")
            db.session.add(row)
            if i < 2:
                for hours in ([2, 5] if i == 0 else [-1]):
                    db.session.add(StatusHistory(complaint=row, new_status="resolved",
                                                 changed_at=start + timedelta(hours=hours)))
        db.session.commit()
    data = client.get(url + "&page=2").json
    assert len(data["requests"]) == 5
    stats = data["insights"]
    assert stats["categories"] == {"Fixture": 15}
    assert stats["age"] == {"month": 11}
    assert stats["measured"] == 1 and stats["mean_seconds"] == 18000
    assert client.get(url + "&days=7").json["insights"]["categories"] == {}
    assert client.get(url + "&status=in_progress").json["insights"]["measured"] == 0


def test_routing_outage_preserves_unassigned_request(client, monkeypatch, caplog):
    from backend import predictor

    def unavailable():
        raise FileNotFoundError("sensitive file path")

    monkeypatch.setattr(predictor, "load_model", unavailable)
    login_admin(client)
    response = client.post("/api/v1/complaints", json={
        "complaint_type": "HEAT/HOT WATER", "description": "private narrative",
        "borough": "BROOKLYN", "location_type": "RESIDENTIAL BUILDING",
    })
    assert response.status_code == 201
    result = response.json
    assert result["prediction"]["reason"] == "model_unavailable"
    assert result["prediction"]["recommended_agency"] is None
    assert "sensitive file path" not in caplog.text and "private narrative" not in caplog.text
    tracked = client.get("/api/v1/complaints/track/" + result["reference_number"]).json
    assert tracked["prediction"]["status"] == "human_review"
    history = client.get(f"/api/admin/complaints/{result['complaint_id']}/history").json
    assert history["model_version"] == predictor.VERSION
    assert history["routing"]["reason"] == "model_unavailable"
    assert history["routing"]["score"] is None
    monitor = client.get("/api/admin/operations?insights=1").json["insights"]["routing"]
    assert monitor["versions"][0]["unavailable"] == 1
    assert history["assignments"] == []


def test_unknown_category_review_on_both_api_versions(client):
    for path in ("/api/predict", "/api/v1/predict"):
        result = client.post(path, json={"complaint_type": "FUTURE CATEGORY"})
        assert result.status_code == 200
        assert result.json["reason"] == "unknown_category"
        assert result.json["recommended_agency"] is None


def test_admin_intake_evidence_and_filtered_monitoring(client):
    from backend.models import Complaint, Prediction

    def predict(fields):
        return dict(status="human_review", recommended_agency=None, reason="low_confidence",
                    model_version="fixture", model_score=0.96999, score_threshold=0.97)

    client.application.extensions["predict_agency"] = predict
    fields = {"complaint_type": "METER"}
    base = "/api/v1/complaints"
    result = client.post(base, json=fields).json
    tracked = client.get(base + "/track/" + result["reference_number"]).json
    for public in [result["prediction"], tracked["prediction"],
                   client.post("/api/v1/predict", json=fields).json]:
        assert "model_score" not in public and "score_threshold" not in public

    login_admin(client)
    path = f"/api/admin/complaints/{result['complaint_id']}/history"
    assert client.get(path).json["routing"] == dict(
        reason="low_confidence", score=0.96999, threshold=0.97, status="human_review", agency=None)
    with client.application.app_context():
        old = Complaint(reference_number="OLD", complaint_type="OTHER", status="resolved")
        db.session.add(Prediction(complaint=old, prediction_status="human_review"))
        db.session.commit()
        old_id = old.id
    old = client.get(f"/api/admin/complaints/{old_id}/history").json["routing"]
    assert old["reason"] is None and old["score"] is None and old["threshold"] is None
    url = "/api/admin/operations?insights=1"
    assert client.get(url).json["insights"]["routing"]["review_reasons"] == {
        "low_confidence": 1, "not_recorded": 1}
    monitor = client.get(url + "&category=METER").json["insights"]["routing"]
    assert monitor["versions"] == [dict(model_version="fixture", total=1, reviewed=1,
                                        suggested=0, unavailable=0)]
    assert monitor["review_reasons"] == {"low_confidence": 1}
