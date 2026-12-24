from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
URL = "/api/v1/pass-requests"


def headers(role):
    return {"X-Role": role, "X-Actor": f"test-{role}"}


def create(zone="general", days=1):
    body = {
        "visitor_name": "РРІР°РЅРѕРІ РРІР°РЅ", "visitor_document": "5004 123456",
        "purpose": "РџРµСЂРµРіРѕРІРѕСЂС‹", "access_zone": zone,
        "visit_date_from": date.today().isoformat(),
        "visit_date_to": (date.today() + timedelta(days=days - 1)).isoformat(),
    }
    response = client.post(URL, json=body, headers=headers("host"))
    assert response.status_code == 201, response.text
    return response.json()


def act(item, action, role, **body):
    return client.post(f"{URL}/{item['id']}/actions/{action}", json=body, headers=headers(role))


def to_check(zone="general", days=1):
    item = create(zone, days)
    assert act(item, "submit", "host").status_code == 200
    assert act(item, "accept", "bureau").json()["status"] == "on_check"
    return item


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_create_writes_history():
    item = create()
    assert item["status"] == "draft" and item["number"].startswith("PASS-")
    events = client.get(f"{URL}/{item['id']}/history").json()
    assert events[0]["action"] == "create" and events[0]["from_status"] is None


def test_full_path_to_completed():
    item = to_check()
    assert act(item, "security_pass", "security").json()["status"] == "on_check"
    assert act(item, "document_pass", "bureau").json()["status"] == "approved"
    assert act(item, "issue", "bureau", badge_number="B-1").json()["status"] == "issued"
    assert act(item, "return_pass", "bureau").json()["status"] == "completed"
    assert len(client.get(f"{URL}/{item['id']}/history").json()) == 7


@pytest.mark.parametrize("zone,days", [("restricted", 1), ("general", 5)])
def test_approval_required(zone, days):
    item = to_check(zone, days)
    act(item, "document_pass", "bureau")
    assert act(item, "security_pass", "security").json()["status"] == "on_approval"


def test_failed_branch_rejects_after_both_finish():
    item = to_check()
    first = act(item, "security_fail", "security", comment="Р§С‘СЂРЅС‹Р№ СЃРїРёСЃРѕРє")
    assert first.json()["status"] == "on_check"
    assert act(item, "document_pass", "bureau").json()["status"] == "rejected"


def test_branch_cannot_be_repeated():
    item = to_check()
    act(item, "security_pass", "security")
    assert act(item, "security_pass", "security").status_code == 409


def test_revision_and_resubmit():
    item = create()
    act(item, "submit", "host")
    assert act(item, "return_for_revision", "bureau").status_code == 422
    act(item, "return_for_revision", "bureau", comment="РЈС‚РѕС‡РЅРёС‚Рµ С†РµР»СЊ")
    result = act(item, "submit", "host", purpose="РџРѕСЃС‚Р°РІРєР° РѕР±РѕСЂСѓРґРѕРІР°РЅРёСЏ").json()
    assert result["status"] == "on_review"
    assert result["purpose"] == "РџРѕСЃС‚Р°РІРєР° РѕР±РѕСЂСѓРґРѕРІР°РЅРёСЏ"


def test_errors_have_common_format():
    item = create()
    cases = [
        (act(item, "issue", "bureau"), 409),
        (act(item, "submit", "security"), 403),
        (act({"id": str(uuid4())}, "submit", "host"), 404),
        (act(item, "submit", "host", badge_number="B-1"), 422),
        (client.post(URL, json={}, headers=headers("host")), 422),
    ]
    for response, code in cases:
        assert response.status_code == code, response.text
        assert set(response.json()) == {"error", "detail"}


def test_issue_requires_badge():
    item = to_check()
    act(item, "security_pass", "security")
    act(item, "document_pass", "bureau")
    assert act(item, "issue", "bureau").status_code == 422
    assert client.get(f"{URL}/{item['id']}").json()["status"] == "approved"


def test_list_filters_and_actions():
    item = create("restricted")
    response = client.get(URL, params={
        "status": ["draft", "revision"], "access_zone": "restricted", "limit": 100,
    })
    assert response.json()["total"] >= 1
    assert item["id"] in [row["id"] for row in response.json()["items"]]
    allowed = client.get(f"{URL}/{item['id']}/actions", headers=headers("host"))
    assert allowed.json() == {"actions": ["submit", "cancel"]}


def test_demo():
    raise AssertionError("Демонстрационная ошибка CI")

