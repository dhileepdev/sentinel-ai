import json
from typing import Any

from pydantic import ValidationError

from sentinel_ai.grounding.catalog import (
    EvidenceCatalog,
)
from sentinel_ai.grounding.errors import (
    InvalidDiagnosisError,
    PolicyViolationError,
    UnknownReferenceError,
)
from sentinel_ai.models.grounded import (
    GroundedDiagnosis,
)


def reject_duplicate_keys(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:

    result: dict[str, Any] = {}

    for key, value in pairs:
        if key in result:
            raise InvalidDiagnosisError("Duplicate JSON property")

        result[key] = value

    return result


def reject_nonfinite(value: str) -> None:
    raise InvalidDiagnosisError("Non-finite JSON value")


class GroundingValidator:
    def __init__(
        self,
        max_response_bytes: int = 32_000,
    ):
        if max_response_bytes <= 0:
            raise ValueError("Invalid response size limit")

        self.max_response_bytes = max_response_bytes

    def _parse(
        self,
        content: str,
    ) -> GroundedDiagnosis:

        if len(content.encode("utf-8")) > self.max_response_bytes:
            raise InvalidDiagnosisError("Diagnosis response exceeds limit")

        try:
            payload = json.loads(
                content,
                object_pairs_hook=(reject_duplicate_keys),
                parse_constant=reject_nonfinite,
            )

            return GroundedDiagnosis.model_validate(payload)

        except (
            ValueError,
            ValidationError,
            RecursionError,
        ) as exc:
            raise InvalidDiagnosisError("Invalid structured diagnosis") from exc

    @staticmethod
    def _validate_references(
        references: list[str],
        available: set[str],
    ) -> None:

        if len(references) != len(set(references)):
            raise InvalidDiagnosisError("Duplicate reference")

        if not set(references).issubset(available):
            raise UnknownReferenceError("Diagnosis references unknown data")

    def validate(
        self,
        content: str,
        catalog: EvidenceCatalog,
    ) -> GroundedDiagnosis:

        diagnosis = self._parse(content)

        evidence_ids = set(catalog.evidence)

        finding_ids = set(catalog.findings)

        if diagnosis.status == "hypotheses_available" and not diagnosis.hypotheses:
            raise PolicyViolationError("Missing hypotheses")

        if diagnosis.status == "insufficient_evidence" and diagnosis.hypotheses:
            raise PolicyViolationError("Inconsistent diagnosis status")

        for hypothesis in diagnosis.hypotheses:
            self._validate_references(
                hypothesis.evidence_ids,
                evidence_ids,
            )

            self._validate_references(
                hypothesis.finding_ids,
                finding_ids,
            )

            cited_evidence = set(hypothesis.evidence_ids)

            for finding_id in hypothesis.finding_ids:
                supporting = catalog.finding_evidence(finding_id)

                if not supporting.issubset(cited_evidence):
                    raise PolicyViolationError("Finding support is missing")

            if hypothesis.confidence == "high":
                if catalog.context.partial:
                    raise PolicyViolationError("High confidence with partial data")

                if not hypothesis.finding_ids:
                    raise PolicyViolationError("High confidence requires findings")

        for step in diagnosis.next_steps:
            self._validate_references(
                step.evidence_ids,
                evidence_ids,
            )

        return diagnosis
