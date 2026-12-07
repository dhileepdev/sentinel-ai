import json
from pathlib import Path

import pytest

from sentinel_ai.grounding.catalog import (
    EvidenceCatalog,
)
from sentinel_ai.grounding.errors import (
    InvalidDiagnosisError,
    PolicyViolationError,
    UnknownReferenceError,
)
from sentinel_ai.grounding.validator import (
    GroundingValidator,
)
from sentinel_ai.models.grounded import (
    InvestigationContext,
)

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "evaluations"
    / "grounding"
    / "quota-incident.json"
)


def make_catalog(partial=False):

    context = InvestigationContext.model_validate_json(FIXTURE.read_bytes())

    context.partial = partial

    return EvidenceCatalog(context)


def valid_payload():

    return {
        "summary": ("Replica creation is constrained."),
        "status": "hypotheses_available",
        "hypotheses": [
            {
                "title": "CPU quota constraint",
                "explanation": ("New replica requests exceed remaining quota."),
                "confidence": "high",
                "evidence_ids": [
                    "E002",
                    "E003",
                    "E004",
                ],
                "finding_ids": ["F001"],
                "uncertainties": ["Contribution to HTTP errors is not established."],
            }
        ],
        "next_steps": [
            {
                "description": ("Inspect ReplicaSet events"),
                "category": "inspect_events",
                "evidence_ids": ["E002"],
            }
        ],
        "limitations": ["No per-replica traffic metrics."],
    }


def test_valid_diagnosis():

    result = GroundingValidator().validate(
        json.dumps(valid_payload()),
        make_catalog(),
    )

    assert len(result.hypotheses) == 1


def test_unknown_evidence():

    payload = valid_payload()

    payload["hypotheses"][0]["evidence_ids"].append("E999")

    with pytest.raises(UnknownReferenceError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )


def test_unknown_finding():

    payload = valid_payload()

    payload["hypotheses"][0]["finding_ids"] = ["F999"]

    with pytest.raises(UnknownReferenceError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )


def test_missing_finding_support():

    payload = valid_payload()

    payload["hypotheses"][0]["evidence_ids"] = ["E002"]

    with pytest.raises(PolicyViolationError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )


def test_partial_high_confidence():

    with pytest.raises(PolicyViolationError):
        GroundingValidator().validate(
            json.dumps(valid_payload()),
            make_catalog(partial=True),
        )


def test_high_confidence_without_finding():

    payload = valid_payload()

    payload["hypotheses"][0]["finding_ids"] = []

    with pytest.raises(PolicyViolationError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )


def test_duplicate_reference():

    payload = valid_payload()

    payload["hypotheses"][0]["evidence_ids"].append("E002")

    with pytest.raises(InvalidDiagnosisError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        '{"summary":"a","summary":"b"}',
        '{"value":NaN}',
        '{"value":Infinity}',
        "```json\n{}\n```",
    ],
)
def test_invalid_json(content):

    with pytest.raises(InvalidDiagnosisError):
        GroundingValidator().validate(
            content,
            make_catalog(),
        )


def test_unexpected_execution_field():

    payload = valid_payload()

    payload["next_steps"][0]["execute_command"] = "unexpected"

    with pytest.raises(InvalidDiagnosisError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )


def test_response_size_limit():

    with pytest.raises(InvalidDiagnosisError):
        GroundingValidator(max_response_bytes=10).validate(
            json.dumps(valid_payload()),
            make_catalog(),
        )


def test_inconsistent_status():

    payload = valid_payload()

    payload["status"] = "insufficient_evidence"

    with pytest.raises(PolicyViolationError):
        GroundingValidator().validate(
            json.dumps(payload),
            make_catalog(),
        )
