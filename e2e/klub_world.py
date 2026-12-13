"""Fixtures of the "Klub uzivo" tests: a home page with a night, and a factory for any Moon."""

import pytest


@pytest.fixture
def moon_night(home_sections, mars_fresh):
    """Factory ``night(phase, illumination)``: tonight's sky row with that Moon (real clock)."""
    from scenario_data.sky import make_night, tonight_date

    def night(phase: str = "waxing_gibbous", illumination: int = 78):
        return make_night(tonight_date(), moon_phase=phase, moon_illumination=illumination)

    return night


@pytest.fixture
def klub_home(home_sections, mars_fresh, sky_nights):
    """Home with a sky night (waxing gibbous, 78 %), Mars photos and every society block."""
    return None
