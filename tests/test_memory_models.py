import pytest
from pydantic import ValidationError

from sentinel_ai.models.agent import (
    InvestigationRequest,
    ToolCall,
)
from sentinel_ai.models.memory import (
    InvestigationState,
    call_fingerprint,
)


def test_fingerprint_ignores_argument_order():
    first = ToolCall(
        tool_name="list_events",
        arguments={
            "namespace": "sentinel-agent",
            "limit": 20,
        },
    )

    second = ToolCall(
        tool_name="list_events",
        arguments={
            "limit": 20,
            "namespace": "sentinel-agent",
        },
    )

    assert first.call_id != second.call_id

    assert call_fingerprint(first) == call_fingerprint(second)


def test_different_arguments_have_different_hashes():
    first = ToolCall(
        tool_name="list_events",
        arguments={"limit": 10},
    )

    second = ToolCall(
        tool_name="list_events",
        arguments={"limit": 20},
    )

    assert call_fingerprint(first) != call_fingerprint(second)


def test_state_roundtrip():
    state = InvestigationState(
        request=InvestigationRequest(
            namespace="sentinel-agent",
            service_name="payments",
            objective="Investigate availability",
        )
    )

    restored = InvestigationState.model_validate_json(state.model_dump_json())

    assert restored == state


def test_invalid_budget_rejected():
    with pytest.raises(ValidationError):
        InvestigationState(
            request=InvestigationRequest(
                namespace="sentinel-agent",
                service_name="payments",
                objective="Investigate availability",
            ),
            max_tool_calls=0,
        )


def test_existing_evidence_contract():
    from sentinel_ai.models.evidence import (
        IncidentEvidence,
    )

    assert {
        "logs",
        "resources",
        "errors",
    }.issubset(IncidentEvidence.model_fields)
