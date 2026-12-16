from conftest import login
from extensions import db
from models import User
from test_ranking_privacy_api import _batch


def test_student_teacher_and_admin_receive_role_trimmed_ranking_dtos(env):
    app, client, users = env
    batch = _batch(env)
    login(client, users["student"])
    student = client.get(f"/api/workflow/rankings/{batch.id}").json
    assert [row["student_id"] for row in student["entries"]] == ["S1"]
    assert student["allowed_actions"] == ["view"]
    login(client, users["admin"])
    admin = client.get(f"/api/workflow/rankings/{batch.id}").json
    assert len(admin["entries"]) == 1
    assert set(admin["allowed_actions"]) >= {"view", "export", "withdraw"}
    login(client, users["other"])
    assert client.get(f"/api/workflow/rankings/{batch.id}").status_code == 403


def test_teacher_cannot_forge_ranking_state_command(env):
    app, client, users = env
    batch = _batch(env)
    with app.app_context():
        teacher = db.session.get(User, users["other"])
        teacher.faculty_id = batch.faculty_id
        db.session.commit()
    login(client, users["other"])
    response = client.post(
        f"/api/workflow/rankings/{batch.id}/commands/withdraw",
        json={"version": batch.version, "reason": "伪造", "idempotency_key": "teacher-withdraw"},
    )
    assert response.status_code == 403
    with app.app_context():
        saved = db.session.get(type(batch), batch.id)
        assert saved.status == "published" and saved.version == 3


def test_ranking_list_filters_by_major_and_year_without_widening_access(env):
    _, client, users = env
    batch = _batch(env)
    scope = {"major_id": batch.major_id, "year": batch.year}
    login(client, users["admin"])
    path = "/api/workflow/rankings"
    assert [item["batch_id"] for item in client.get(path, query_string=scope).json["items"]] == [batch.id]
    assert client.get(path, query_string={**scope, "year": batch.year + 1}).json["items"] == []
    assert client.get(path, query_string={**scope, "major_id": batch.major_id + 1}).json["items"] == []
    assert client.get(path, query_string={**scope, "major_id": "invalid"}).status_code == 400
    login(client, users["other"])
    response = client.get(path, query_string=scope)
    assert response.status_code == 403 or response.json["items"] == []


def test_two_classmates_and_another_major_only_see_own_published_rank(env):
    from datetime import datetime
    from models import Major, Student
    from test_ranking_draft import _snapshot
    from use_cases.ranking import generate_ranking_draft, freeze_ranking_batch, publish_ranking_batch
    from workflow_models import RankingEntry

    _, client, users = env
    first = Student.query.filter_by(student_id="S1").one()
    other = Major(name="另一专业", department_id=first.department_id)
    db.session.add(other)
    db.session.flush()
    _snapshot(first, 80, "a" * 64)
    for sid, major_id, score in [("S2", first.major_id, 85), ("S3", other.id, 90)]:
        row = Student(student_id=sid, student_name=sid, faculty_id=first.faculty_id,
                      department_id=first.department_id, major_id=major_id, academic_score=score)
        db.session.add(row)
        db.session.flush()
        _snapshot(row, score, sid * 32)
        user = User(username=sid, name=sid, role="student", password="test", status="active",
                    student_id=sid, faculty_id=row.faculty_id, department_id=row.department_id, major_id=major_id)
        db.session.add(user)
        db.session.flush()
        users[sid] = user.id
    admin = db.session.get(User, users["admin"])
    batch, _ = generate_ranking_draft(2026, first.faculty_id, major_id=first.major_id,
        cutoff_at=datetime(2030, 1, 1), created_by=admin.id)
    freeze_ranking_batch(admin, batch, 1)
    publish_ranking_batch(admin, batch, 2)
    db.session.commit()
    assert {r.student_id for r in RankingEntry.query.filter_by(batch_id=batch.id)} == {"S1", "S2"}
    path = f"/api/workflow/rankings/{batch.id}"
    for account, sid, rank in [("student", "S1", 2), ("S2", "S2", 1)]:
        login(client, users[account])
        assert [(r["student_id"], r["rank"]) for r in client.get(path).json["entries"]] == [(sid, rank)]
    login(client, users["S3"])
    response = client.get(path)
    assert response.status_code in (403, 404) or response.json["entries"] == []
