"""SQLite storage for normalized OCR in a single local host."""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest, digest
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time
from typing import Callable
from uuid import uuid4

from backend.app.core.exceptions import PhisLensError
from backend.app.schemas.normalized import ImageSnapshot, NormalizedConfirmationRequest, OcrDraft

TTL_SECONDS = 30 * 60
REPLAY_SECONDS = 10 * 60
LEASE_SECONDS = 120
MAX_ANALYSES = 32
MAX_ATTEMPTS = 5
MAX_SNAPSHOTS = 10
MAX_OPERATIONS = 64
MAX_DOCUMENT_BYTES = 1024 * 1024
APPLICATION_ID = 0x50484F43
SCHEMA_VERSION = 1
PROJECT_ROOT = Path(__file__).resolve().parents[3]

SCHEMA = (
    """CREATE TABLE metadata (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        hmac_key BLOB NOT NULL CHECK (length(hmac_key) = 32)
    )""",
    """CREATE TABLE analyses (
        id TEXT PRIMARY KEY,
        expires_at REAL NOT NULL,
        head_version INTEGER NOT NULL CHECK (head_version >= 1)
    )""",
    "CREATE INDEX analyses_expiry ON analyses(expires_at)",
    """CREATE TABLE attempts (
        analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
        session_id TEXT NOT NULL,
        attempt INTEGER NOT NULL CHECK (attempt >= 1),
        draft_version INTEGER NOT NULL CHECK (draft_version >= 1),
        active INTEGER NOT NULL CHECK (active IN (0, 1)),
        image_hash BLOB NOT NULL CHECK (length(image_hash) = 32),
        draft_json TEXT NOT NULL,
        PRIMARY KEY (analysis_id, session_id),
        UNIQUE (analysis_id, attempt),
        UNIQUE (analysis_id, draft_version)
    )""",
    "CREATE UNIQUE INDEX one_active_attempt ON attempts(analysis_id) WHERE active = 1",
    """CREATE TABLE snapshots (
        analysis_id TEXT NOT NULL,
        version INTEGER NOT NULL CHECK (version >= 2),
        session_id TEXT NOT NULL,
        published_at REAL NOT NULL,
        snapshot_json TEXT NOT NULL,
        PRIMARY KEY (analysis_id, version),
        UNIQUE (analysis_id, session_id, version),
        FOREIGN KEY (analysis_id, session_id) REFERENCES attempts(analysis_id, session_id) ON DELETE CASCADE
    )""",
    """CREATE TABLE confirmations (
        analysis_id TEXT NOT NULL,
        session_id TEXT NOT NULL,
        confirmation_id TEXT NOT NULL,
        fingerprint BLOB,
        state TEXT NOT NULL CHECK (state IN ('processing', 'retryable', 'published', 'spent')),
        snapshot_version INTEGER,
        PRIMARY KEY (analysis_id, session_id, confirmation_id),
        FOREIGN KEY (analysis_id, session_id) REFERENCES attempts(analysis_id, session_id) ON DELETE CASCADE,
        FOREIGN KEY (analysis_id, session_id, snapshot_version)
            REFERENCES snapshots(analysis_id, session_id, version) ON DELETE CASCADE,
        CHECK ((state = 'spent') = (fingerprint IS NULL)),
        CHECK ((state = 'published') = (snapshot_version IS NOT NULL))
    )""",
    """CREATE TABLE reservations (
        analysis_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        confirmation_id TEXT,
        token TEXT NOT NULL UNIQUE,
        base_version INTEGER NOT NULL,
        lease_until REAL NOT NULL,
        FOREIGN KEY (analysis_id, session_id) REFERENCES attempts(analysis_id, session_id) ON DELETE CASCADE,
        FOREIGN KEY (analysis_id, session_id, confirmation_id)
            REFERENCES confirmations(analysis_id, session_id, confirmation_id) ON DELETE CASCADE
    )""",
)


@dataclass(frozen=True)
class Reservation:
    analysis_id: str
    session_id: str
    base_version: int
    token: str
    draft: OcrDraft


@dataclass(frozen=True)
class ConfirmationPending:
    retry_after_seconds: int = 1


def _error(status: int, code: str, message: str) -> PhisLensError:
    return PhisLensError(message, status_code=status, code=code)


def _missing() -> PhisLensError:
    return _error(404, "ocr_session_not_found", "La sesión no existe o expiró.")


def _conflict() -> PhisLensError:
    return _error(409, "ocr_version_conflict", "La versión o la sesión del análisis cambió.")


def _busy() -> PhisLensError:
    return _error(409, "confirmation_in_progress", "Hay una operación OCR en curso para este análisis.")


def _capacity() -> PhisLensError:
    return _error(503, "ocr_capacity", "Se alcanzó un límite de almacenamiento OCR.")


def _unavailable() -> PhisLensError:
    return _error(503, "ocr_storage_unavailable", "El almacenamiento OCR no está disponible temporalmente.")


def _corrupt_snapshot() -> PhisLensError:
    return _error(500, "ocr_snapshot_corrupt", "No fue posible recuperar la confirmación OCR guardada.")


def _document(data: str) -> str:
    if len(data.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        raise _capacity()
    return data


def _configured_path() -> Path:
    configured = os.environ.get("PHISLENS_OCR_DB")
    if configured:
        return Path(configured).expanduser()
    root = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_STATE_HOME")
    return (Path(root) if root else Path.home() / ".local" / "state") / "PhisLens" / "ocr" / "sessions.sqlite3"


def get_ocr_store() -> OcrStore:
    return OcrStore(_configured_path())


class OcrStore:
    def __init__(self, path: Path, *, clock: Callable[[], float] | None = None):
        self.path = path
        self.clock = time.time if clock is None else clock

    def _prepare_path(self) -> Path:
        path = self.path.resolve()
        if path.is_relative_to(PROJECT_ROOT):
            raise _unavailable()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.name != "nt" and path.parent.stat().st_mode & 0o077:
            raise _unavailable()
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        if os.name != "nt" and path.stat().st_mode & 0o077:
            raise _unavailable()
        return path

    @contextmanager
    def _transaction(self):
        try:
            with closing(sqlite3.connect(self._prepare_path(), timeout=2)) as connection:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute("PRAGMA secure_delete = ON")
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    self._initialize(connection)
                    yield connection
        except (OSError, sqlite3.Error) as exc:
            raise _unavailable() from exc

    @staticmethod
    def _initialize(db):
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if app_id == APPLICATION_ID and version == SCHEMA_VERSION:
            return
        occupied = db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone()
        if app_id or version or occupied:
            raise _unavailable()
        for statement in SCHEMA:
            db.execute(statement)
        db.execute("INSERT INTO metadata VALUES (1, ?)", (secrets.token_bytes(32),))
        db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @staticmethod
    def _purge(db, now):
        db.execute("DELETE FROM analyses WHERE expires_at <= ?", (now,))
        db.execute(
            """UPDATE confirmations SET state='spent', fingerprint=NULL, snapshot_version=NULL
               WHERE state='published' AND EXISTS (
                   SELECT 1 FROM snapshots s
                   WHERE s.analysis_id=confirmations.analysis_id AND s.version=confirmations.snapshot_version
                     AND s.published_at <= ?
               )""", (now - REPLAY_SECONDS,),
        )

    def purge(self):
        with self._transaction() as db:
            self._purge(db, self.clock())

    @staticmethod
    def _insert_attempt(db, draft, image_hash):
        db.execute(
            "INSERT INTO attempts VALUES (?, ?, ?, ?, 1, ?, ?)",
            (draft.analysis_id, draft.ocr.session_id, draft.ocr.attempt, draft.content_version,
             image_hash, _document(draft.model_dump_json())),
        )

    def save_initial(self, draft: OcrDraft, image: bytes):
        image_hash = sha256(image).digest()
        with self._transaction() as db:
            now = self.clock()
            expires = draft.created_at.timestamp() + TTL_SECONDS
            if expires <= now:
                raise _missing()
            self._purge(db, now)
            if db.execute("SELECT count(*) FROM analyses").fetchone()[0] >= MAX_ANALYSES:
                raise _capacity()
            db.execute("INSERT INTO analyses VALUES (?, ?, 1)", (draft.analysis_id, expires))
            self._insert_attempt(db, draft, image_hash)

    @staticmethod
    def _session(db, analysis_id, session_id, now):
        row = db.execute(
            """SELECT a.head_version, a.expires_at, t.*
               FROM analyses a JOIN attempts t ON t.analysis_id=a.id
               WHERE a.id=? AND t.session_id=? AND a.expires_at > ?""",
            (analysis_id, session_id, now),
        ).fetchone()
        if row is None:
            raise _missing()
        return row

    @staticmethod
    def _fingerprint(db, payload):
        fields = payload.model_dump(exclude={"confirmation_id"}, exclude_unset=True)
        fields["contract"] = "normalized-v1"
        if "subject" in fields:
            fields["subject"] = fields["subject"].strip()
        encoded = json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        key = db.execute("SELECT hmac_key FROM metadata WHERE id=1").fetchone()[0]
        return digest(key, encoded, "sha256")

    @staticmethod
    def _release(db, row):
        if row["confirmation_id"] is not None:
            db.execute(
                """UPDATE confirmations SET state='retryable'
                   WHERE analysis_id=? AND session_id=? AND confirmation_id=? AND state='processing'""",
                (row["analysis_id"], row["session_id"], row["confirmation_id"]),
            )
        db.execute("DELETE FROM reservations WHERE analysis_id=? AND token=?", (row["analysis_id"], row["token"]))

    def _current_reservation(self, db, analysis_id, now):
        row = db.execute("SELECT * FROM reservations WHERE analysis_id=?", (analysis_id,)).fetchone()
        if row is not None and row["lease_until"] <= now:
            self._release(db, row)
            return None
        return row

    @staticmethod
    def _check_base(session, expected):
        if not session["active"] or session["head_version"] != expected:
            raise _conflict()

    @staticmethod
    def _reserve(db, session, now, confirmation_id=None):
        token = uuid4().hex
        db.execute(
            "INSERT INTO reservations VALUES (?, ?, ?, ?, ?, ?)",
            (session["analysis_id"], session["session_id"], confirmation_id, token, session["head_version"],
             min(now + LEASE_SECONDS, session["expires_at"])),
        )
        return Reservation(session["analysis_id"], session["session_id"], session["head_version"],
                           token, OcrDraft.model_validate_json(session["draft_json"]))

    @staticmethod
    def _restore(row, session):
        try:
            draft = OcrDraft.model_validate_json(session["draft_json"])
            snapshot = json.loads(row["snapshot_json"])
            ocr = snapshot["ocr"]
            if not isinstance(ocr, dict) or ocr.keys() != {"confirmed_at", "confirmed_version"}:
                raise _corrupt_snapshot()
            snapshot["original"] = draft.original
            snapshot["content"]["original_text"] = draft.content.original_text
            snapshot["ocr"] = {**draft.ocr.model_dump(), **ocr}
            restored = ImageSnapshot.model_validate(snapshot)
            if (restored.analysis_id != session["analysis_id"]
                    or restored.ocr.session_id != session["session_id"]
                    or restored.content_version != row["version"]):
                raise _corrupt_snapshot()
            return restored
        except (ValueError, TypeError, KeyError, RecursionError):
            # Includes JSON/Unicode decoding and Pydantic validation failures.
            raise _corrupt_snapshot() from None

    def reserve_confirmation(self, payload: NormalizedConfirmationRequest) -> Reservation | ConfirmationPending | ImageSnapshot:
        with self._transaction() as db:
            now = self.clock()
            session = self._session(db, payload.analysis_id, payload.session_id, now)
            key = (payload.analysis_id, payload.session_id, payload.confirmation_id)
            fingerprint = self._fingerprint(db, payload)
            op = db.execute(
                "SELECT * FROM confirmations WHERE analysis_id=? AND session_id=? AND confirmation_id=?", key
            ).fetchone()
            if op is not None:
                if op["state"] == "spent":
                    raise _missing()
                if op["state"] == "published":
                    row = db.execute(
                        "SELECT * FROM snapshots WHERE analysis_id=? AND version=?",
                        (payload.analysis_id, op["snapshot_version"]),
                    ).fetchone()
                    if row is None:
                        raise _corrupt_snapshot()
                    if now >= row["published_at"] + REPLAY_SECONDS:
                        raise _missing()
                    if not compare_digest(op["fingerprint"], fingerprint):
                        raise _error(409, "confirmation_payload_conflict", "La clave ya corresponde a otra confirmación.")
                    return self._restore(row, session)
                if not compare_digest(op["fingerprint"], fingerprint):
                    raise _error(409, "confirmation_payload_conflict", "La clave ya corresponde a otra confirmación.")
            self._check_base(session, payload.expected_content_version)
            reservation = self._current_reservation(db, payload.analysis_id, now)
            if reservation is not None:
                if reservation["session_id"] == payload.session_id and reservation["confirmation_id"] == payload.confirmation_id:
                    return ConfirmationPending()
                raise _busy()
            if db.execute("SELECT count(*) FROM snapshots WHERE analysis_id=?", key[:1]).fetchone()[0] >= MAX_SNAPSHOTS:
                raise _capacity()
            if op is None:
                if db.execute("SELECT count(*) FROM confirmations WHERE analysis_id=?", key[:1]).fetchone()[0] >= MAX_OPERATIONS:
                    raise _capacity()
                db.execute("INSERT INTO confirmations VALUES (?, ?, ?, ?, 'processing', NULL)", (*key, fingerprint))
            else:
                db.execute(
                    "UPDATE confirmations SET state='processing' WHERE analysis_id=? AND session_id=? AND confirmation_id=?",
                    key,
                )
            return self._reserve(db, session, now, payload.confirmation_id)

    def reserve_retry(self, analysis_id, session_id, expected_version, image: bytes) -> Reservation:
        image_hash = sha256(image).digest()
        with self._transaction() as db:
            now = self.clock()
            session = self._session(db, analysis_id, session_id, now)
            self._check_base(session, expected_version)
            if not compare_digest(image_hash, session["image_hash"]):
                raise _error(409, "ocr_image_conflict", "Reenvía la misma captura para reintentar OCR.")
            if self._current_reservation(db, analysis_id, now) is not None:
                raise _busy()
            if session["attempt"] >= MAX_ATTEMPTS:
                raise _capacity()
            return self._reserve(db, session, now)

    def _owned(self, db, ticket, now):
        session = self._session(db, ticket.analysis_id, ticket.session_id, now)
        self._check_base(session, ticket.base_version)
        reservation = db.execute(
            "SELECT * FROM reservations WHERE analysis_id=? AND token=? AND lease_until > ?",
            (ticket.analysis_id, ticket.token, now),
        ).fetchone()
        if reservation is None:
            raise _conflict()
        return session, reservation

    @staticmethod
    def _advance(db, ticket):
        db.execute("UPDATE analyses SET head_version=? WHERE id=?", (ticket.base_version + 1, ticket.analysis_id))
        db.execute("DELETE FROM reservations WHERE analysis_id=? AND token=?", (ticket.analysis_id, ticket.token))

    def publish_confirmation(self, ticket: Reservation, snapshot: ImageSnapshot) -> None:
        body = snapshot.model_dump(mode="json", exclude={
            "original": True, "content": {"original_text"},
            "ocr": set(type(snapshot.ocr).model_fields) - {"confirmed_at", "confirmed_version"},
        })
        stored = _document(json.dumps(body, ensure_ascii=False, separators=(",", ":")))
        with self._transaction() as db:
            now = self.clock()
            _, reservation = self._owned(db, ticket, now)
            if (reservation["confirmation_id"] is None or snapshot.analysis_id != ticket.analysis_id
                    or snapshot.ocr.session_id != ticket.session_id or snapshot.content_version != ticket.base_version + 1):
                raise _conflict()
            db.execute("INSERT INTO snapshots VALUES (?, ?, ?, ?, ?)",
                       (ticket.analysis_id, snapshot.content_version, ticket.session_id, now, stored))
            db.execute(
                """UPDATE confirmations SET state='published', snapshot_version=?
                   WHERE analysis_id=? AND session_id=? AND confirmation_id=?""",
                (snapshot.content_version, ticket.analysis_id, ticket.session_id, reservation["confirmation_id"]),
            )
            self._advance(db, ticket)

    def publish_retry(self, ticket: Reservation, draft: OcrDraft) -> None:
        with self._transaction() as db:
            session, reservation = self._owned(db, ticket, self.clock())
            if (reservation["confirmation_id"] is not None or draft.analysis_id != ticket.analysis_id
                    or draft.content_version != ticket.base_version + 1
                    or draft.ocr.attempt != session["attempt"] + 1 or draft.original != ticket.draft.original):
                raise _conflict()
            db.execute("UPDATE attempts SET active=0 WHERE analysis_id=? AND session_id=?",
                       (ticket.analysis_id, ticket.session_id))
            self._insert_attempt(db, draft, session["image_hash"])
            self._advance(db, ticket)

    def release(self, ticket: Reservation) -> None:
        with self._transaction() as db:
            row = db.execute("SELECT * FROM reservations WHERE analysis_id=? AND token=?",
                             (ticket.analysis_id, ticket.token)).fetchone()
            if row is not None:
                self._release(db, row)

