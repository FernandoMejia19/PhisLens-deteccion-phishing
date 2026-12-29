from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from io import BytesIO
import json
import sqlite3
import subprocess
import sys
from threading import Event
import time

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend.app.core.exceptions import PhisLensError
from backend.app.services import ocr_workflow_service as workflow
from backend.app.services.ocr_store import LEASE_SECONDS, OcrStore, REPLAY_SECONDS, TTL_SECONDS
from backend.main import app

IMAGE = "/api/v1/analyze/image?contract=normalized-v1"
CONFIRM = "/api/v1/analyze/image/confirm?contract=normalized-v1"


class Clock:
    def __init__(self):
        self.now = float(int(time.time()))

    def __call__(self):
        return self.now


def png(color="white"):
    with BytesIO() as stream:
        Image.new("RGB", (80, 80), color).save(stream, format="PNG")
        return stream.getvalue()


@pytest.fixture
def storage(tmp_path, monkeypatch):
    path = tmp_path / "sessions.sqlite3"
    clock = Clock()
    monkeypatch.setenv("PHISLENS_OCR_DB", str(path))
    monkeypatch.setenv("PHISLENS_DNS_ENABLED", "false")
    monkeypatch.setenv("PHISLENS_SAFE_BROWSING_ENABLED", "false")
    monkeypatch.setattr(workflow, "get_ocr_store", lambda: OcrStore(path, clock=clock))
    monkeypatch.setattr(workflow, "analyze_image_memory", lambda *_: {
        "raw_text": "From: original@example.org\nMensaje: Texto original",
        "document_type": "email", "ocr": {"mean_confidence": 0.8},
    })
    monkeypatch.setattr(workflow, "analyze_image_bytes", lambda *_: {
        "raw_text": "Texto en v1", "document_type": "text",
    })
    return path, clock


def upload(client, *, route=IMAGE, data=None, color="white"):
    return client.post(route, files={"image": ("capture.png", png(color), "image/png")}, data=data)


def draft_from(client):
    response = upload(client)
    assert response.status_code == 200, response.text
    return response.json()


def confirmation(draft, **overrides):
    return {
        "analysis_id": draft["analysis_id"], "session_id": draft["ocr"]["session_id"],
        "expected_content_version": draft["content_version"], "confirmation_id": "confirmation-one",
        "confirmed_channel": "email", "confirmed_text": "From: actual@example.org\nMensaje: Abre https://ejemplo.org/",
        **overrides,
    }


def rows(path, table):
    assert table in {"analyses", "attempts", "snapshots", "confirmations", "reservations"}
    with closing(sqlite3.connect(path)) as db:
        return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_draft_and_replay_survive_app_restart_and_new_process(storage):
    path, _ = storage
    with TestClient(app) as client:
        draft = draft_from(client)
    with TestClient(app) as client:
        payload = confirmation(draft)
        confirmed = client.post(CONFIRM, json=payload)
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["content_version"] == 2

    program = """import json, sys
from fastapi.testclient import TestClient
from backend.main import app
response = TestClient(app).post(sys.argv[1], json=json.loads(sys.stdin.read()))
print(json.dumps([response.status_code, response.json()]))
"""
    fresh = subprocess.run([sys.executable, "-B", "-c", program, CONFIRM], input=json.dumps(payload),
                           capture_output=True, text=True, check=True, timeout=45)
    assert json.loads(fresh.stdout.splitlines()[-1]) == [200, confirmed.json()]
    assert rows(path, "snapshots") == rows(path, "attempts") == rows(path, "confirmations") == 1


@pytest.mark.parametrize("damage", ["json", "missing_ocr", "invalid_score", "invalid_draft"])
def test_corrupt_replay_is_controlled_without_deleting_or_recomputing(storage, monkeypatch, caplog, damage):
    path, _ = storage
    client = TestClient(app)
    payload = confirmation(draft_from(client))
    assert client.post(CONFIRM, json=payload).status_code == 200
    secret = "texto-interno-que-no-debe-salir"
    with closing(sqlite3.connect(path)) as db, db:
        if damage == "invalid_draft":
            stored = "{" + secret
            db.execute("UPDATE attempts SET draft_json=?", (stored,))
        else:
            data = json.loads(db.execute("SELECT snapshot_json FROM snapshots").fetchone()[0])
            if damage == "missing_ocr":
                del data["ocr"]
            elif damage == "invalid_score":
                data["results"]["prediction"]["phishing_score"] = secret
            stored = "{" + secret if damage == "json" else json.dumps(data)
            db.execute("UPDATE snapshots SET snapshot_json=?", (stored,))

    def unexpected_inference(*args):
        pytest.fail("Un replay corrupto no debe reiniciar la inferencia.")

    monkeypatch.setattr(workflow, "confirm_normalized_image", unexpected_inference)
    response = client.post(CONFIRM, json=payload)
    assert response.status_code == 500
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == {"error": {
        "code": "ocr_snapshot_corrupt", "message": "No fue posible recuperar la confirmación OCR guardada."
    }}
    assert secret not in caplog.text
    with closing(sqlite3.connect(path)) as db:
        query = "SELECT draft_json FROM attempts" if damage == "invalid_draft" else "SELECT snapshot_json FROM snapshots"
        assert db.execute(query).fetchone()[0] == stored
        assert db.execute("SELECT state FROM confirmations").fetchone()[0] == "published"
    assert rows(path, "snapshots") == 1 and rows(path, "reservations") == 0


@pytest.mark.parametrize("fields", [
    {"expected_content_version": "0"},
    {"analysis_id": "unused-analysis", "session_id": "unused-session", "expected_content_version": "1"},
])
def test_v1_upload_ignores_extra_retry_fields(storage, fields):
    path, _ = storage
    client = TestClient(app)
    legacy = IMAGE.split("?")[0]
    plain = upload(client, route=legacy)
    extra = upload(client, route=legacy, data=fields)
    assert plain.status_code == extra.status_code == 200
    left, right = plain.json(), extra.json()
    assert left.keys() == right.keys()
    assert all(type(left[key]) is type(right[key]) for key in left)
    assert left["status"] == right["status"] == "awaiting_confirmation"
    assert "contract" not in right
    assert left["analysis_id"] != right["analysis_id"]
    assert not path.exists()


@pytest.mark.parametrize("version", ["1", "0", "no-numérico"])
def test_canonical_upload_validates_retry_fields_only_in_canonical_mode(storage, version):
    path, _ = storage
    client = TestClient(app)
    draft = draft_from(client)
    response = upload(client, data={
        "analysis_id": draft["analysis_id"], "session_id": draft["ocr"]["session_id"],
        "expected_content_version": version,
    })
    if version == "1":
        assert response.status_code == 200, response.text
        retried = response.json()
        assert retried["analysis_id"] == draft["analysis_id"]
        assert retried["ocr"]["attempt"] == 2 and retried["content_version"] == 2
        assert rows(path, "attempts") == 2
    else:
        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "validation_error"
        assert response.headers["Cache-Control"] == "no-store"
        assert rows(path, "attempts") == 1
    assert rows(path, "reservations") == 0


def test_idempotency_conflicts_and_sequential_correction(storage):
    path, _ = storage
    client = TestClient(app)
    draft = draft_from(client)
    first = confirmation(draft, subject="")
    published = client.post(CONFIRM, json=first)
    assert published.status_code == 200, published.text
    assert client.post(CONFIRM, json=dict(reversed(list(first.items())))).json() == published.json()
    for changed in (
        {**first, "confirmed_text": "Ahora es otro texto."},
        {key: value for key, value in first.items() if key != "subject"},
    ):
        conflict = client.post(CONFIRM, json=changed)
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "confirmation_payload_conflict"
    stale = client.post(CONFIRM, json={**first, "confirmation_id": "confirmation-two"})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "ocr_version_conflict"

    corrected = client.post(CONFIRM, json=confirmation(
        draft, confirmation_id="confirmation-two", expected_content_version=2, subject="Un asunto nuevo"
    ))
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["content_version"] == 3
    assert corrected.json()["ocr"]["attempt"] == 1
    assert corrected.json()["content"]["subject"]["value"] == "Un asunto nuevo"
    assert client.post(CONFIRM, json=first).json() == published.json()
    assert rows(path, "snapshots") == 2


def test_concurrent_confirmations_have_one_publication(storage, monkeypatch):
    path, _ = storage
    draft = draft_from(TestClient(app))
    payload = confirmation(draft)
    entered, resume = Event(), Event()
    infer = workflow.confirm_normalized_image
    calls = []

    def pause(*args):
        calls.append(args[0].confirmation_id)
        entered.set()
        assert resume.wait(30)
        return infer(*args)

    monkeypatch.setattr(workflow, "confirm_normalized_image", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(TestClient(app).post, CONFIRM, json=payload)
        try:
            assert entered.wait(20)
            identical = TestClient(app).post(CONFIRM, json=payload)
            assert identical.status_code == 202
            assert identical.json()["kind"] == "confirmation_pending"
            assert identical.headers["Retry-After"] == "1"
            changed = TestClient(app).post(CONFIRM, json={**payload, "confirmed_text": "Cambio"})
            assert changed.status_code == 409
            concurrent = TestClient(app).post(CONFIRM, json={**payload, "confirmation_id": "different-operation"})
            assert concurrent.status_code == 409
            assert concurrent.json()["error"]["code"] == "confirmation_in_progress"
            assert rows(path, "reservations") == 1 and rows(path, "snapshots") == 0
        finally:
            resume.set()
        published = first.result(timeout=30)

    assert published.status_code == 200, published.text
    assert TestClient(app).post(CONFIRM, json=payload).json() == published.json()
    assert calls == ["confirmation-one"]
    assert rows(path, "snapshots") == 1 and rows(path, "reservations") == 0


def test_stale_worker_cannot_publish_or_release_new_reservation(storage, monkeypatch):
    path, clock = storage
    draft = draft_from(TestClient(app))
    payload = confirmation(draft)
    entered, resume = Event(), Event()
    infer = workflow.confirm_normalized_image
    tickets = []

    def first_pause(*args):
        tickets.append(args[0].confirmation_id)
        if len(tickets) == 1:
            entered.set()
            assert resume.wait(30)
        return infer(*args)

    monkeypatch.setattr(workflow, "confirm_normalized_image", first_pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(TestClient(app).post, CONFIRM, json=payload)
        try:
            assert entered.wait(20)
            clock.now += LEASE_SECONDS
            recovered = TestClient(app).post(CONFIRM, json=payload)
            assert recovered.status_code == 200, recovered.text
        finally:
            resume.set()
        assert first.result(timeout=30).status_code == 409
    assert len(tickets) == 2 and rows(path, "snapshots") == 1
    assert TestClient(app).post(CONFIRM, json=payload).json() == recovered.json()


def test_replay_window_and_retention(storage):
    path, clock = storage
    client = TestClient(app)
    draft = draft_from(client)
    payload = confirmation(draft)
    confirmed = client.post(CONFIRM, json=payload)
    assert confirmed.status_code == 200
    clock.now += REPLAY_SECONDS - 1
    assert client.post(CONFIRM, json=payload).json() == confirmed.json()
    clock.now += 1
    assert client.post(CONFIRM, json=payload).status_code == 404
    OcrStore(path, clock=clock).purge()
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT state,fingerprint,snapshot_version FROM confirmations").fetchone() == (
            "spent", None, None
        )
    assert rows(path, "snapshots") == 1
    clock.now += TTL_SECONDS - REPLAY_SECONDS
    assert client.post(CONFIRM, json={**payload, "confirmation_id": "confirmation-two",
                                     "expected_content_version": 2}).status_code == 404
    OcrStore(path, clock=clock).purge()
    for table in ("analyses", "attempts", "snapshots", "confirmations", "reservations"):
        assert rows(path, table) == 0


def test_expiry_at_publication_and_replay_capped_by_session(storage, monkeypatch):
    path, clock = storage
    client = TestClient(app)
    draft = draft_from(client)
    base = clock.now
    clock.now += TTL_SECONDS - 1
    payload = confirmation(draft)
    published = client.post(CONFIRM, json=payload)
    assert published.status_code == 200
    infer = workflow.confirm_normalized_image

    def expire(*args):
        result = infer(*args)
        clock.now = base + TTL_SECONDS
        return result

    monkeypatch.setattr(workflow, "confirm_normalized_image", expire)
    correction = confirmation(draft, expected_content_version=2, confirmation_id="late-operation")
    assert client.post(CONFIRM, json=correction).status_code == 404
    assert client.post(CONFIRM, json=payload).status_code == 404
    assert rows(path, "snapshots") == 1 and rows(path, "reservations") == 0


def test_failed_inference_then_failed_commit_are_retryable(storage, monkeypatch):
    path, _ = storage
    client = TestClient(app)
    payload = confirmation(draft_from(client))
    with monkeypatch.context() as patch:
        def unavailable(*_):
            raise PhisLensError("Temporal", status_code=503, code="inference_error")
        patch.setattr(workflow, "confirm_normalized_image", unavailable)
        assert client.post(CONFIRM, json=payload).status_code == 503
    assert rows(path, "snapshots") == rows(path, "reservations") == 0

    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TRIGGER simulate_interrupted_publication BEFORE UPDATE OF head_version ON analyses
                      BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
    interrupted = client.post(CONFIRM, json=payload)
    assert interrupted.status_code == 503
    assert interrupted.json()["error"]["code"] == "ocr_storage_unavailable"
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("SELECT head_version FROM analyses").fetchone()[0] == 1
        assert db.execute("SELECT state FROM confirmations").fetchone()[0] == "retryable"
        db.execute("DROP TRIGGER simulate_interrupted_publication")
    assert rows(path, "snapshots") == rows(path, "reservations") == 0
    assert client.post(CONFIRM, json=payload).status_code == 200
    assert rows(path, "snapshots") == 1


def test_retry_replaces_session_only_after_success(storage, monkeypatch):
    path, clock = storage
    client = TestClient(app)
    draft = draft_from(client)
    payload = confirmation(draft)
    first = client.post(CONFIRM, json=payload)
    assert first.status_code == 200
    retry = {"analysis_id": draft["analysis_id"], "session_id": draft["ocr"]["session_id"],
             "expected_content_version": 2}
    assert upload(client, data={"analysis_id": draft["analysis_id"]}).status_code == 422
    assert upload(client, data=retry, color="black").status_code == 409
    with monkeypatch.context() as patch:
        patch.setattr(workflow, "analyze_image_memory", lambda *_: {"raw_text": ""})
        assert upload(client, data=retry).status_code == 422
    assert rows(path, "attempts") == 1
    assert rows(path, "reservations") == 0

    clock.now += 10
    with monkeypatch.context() as patch:
        patch.setattr(workflow, "analyze_image_memory", lambda *_: {"raw_text": "OCR del segundo intento"})
        response = upload(client, data=retry)
    assert response.status_code == 200, response.text
    second = response.json()
    assert second["content_version"] == 3 and second["ocr"]["attempt"] == 2
    assert second["ocr"]["session_id"] != draft["ocr"]["session_id"]
    assert second["original"] == draft["original"] and second["created_at"] == draft["created_at"]
    assert second["content"]["original_text"]["value"] == "OCR del segundo intento"
    assert client.post(CONFIRM, json=payload).json() == first.json()
    assert client.post(CONFIRM, json=confirmation(
        draft, confirmation_id="confirmation-two", expected_content_version=3)).status_code == 409
    updated = client.post(CONFIRM, json=confirmation(second))
    assert updated.status_code == 200, updated.text
    assert updated.json()["content_version"] == 4
    assert updated.json()["original"] == draft["original"]
    assert rows(path, "attempts") == rows(path, "snapshots") == 2


def test_v1_works_with_unavailable_canonical_storage(storage, monkeypatch):
    def offline():
        raise PhisLensError("No disponible", status_code=503, code="ocr_storage_unavailable")

    monkeypatch.setattr(workflow, "get_ocr_store", offline)
    client = TestClient(app)
    legacy_route = IMAGE.split("?")[0]
    legacy_confirm = CONFIRM.split("?")[0]
    assert upload(client).status_code == 503
    legacy = upload(client, route=legacy_route)
    assert legacy.status_code == 200
    assert legacy.json()["status"] == "awaiting_confirmation" and "contract" not in legacy.json()
    body = {"analysis_id": legacy.json()["analysis_id"], "confirmed_text": "Texto confirmado"}
    assert client.post(legacy_confirm, json=body).json()["ocr"]["status"] == "confirmed"
    assert client.post(legacy_confirm, json=body).status_code == 404


def test_storage_refuses_database_owned_by_another_application(tmp_path):
    db_path = tmp_path / "tracking.db"
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("CREATE TABLE experiments (id INTEGER PRIMARY KEY)")
    with pytest.raises(PhisLensError) as failure:
        OcrStore(db_path).purge()
    assert failure.value.code == "ocr_storage_unavailable"
    with closing(sqlite3.connect(db_path)) as db:
        assert db.execute("SELECT name FROM sqlite_master").fetchall() == [("experiments",)]

