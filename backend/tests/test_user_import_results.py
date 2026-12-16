from io import BytesIO

from openpyxl import Workbook

from blueprints.user_bp import user_bp
from conftest import login
from extensions import db
from models import User


def test_import_result_and_retry_failed_rows_only(env):
    app, client, users = env
    app.register_blueprint(user_bp)
    login(client, users["admin"])
    with client.session_transaction() as state:
        state["role"] = "admin"

    def upload(rows):
        book = Workbook()
        book.active.append(["用户名", "姓名", "角色", "状态", "密码"])
        for row in rows:
            book.active.append(row)
        stream = BytesIO()
        book.save(stream)
        stream.seek(0)
        response = client.post("/api/admin/import-users", data={"file": (stream, "test.xlsx")})
        assert response.status_code == 200, response.json
        return response.json

    bad = ["audit02", "乙", "wrong", "active", "never-export"]
    failed = upload([bad])
    assert (failed["success_count"], failed["error_count"]) == (0, 1)
    mixed = upload([["audit01", "甲", "teacher", "active"], bad])
    assert (mixed["success_count"], mixed["error_count"]) == (1, 1)
    issue, = mixed["failed_rows"]
    assert issue["row"] == 3 and issue["columns"] == ["角色"]
    assert "密码" not in issue["values"] and "never-export" not in str(mixed)
    retry = upload([[issue["values"]["用户名"], "乙", "teacher", "active"]])
    assert (retry["success_count"], retry["error_count"]) == (1, 0)
    db.session.remove()
    assert User.query.filter(User.username.in_(["audit01", "audit02"])).count() == 2
