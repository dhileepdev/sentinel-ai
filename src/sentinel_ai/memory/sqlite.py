import os
import sqlite3
from contextlib import closing
from pathlib import Path

from pydantic import ValidationError

from sentinel_ai.memory.errors import (
    CorruptCheckpoint,
    InvestigationAlreadyExists,
    InvestigationNotFound,
    PersistenceError,
    RevisionConflict,
)
from sentinel_ai.models.memory import (
    InvestigationState,
    utc_now,
)


class SQLiteInvestigationRepository:
    def __init__(
        self,
        path: str | Path,
        max_state_bytes: int = 1_048_576,
    ):
        self.path = Path(path)
        self.max_state_bytes = max_state_bytes

        if max_state_bytes <= 0:
            raise ValueError("State size budget must be positive")

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

        # Create new database files with restrictive
        # permissions before SQLite opens them.
        fd = os.open(
            self.path,
            os.O_CREAT | os.O_RDWR,
            0o600,
        )
        os.close(fd)

        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path,
            timeout=5,
        )

        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA busy_timeout = 5000")

        connection.execute("PRAGMA synchronous = FULL")

        return connection

    def _initialize(self) -> None:
        try:
            with closing(self._connect()) as db:
                db.execute("PRAGMA journal_mode = WAL")

                with db:
                    db.execute("""
                        CREATE TABLE IF NOT EXISTS
                        investigations (
                            investigation_id
                                TEXT PRIMARY KEY,
                            revision
                                INTEGER NOT NULL,
                            status
                                TEXT NOT NULL,
                            state_json
                                TEXT NOT NULL,
                            updated_at
                                TEXT NOT NULL
                        )
                    """)

        except sqlite3.Error as exc:
            raise PersistenceError("Database initialization failed") from exc

    def _serialize(
        self,
        state: InvestigationState,
    ) -> str:
        payload = state.model_dump_json()

        if len(payload.encode("utf-8")) > self.max_state_bytes:
            raise PersistenceError("Checkpoint exceeds storage budget")

        return payload

    def create(
        self,
        state: InvestigationState,
    ) -> InvestigationState:

        if state.revision != 0:
            raise PersistenceError("New state must have revision zero")

        payload = self._serialize(state)

        try:
            with closing(self._connect()) as db, db:
                db.execute(
                    """
                        INSERT INTO investigations
                        VALUES (?, ?, ?, ?, ?)
                        """,
                    (
                        state.investigation_id,
                        state.revision,
                        state.status,
                        payload,
                        state.updated_at.isoformat(),
                    ),
                )

        except sqlite3.IntegrityError as exc:
            raise InvestigationAlreadyExists(state.investigation_id) from exc

        except sqlite3.Error as exc:
            raise PersistenceError("Checkpoint creation failed") from exc

        return state

    def load(
        self,
        investigation_id: str,
    ) -> InvestigationState:

        try:
            with closing(self._connect()) as db:
                row = db.execute(
                    """
                    SELECT revision, status, state_json
                    FROM investigations
                    WHERE investigation_id = ?
                    """,
                    (investigation_id,),
                ).fetchone()

        except sqlite3.Error as exc:
            raise PersistenceError("Checkpoint lookup failed") from exc

        if row is None:
            raise InvestigationNotFound(investigation_id)

        try:
            state = InvestigationState.model_validate_json(row["state_json"])

        except ValidationError as exc:
            raise CorruptCheckpoint("Invalid checkpoint schema") from exc

        if (
            state.investigation_id != investigation_id
            or state.revision != row["revision"]
            or state.status != row["status"]
        ):
            raise CorruptCheckpoint("Checkpoint metadata mismatch")

        return state

    def save(
        self,
        state: InvestigationState,
        *,
        expected_revision: int,
    ) -> InvestigationState:

        if state.revision != expected_revision:
            raise RevisionConflict("Unexpected state revision")

        updated = InvestigationState.model_validate(
            {
                **state.model_dump(),
                "revision": expected_revision + 1,
                "updated_at": utc_now(),
            }
        )

        payload = self._serialize(updated)

        try:
            with closing(self._connect()) as db, db:
                cursor = db.execute(
                    """
                        UPDATE investigations
                        SET revision = ?,
                            status = ?,
                            state_json = ?,
                            updated_at = ?
                        WHERE investigation_id = ?
                          AND revision = ?
                        """,
                    (
                        updated.revision,
                        updated.status,
                        payload,
                        updated.updated_at.isoformat(),
                        updated.investigation_id,
                        expected_revision,
                    ),
                )

                if cursor.rowcount != 1:
                    raise RevisionConflict("Checkpoint was modified by another runner")

        except sqlite3.Error as exc:
            raise PersistenceError("Checkpoint update failed") from exc

        return updated
