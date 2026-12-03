import pytest

from sentinel_ai.diagnostics.slo import (
    assess_availability,
)


def test_healthy_service():

    result = assess_availability(error_percentage=0)

    assert result.burn_rate == 0
    assert result.breached is False
    assert result.budget_exhaustion_hours is None


def test_degraded_service():

    result = assess_availability(
        error_percentage=25,
        target_availability=99.9,
    )

    assert result.observed_availability == 75

    assert result.burn_rate == pytest.approx(250)

    assert result.budget_exhaustion_hours == pytest.approx(2.88)

    assert result.breached is True


@pytest.mark.parametrize(
    "error_percentage",
    [-1, 101, float("nan"), float("inf")],
)
def test_invalid_error_percentage(error_percentage):

    with pytest.raises(ValueError):
        assess_availability(error_percentage=error_percentage)


def test_invalid_slo():

    with pytest.raises(ValueError):
        assess_availability(
            error_percentage=10,
            target_availability=100,
        )
