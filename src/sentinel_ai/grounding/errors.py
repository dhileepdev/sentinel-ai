class GroundingError(Exception):
    code = "grounding_error"


class InvalidCatalogError(GroundingError):
    code = "invalid_catalog"


class InvalidDiagnosisError(GroundingError):
    code = "invalid_diagnosis"


class UnknownReferenceError(GroundingError):
    code = "unknown_reference"


class PolicyViolationError(GroundingError):
    code = "policy_violation"


class DataEgressDeniedError(GroundingError):
    code = "data_egress_denied"
