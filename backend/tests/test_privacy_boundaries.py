"""Exercise authorization against a fresh, two-faculty database."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from blueprints.admin_bp import admin_bp
from blueprints.auth_bp import auth_bp
from blueprints.public_bp import public_bp
from blueprints.rule_bp import rule_bp
from blueprints.score_bp import score_bp
from blueprints.user_bp import user_bp
from conftest import login
from extensions import db
from legacy_models import Application
from material_models import MaterialRecord
from models import Captcha, Department, Major, PasswordReset, Student, SystemSettings, User
from services import password_recovery
from services.http_security import install_http_security


@pytest.fixture
def secured(env):
    app, client, users = env
    app.config.update(TRUSTED_ORIGINS={"https://ui.test"}, RESET_MAIL_FROM="system@example.org",
                      RESET_SMTP_HOST="smtp.invalid", RESET_SMTP_PORT=465)
    install_http_security(app)
    for bp in [score_bp, rule_bp, user_bp, auth_bp, admin_bp]:
        app.register_blueprint(bp)
    app.register_blueprint(public_bp, url_prefix="/api/public")
    dep = Department(name="外系", faculty_id=2)
    db.session.add(dep)
    db.session.flush()
    major = Major(name="外专业", department_id=dep.id)
    db.session.add(major)
    db.session.flush()
    db.session.add_all([
        Student(student_id="S2", student_name="同院", faculty_id=1, department_id=1, major_id=1),
        Student(student_id="S3", student_name="外院", faculty_id=2, department_id=dep.id, major_id=major.id),
    ])
    db.session.flush()
    for row in Student.query.all():
        db.session.add(Application(student_id=row.student_id, student_name=row.student_name,
            faculty_id=row.faculty_id, department_id=row.department_id, major_id=row.major_id,
            project_name="测试", status="pending", application_type="academic", self_score=0))
    for row in User.query.all():
        row.email = row.username + "@example.org"
    db.session.commit()
    return client, users


def test_anonymous_and_disabled_sessions(secured):
    client, users = secured
    endpoints = ["students", "students/ranking", "students/statistics?studentId=S1",
                 "applications", "applications/pending", "applications/1", "user/student",
                 "materials/honor/records", "user/other"]
    for path in endpoints:
        assert client.get("/api/" + path).status_code == 401, path
    assert client.post("/api/students/recalculate-comprehensive-scores?username=admin").status_code == 401
    assert client.patch("/api/rules/1/status").status_code == 401
    login(client, users["other"])
    db.session.get(User, users["other"]).status = "disabled"
    db.session.commit()
    for path in endpoints[:6]:
        assert client.get("/api/" + path).status_code == 401


def test_scope_precedes_filters_and_pagination(secured):
    client, users = secured
    for role, visible in (("student", {"S1"}), ("other", {"S3"}), ("admin", {"S1", "S2"})):
        login(client, users[role])
        result = client.get("/api/students?per_page=100").json
        assert result["total"] == len(visible)
        assert {row["student_id"] for row in result["students"]} == visible
        for path in ("applications", "applications/pending"):
            response = client.get("/api/" + path)
            assert {row["studentId"] for row in response.json} == visible
        ranking = client.get("/api/students/ranking")
        if role == "student":
            assert ranking.status_code == 403
            assert client.get("/api/students/statistics?studentId=S2").status_code == 403
            assert client.get("/api/applications/2").status_code == 403
        else:
            assert {row["student_id"] for row in ranking.json["students"]} == visible
        for sid in visible:
            assert client.get("/api/students/statistics?student_id=" + sid).status_code == 200
    login(client, users["other"])
    assert client.get("/api/students/statistics?studentId=S1").status_code == 404
    assert client.get("/api/students/statistics?studentId=000000").status_code == 404
    assert client.get("/api/students/statistics?studentId=abc").status_code == 400
    assert client.get("/api/students/ranking?faculty_id=1").json["total"] == 0
    assert client.get("/api/students?majorId=1").json["total"] == 0
    assert client.put("/api/user/profile", json={"facultyId": 1}).status_code == 403
    assert client.get("/api/user/student").status_code != 200


def test_invalid_and_duplicate_filters_are_never_dropped(secured):
    client, users = secured
    for value in ("", "abc", "1.5", "-1", "0", "2147483648", "1&facultyId=2", "1&faculty_id=1"):
        assert client.get("/api/rules?faculty_id=" + value).status_code == 400
    assert client.get("/api/rules?faculty_id=1").status_code == 200
    login(client, users["admin"])
    for path in ("students", "students/ranking", "applications", "applications/pending",
                 "admin/users", "materials/honor/records"):
        for arg in ("facultyId=abc", "department_id=-1", "majorId=1.5", "major_id=1&majorId=1"):
            assert client.get("/api/" + path + "?" + arg).status_code == 400, (path, arg)
    assert client.get("/api/admin/departments?faculty_id=abc").status_code == 400
    assert client.get("/api/admin/majors?department_id=abc").status_code == 400
    assert client.get("/api/admin/users?major=unknown").status_code == 400
    assert client.get("/api/applications?major=unknown").json == []


def test_cors_and_cross_site_writes(secured):
    client, users = secured
    login(client, users["admin"])
    for origin in ("https://untrusted.test", "https://ui.test.invalid", "null"):
        result = client.get("/api/students", headers={"Origin": origin})
        assert "Access-Control-Allow-Origin" not in result.headers
        assert "Access-Control-Allow-Credentials" not in result.headers
        assert client.post("/api/logout", headers={"Origin": origin}).status_code == 403
    for headers in ({"Referer": "https://untrusted.test/"}, {"Sec-Fetch-Site": "cross-site"}):
        assert client.post("/api/logout", headers=headers).status_code == 403
    for method in ("POST", "PATCH", "DELETE"):
        response = client.options("/api/students", headers={
            "Origin": "https://ui.test", "Access-Control-Request-Method": method})
        assert response.status_code == 403
        assert "Access-Control-Allow-Methods" not in response.headers
    response = client.options("/api/students", headers={
        "Origin": "https://ui.test", "Access-Control-Request-Method": "GET"})
    assert response.status_code == 204
    assert response.headers["Access-Control-Allow-Methods"] == "GET"
    result = client.get("/api/students", headers={"Origin": "https://ui.test"})
    assert result.headers["Access-Control-Allow-Origin"] == "https://ui.test"
    assert "no-store" in result.headers["Cache-Control"]


def captcha():
    token = str(uuid4())
    db.session.add(Captcha(token=token, text="test", user_identifier="fixture",
                           expired_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=2)))
    db.session.commit()
    return {"captcha": "test", "captchaToken": token}


def test_public_registration_never_creates_staff_or_claims_a_student(secured):
    client, users = secured
    payload = dict(username="S12345", name="新同学", password="example-test",
                   facultyId=1, departmentId=1, majorId=1)
    for role in ("teacher", "admin", "reviewer_level1", "reviewer_level2", "unexpected"):
        assert client.post("/api/register", json=dict(payload, role=role, **captcha())).status_code == 403
    assert User.query.count() == 3
    assert client.post("/api/register", json=dict(payload, role="student", **captcha())).status_code == 201
    assert User.query.filter_by(username="S12345").one().role == "student"
    db.session.add(Student(student_id="S12346", student_name="预置", faculty_id=1, department_id=1, major_id=1))
    db.session.commit()
    assert client.post("/api/register", json=dict(payload, username="S12346", role="student", **captcha())).status_code == 409
    login(client, users["admin"])
    assert client.post("/api/admin/create-users", json=dict(payload, username="staff01", role="teacher",
                                                            status="active")).status_code == 200
    assert User.query.filter_by(username="staff01").one().role == "teacher"


def test_email_challenge_and_session_invalidation(secured, monkeypatch):
    client, users = secured
    sent = []
    monkeypatch.setattr(password_recovery, "send_code", lambda address, code: sent.append((address, code)))
    user = db.session.get(User, users["student"])
    user.set_password("old-password")
    db.session.commit()
    old = client.application.test_client()
    assert old.post("/api/login", json=dict(username="student", password="old-password", **captcha())).status_code == 200
    payload = dict(username="student", newPassword="new-password")
    assert client.post("/api/reset-password", json=dict(payload, **captcha())).status_code == 400
    for name in ("student", "student", "missing", "admin"):
        result = client.post("/api/reset-password/code", json=dict(username=name, email="other@example.org", **captcha()))
        assert result.status_code == 202
    assert len(sent) == 1 and sent[0][0] == "student@example.org"
    code = sent[0][1]
    assert code != PasswordReset.query.one().digest
    assert client.post("/api/reset-password", json=dict(payload, emailCode=code)).status_code == 200
    assert user.check_password("new-password")
    assert client.post("/api/reset-password", json=dict(payload, emailCode=code)).status_code == 400
    assert old.get("/api/students").status_code == 401


def test_changing_recovery_address_requires_password_and_invalidates_old_code(secured, monkeypatch):
    client, users = secured
    user = db.session.get(User, users["student"])
    user.set_password("old-password")
    db.session.commit()
    sent = []
    monkeypatch.setattr(password_recovery, "send_code", lambda address, code: sent.append(code))
    assert password_recovery.issue_code(user) is None
    login(client, user.id)
    data = dict(email="changed@example.org")
    assert client.put("/api/user/profile", json=data).status_code == 403
    assert client.put("/api/user/profile", json=dict(data, currentPassword="old-password")).status_code == 200
    assert not password_recovery.redeem_code("student", sent[0], "new-password")


def test_mail_delivery_failure_revokes_the_code(secured, monkeypatch):
    client, users = secured

    def unavailable(*args):
        raise OSError("offline")

    monkeypatch.setattr(password_recovery, "send_code", unavailable)
    result = client.post("/api/reset-password/code", json=dict(username="student", **captcha()))
    assert result.status_code == 202
    assert PasswordReset.query.count() == 0


def test_shanghai_window_and_maintenance(secured):
    client, users = secured
    login(client, users["admin"])
    path = "/api/admin/system-settings"
    assert client.put(path, json=dict(applicationStart="invalid")).status_code == 400
    result = client.put(path, json=dict(applicationStart="2026-10-10T00:00:00Z",
                                         applicationEnd="2026-11-11T20:00:00+08:00", systemStatus="维护中"))
    assert result.status_code == 200
    settings = SystemSettings.query.one()
    assert settings.application_start == datetime(2026, 10, 10, 8)
    assert settings.application_end == datetime(2026, 11, 11, 20)
    assert client.get("/api/public/system-info").json["data"]["applicationState"] == "maintenance"
    db.session.get(User, users["student"]).set_password("student-password")
    db.session.commit()
    anon = client.application.test_client()
    response = anon.post("/api/login", json=dict(username="student", password="student-password", **captcha()))
    assert response.status_code == 503
    assert anon.get("/api/students").status_code == 401


def test_password_reset_migration_roundtrip():
    from importlib import import_module
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    migration = import_module("backend.migrations.versions.20261215_password_reset")
    with sa.create_engine("sqlite://").begin() as connection, Operations.context(MigrationContext.configure(connection)):
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.exec_driver_sql("CREATE TABLE user (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO user VALUES (1)")
        migration.upgrade()
        assert {c["name"] for c in sa.inspect(connection).get_columns("password_reset")} == set(PasswordReset.__table__.c.keys())
        connection.exec_driver_sql("INSERT INTO password_reset VALUES (1, 'digest', '2026-01-01', 0, NULL)")
        connection.exec_driver_sql("DELETE FROM user WHERE id=1")
        assert connection.exec_driver_sql("SELECT count(*) FROM password_reset").scalar() == 0
        migration.downgrade()
        assert not sa.inspect(connection).has_table("password_reset")


def test_admin_recovery_requires_another_admin_and_email(secured, monkeypatch):
    client, users = secured
    sent = []
    monkeypatch.setattr(password_recovery, "send_code", lambda address, code: sent.append((address, code)))
    path = f"/api/admin/users/{users['admin']}/reset-password"
    login(client, users["admin"])
    assert client.post(path, json={"approve": True}).status_code == 400
    login(client, users["other"])
    assert client.post(path, json={"approve": True}).status_code == 403
    reviewer = User(username="admin2", name="管理员二", role="admin", password="fixture")
    db.session.add(reviewer)
    db.session.commit()
    login(client, reviewer.id)
    assert client.post(path, json={"newPassword": "example-password"}).status_code == 400
    assert client.post(path, json={"approve": True}).status_code == 200
    assert PasswordReset.query.one().approved_by == reviewer.id
    assert sent[0][0] == "admin@example.org"
    assert client.post("/api/reset-password", json=dict(username="admin", newPassword="new-password",
                                                        emailCode=sent[0][1])).status_code == 200


def test_expiration_attempt_limits_and_missing_mail(secured, monkeypatch):
    client, users = secured
    sent = []
    monkeypatch.setattr(password_recovery, "send_code", lambda address, code: sent.append(code))
    user = db.session.get(User, users["student"])
    password_recovery.issue_code(user)
    payload = dict(username="student", newPassword="example-new")
    wrong = "00000000" if sent[0] != "00000000" else "11111111"
    for code in [wrong] * 5 + [sent[0]]:
        assert client.post("/api/reset-password", json=dict(payload, emailCode=code)).status_code == 400
    reset = PasswordReset.query.one()
    reset.attempts, reset.expires_at = 0, datetime(2000, 1, 1)
    db.session.commit()
    assert client.post("/api/reset-password", json=dict(payload, emailCode=sent[0])).status_code == 400
    client.application.config["RESET_SMTP_HOST"] = ""
    assert client.post("/api/reset-password/code", json=dict(username="student", **captcha())).status_code == 503
    assert user.password == "test"


@pytest.mark.parametrize("state,start,end", [
    ("upcoming", 2090, 2091), ("closed", 2001, 2002), ("unconfigured", None, None)])
def test_server_time_blocks_all_submission_routes(secured, state, start, end):
    client, users = secured
    login(client, users["student"])
    settings = SystemSettings.query.one()
    settings.application_start = datetime(start, 1, 1) if start else None
    settings.application_end = datetime(end, 1, 1) if end else None
    material = MaterialRecord(student_id="S1", faculty_id=1, category="volunteer", year=2028,
                              status="draft", data={}, analysis={})
    db.session.add(material)
    db.session.commit()
    assert client.get("/api/public/system-info").json["data"]["applicationState"] == state
    for action in ("submit", "reconfirm-submit", "appeal"):
        path = f"/api/materials/volunteer/records/{material.id}/{action}"
        result = client.post(path, json={"version": material.version})
        assert result.status_code == 409 and "申请" in result.json["error"]
    assert material.status == "draft"
    assert client.post("/api/applications", json={"projectName": "测试申请"}).status_code == 409
    draft = client.post("/api/applications", json={"applicationType": "academic", "projectName": "测试申请", "status": "draft"})
    assert draft.status_code == 201
    assert client.put(f"/api/applications/{draft.json['id']}", json={"status": "pending"}).status_code == 409
