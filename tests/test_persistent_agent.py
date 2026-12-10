from unittest.mock import Mock

import pytest

from sentinel_ai.agent.decisions import (
    ScriptedDecisionProvider,
)
from sentinel_ai.agent.persistent import (
    PersistentInvestigationAgent,
)
from sentinel_ai.memory.errors import (
    InvalidTransition,
)
from sentinel_ai.memory.sqlite import (
    SQLiteInvestigationRepository,
)
from sentinel_ai.models.agent import (
    InvestigationRequest,
    ToolResult,
)


def make_request():
    return InvestigationRequest(
        namespace="sentinel-agent",
        service_name="payments",
        objective="Investigate availability",
    )


def success(call):
    observations = {}

    if call.tool_name == "get_deployment":
        observations = {
            "desired_replicas": 2,
            "ready_replicas": 2,
        }

    if call.tool_name == "list_service_endpoints":
        observations = {
            "ready_endpoints": 0,
        }

    return ToolResult(
        call_id=call.call_id,
        tool_name=call.tool_name,
        status="success",
        observations=observations,
    )


def make_agent(path, executor):
    return PersistentInvestigationAgent(
        ScriptedDecisionProvider(),
        executor,
        SQLiteInvestigationRepository(path),
    )


def test_pause_and_resume(tmp_path):
    path = tmp_path / "memory.db"

    executor = Mock()
    executor.execute.side_effect = success

    agent = make_agent(path, executor)

    initial = agent.start(make_request())

    paused = agent.run(
        initial.investigation_id,
        pause_after=1,
    )

    assert paused.status == "paused"
    assert len(paused.observations) == 1

    new_executor = Mock()
    new_executor.execute.side_effect = success

    resumed_agent = make_agent(
        path,
        new_executor,
    )

    completed = resumed_agent.run(initial.investigation_id)

    assert completed.status == "completed"

    assert len(completed.observations) == 2

    new_executor.execute.assert_called_once()

    call = new_executor.execute.call_args.args[0]

    assert call.tool_name == "list_service_endpoints"


def test_crash_preserves_pending_call(tmp_path):
    path = tmp_path / "memory.db"

    executor = Mock()

    executor.execute.side_effect = KeyboardInterrupt()

    agent = make_agent(path, executor)

    initial = agent.start(make_request())

    with pytest.raises(KeyboardInterrupt):
        agent.run(initial.investigation_id)

    restored = agent.repository.load(initial.investigation_id)

    assert restored.status == "running"
    assert restored.pending_call is not None
    assert restored.observations == []

    pending_id = restored.pending_call.call_id

    recovery_executor = Mock()
    recovery_executor.execute.side_effect = success

    recovered = make_agent(
        path,
        recovery_executor,
    ).run(
        initial.investigation_id,
        allow_recovery=True,
    )

    assert recovered.status == "completed"

    assert recovered.observations[0].result.call_id == pending_id


def test_running_requires_explicit_recovery(tmp_path):
    executor = Mock()
    executor.execute.side_effect = KeyboardInterrupt()

    agent = make_agent(
        tmp_path / "memory.db",
        executor,
    )

    state = agent.start(make_request())

    with pytest.raises(KeyboardInterrupt):
        agent.run(state.investigation_id)

    with pytest.raises(InvalidTransition):
        agent.run(state.investigation_id)


def test_completed_cannot_resume(tmp_path):
    executor = Mock()
    executor.execute.side_effect = success

    agent = make_agent(
        tmp_path / "memory.db",
        executor,
    )

    state = agent.start(make_request())

    completed = agent.run(state.investigation_id)

    assert completed.status == "completed"

    with pytest.raises(InvalidTransition):
        agent.run(state.investigation_id)


def test_budget_survives_resume(tmp_path):
    executor = Mock()
    executor.execute.side_effect = success

    agent = make_agent(
        tmp_path / "memory.db",
        executor,
    )

    state = agent.start(
        make_request(),
        max_tool_calls=1,
    )

    agent.run(
        state.investigation_id,
        pause_after=1,
    )

    completed = agent.run(state.investigation_id)

    assert completed.status == "budget_exhausted"

    assert executor.execute.call_count == 1
