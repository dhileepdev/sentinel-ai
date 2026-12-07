from pathlib import Path

import pytest

from sentinel_ai.grounding.catalog import (
    EvidenceCatalog,
)
from sentinel_ai.grounding.errors import (
    InvalidCatalogError,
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


def load_context():
    return InvestigationContext.model_validate_json(FIXTURE.read_bytes())


def test_catalog_lookup():

    catalog = EvidenceCatalog(load_context())

    assert catalog.has_evidence("E001")
    assert catalog.has_finding("F001")

    assert catalog.finding_evidence("F001") == {
        "E002",
        "E003",
        "E004",
    }


def test_duplicate_evidence():

    context = load_context()

    context.evidence.append(context.evidence[0])

    with pytest.raises(InvalidCatalogError):
        EvidenceCatalog(context)


def test_unknown_finding_evidence():

    context = load_context()

    context.findings[0].evidence_ids = ["E999"]

    with pytest.raises(InvalidCatalogError):
        EvidenceCatalog(context)


def test_duplicate_finding():

    context = load_context()

    context.findings.append(context.findings[0])

    with pytest.raises(InvalidCatalogError):
        EvidenceCatalog(context)
