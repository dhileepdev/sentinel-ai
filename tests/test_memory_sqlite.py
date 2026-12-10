import sqlite3

import pytest

from sentinel_ai.memory.errors import (
    CorruptCheckpoint,
    InvestigationAlreadyExists,
    InvestigationNotFound,
    PersistenceError,
    RevisionConflict,
)
from sentinel_ai.memory.sqlite import (
    SQLiteInvestigationRepository,
)
from sentinel_ai.models.agent import (
    InvestigationRequest,
)
from sentinel_ai.models.memory import (
    InvestigationState,
)


def new_state():
    return InvestigationState(
        request=InvestigationRequest(
            namespace="sentinel-agent",
            service_name="payments",
            objective="Investigate availability",
        )
    )


def test_checkpoint_survives_repository_restart(
    tmp_path,
):
    path = tmp_path / "memory.db"

    first = SQLiteInvestigationRepository(path)
    state = first.create(new_state())

    second = SQLiteInvestigationRepository(path)

    restored = second.load(state.investigation_id)

    assert restored == state


def test_duplicate_investigation_rejected(tmp_path):
    repo = SQLiteInvestigationRepository(tmp_path / "memory.db")

    state = repo.create(new_state())

    with pytest.raises(InvestigationAlreadyExists):
        repo.create(state)


def test_missing_investigation(tmp_path):
    repo = SQLiteInvestigationRepository(tmp_path / "memory.db")

    with pytest.raises(InvestigationNotFound):
        repo.load("unknown-id")


def test_revision_conflict(tmp_path):
    repo = SQLiteInvestigationRepository(tmp_path / "memory.db")

    state = repo.create(new_state())

    runner_a = repo.load(state.investigation_id)

    runner_b = repo.load(state.investigation_id)

    committed = repo.save(
        runner_a,
        expected_revision=0,
    )

    assert committed.revision == 1

    with pytest.raises(RevisionConflict):
        repo.save(
            runner_b,
            expected_revision=0,
        )


def test_checkpoint_size_budget(tmp_path):
    repo = SQLiteInvestigationRepository(
        tmp_path / "memory.db",
        max_state_bytes=10,
    )

    with pytest.raises(PersistenceError):
        repo.create(new_state())


def test_corrupt_checkpoint_detected(tmp_path):
    path = tmp_path / "memory.db"

    repo = SQLiteInvestigationRepository(path)

    state = repo.create(new_state())

    db = sqlite3.connect(path)

    try:
        with db:
            db.execute(
                """
                UPDATE investigations
                SET state_json = ?
                WHERE investigation_id = ?
                """,
                (
                    "{invalid-json",
                    state.investigation_id,
                ),
            )
    finally:
        db.close()

    with pytest.raises(CorruptCheckpoint):
        repo.load(state.investigation_id)
