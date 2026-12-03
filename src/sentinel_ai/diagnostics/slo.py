import math

from pydantic import BaseModel


class SLOAssessment(BaseModel):
    target_availability: float
    observed_availability: float
    observed_error_percentage: float
    allowed_error_percentage: float
    burn_rate: float
    budget_exhaustion_hours: float | None
    breached: bool


def assess_availability(
    error_percentage: float,
    target_availability: float = 99.9,
    period_days: int = 30,
) -> SLOAssessment:

    if not math.isfinite(error_percentage) or not 0 <= error_percentage <= 100:
        raise ValueError("Error percentage must be between 0 and 100")

    if not 0 < target_availability < 100:
        raise ValueError("SLO target must be between 0 and 100")

    if period_days <= 0:
        raise ValueError("Evaluation period must be positive")

    allowed = 100 - target_availability
    burn_rate = error_percentage / allowed

    exhaustion = period_days * 24 / burn_rate if burn_rate > 0 else None

    return SLOAssessment(
        target_availability=target_availability,
        observed_availability=100 - error_percentage,
        observed_error_percentage=error_percentage,
        allowed_error_percentage=allowed,
        burn_rate=burn_rate,
        budget_exhaustion_hours=exhaustion,
        breached=error_percentage > allowed,
    )
