import pytest
from simulate import (
    SPECIES,
    SimulationState,
    run_generation,
    run_simulation,
    Species,
)


def test_species_allocations_sum_to_one():
    for sp in SPECIES:
        total = sp.harvest + sp.defend + sp.reproduce
        assert abs(total - 1.0) < 1e-6, f"{sp.name} allocations do not sum to 1.0"


def test_simulation_runs_eight_generations():
    state = run_simulation(8)
    assert len(state.history) == 8
    assert state.pool > 0
    assert len(state.species_tokens) == 10


def test_locust_tends_to_struggle():
    """Aggressive harvester should be punished by the mechanics (illustrative)."""
    state = run_simulation(8)
    locust_final = state.species_tokens.get("Locust", 0)
    # Locust starts at 1000, ends at 0 in the current model (extinct)
    assert locust_final < 500


def test_cooperator_and_breeder_compound():
    """Pro-social and high-reproduce strategies should grow."""
    state = run_simulation(8)
    cooperator = state.species_tokens.get("Cooperator", 0)
    breeder = state.species_tokens.get("Breeder", 0)
    assert cooperator > 5000
    assert breeder > 5000


def test_no_negative_tokens():
    state = run_simulation(8)
    for tokens in state.species_tokens.values():
        assert tokens >= 0
