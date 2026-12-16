"""Public authentication accepts existing accounts only."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from blueprints.auth_bp import auth_bp
from blueprints.user_bp import user_bp
from conftest import login
from extensions import db
from models import Captcha, Student, User


@pytest.fixture
def accounts(env):
    app, client, users = env
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    return app, client, users


def challenge():
    token = str(uuid4())
    db.session.add(Captcha(
        token=token, text="abcd", user_identifier="test-client",
        expired_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=5),
    ))
    db.session.commit()
    return {"captcha": "abcd", "captchaToken": token}


def test_retired_route_is_absent_and_old_clients_cannot_create_records(accounts):
    app, client, users = accounts
    assert "/api/register" not in {rule.rule for rule in app.url_map.iter_rules()}
    before = User.query.count(), Student.query.count()
    for role in ("student", "teacher"):
        response = client.post("/api/register", json={
            "username": "legacy01", "name": "旧客户端", "password": "test-only",
            "role": role, "facultyId": 1, "departmentId": 1, "majorId": 1, **challenge(),
        })
        assert response.status_code == 404
    login(client, users["student"])
    for path in ("create-users", "import-users"):
        assert client.post("/api/admin/" + path, json={}).status_code == 403
    db.session.remove()
    assert (User.query.count(), Student.query.count()) == before


@pytest.mark.parametrize("role", ["student", "teacher", "reviewer_level1", "reviewer_level2", "admin"])
def test_admin_provisioned_account_can_log_in(accounts, role):
    app, client, users = accounts
    login(client, users["admin"])
    payload = dict(username="person01", name="测试用户", password="test-only", role=role,
                   status="active", facultyId=1, departmentId=1, majorId=1)
    created = client.post("/api/admin/create-users", json=payload)
    assert created.status_code == 200, created.json
    response = app.test_client().post("/api/login", json={
        "username": payload["username"], "password": payload["password"], **challenge(),
    })
    assert response.status_code == 200, response.json
    assert response.json["user"]["role"] == role
    if role == "student":
        assert response.json["user"]["studentId"] == payload["username"]


def test_reset_preserves_existing_identity_and_does_not_provision(accounts):
    _, client, users = accounts
    before = User.query.count()
    for name, expected in [("unknown", 404), ("student", 200)]:
        result = client.post("/api/reset-password", json={
            "username": name, "newPassword": "test-changed", **challenge(),
        })
        assert result.status_code == expected
    response = client.post("/api/login", json={
        "username": "student", "password": "test-changed", **challenge(),
    })
    assert response.json["user"]["id"] == users["student"]
    assert User.query.count() == before
