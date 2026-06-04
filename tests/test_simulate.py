import pytest
from simulate import (
    EXTINCTION_FLOOR,
    SPECIES,
    SPECIES_DYNAMIC,
    SimulationState,
    _adaptive_strategy,
    _boom_bust_strategy,
    _mimic_strategy,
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


# ---------------------------------------------------------------------------
# Dynamic-strategy behavior: the README contract says Adaptive/Mimic/Boom-Bust
# respond to game state, not just sit on a static allocation. These tests
# pin the contract that the engine actually implements that.
# ---------------------------------------------------------------------------


def test_adaptive_shifts_to_reproduce_when_pool_is_poor():
    """With a depleted pool, Adaptive should weight reproduce and defend
    heavily (>= 80% combined) and barely harvest."""
    state = SimulationState(pool=150.0, initial_tokens=1000.0)
    h, d, r = _adaptive_strategy(state, "Adaptive", 1)
    assert h < 0.2, f"Adaptive should harvest little on a depleted pool, got {h}"
    assert d + r >= 0.8, f"Adaptive should defend+reproduce on a depleted pool, got d={d} r={r}"
    assert abs((h + d + r) - 1.0) < 1e-6


def test_adaptive_shifts_to_harvest_when_pool_is_rich():
    """With a rich pool, Adaptive should weight harvest heavily."""
    state = SimulationState(pool=50000.0, initial_tokens=1000.0)
    h, d, r = _adaptive_strategy(state, "Adaptive", 1)
    assert h > 0.5, f"Adaptive should harvest aggressively on a rich pool, got {h}"
    assert abs((h + d + r) - 1.0) < 1e-6


def test_mimic_copies_current_leader():
    """If Breeder is the leader, Mimic's allocation equals Breeder's."""
    state = SimulationState(
        pool=10000.0,
        initial_tokens=1000.0,
        species_tokens={
            "Sustainable": 2000.0,
            "Breeder": 9000.0,   # leader
            "Cooperator": 3000.0,
            "Locust": 500.0,
        },
    )
    h, d, r = _mimic_strategy(state, "Mimic", 1)
    assert abs(h - 0.2) < 1e-6 and abs(d - 0.2) < 1e-6 and abs(r - 0.6) < 1e-6


def test_mimic_falls_back_to_baseline_when_alone():
    """If every other species is extinct, Mimic uses its baseline."""
    state = SimulationState(
        pool=10000.0,
        initial_tokens=1000.0,
        species_tokens={"Mimic": 500.0},  # no other species
    )
    h, d, r = _mimic_strategy(state, "Mimic", 1)
    assert abs(h - 0.3) < 1e-6 and abs(d - 0.3) < 1e-6 and abs(r - 0.4) < 1e-6


def test_boom_bust_alternates_phase():
    """Boom-Bust alternates between harvest-heavy and reproduce-heavy."""
    boom_h, boom_d, boom_r = _boom_bust_strategy(
        SimulationState(), "Boom-Bust", 1
    )
    bust_h, bust_d, bust_r = _boom_bust_strategy(
        SimulationState(), "Boom-Bust", 3
    )
    # Boom phase: harvest dominates.
    assert boom_h > boom_r, f"boom phase should harvest > reproduce, got h={boom_h} r={boom_r}"
    # Bust phase: reproduce dominates.
    assert bust_r > bust_h, f"bust phase should reproduce > harvest, got h={bust_h} r={bust_r}"
    # Both phases still sum to 1.0
    assert abs((boom_h + boom_d + boom_r) - 1.0) < 1e-6
    assert abs((bust_h + bust_d + bust_r) - 1.0) < 1e-6


def test_dynamic_strategies_registered():
    """All three documented dynamic species are wired into the registry."""
    assert "Adaptive" in SPECIES_DYNAMIC
    assert "Mimic" in SPECIES_DYNAMIC
    assert "Boom-Bust" in SPECIES_DYNAMIC


def test_engine_uses_dynamic_allocations():
    """Run a generation and verify the recorded allocations for dynamic
    species match what their strategy functions produced (not placeholder
    fractions of 1/3 each)."""
    state = SimulationState(pool=10000.0, initial_tokens=1000.0)
    # Seed species_tokens for the dynamic species
    state.species_tokens["Adaptive"] = 1000.0
    state.species_tokens["Mimic"] = 1000.0
    state.species_tokens["Boom-Bust"] = 1000.0

    result = run_generation(state, generation=1)

    # Boom phase for generation 1: harvest 0.7, defend 0.15, reproduce 0.15.
    bb_alloc = result["allocations"]["Boom-Bust"]
    assert abs(bb_alloc["harvest_frac"] - 0.7) < 1e-6
    assert abs(bb_alloc["reproduce_frac"] - 0.15) < 1e-6

    # Pool is rich (>= rich_threshold = 700), so Adaptive acts as a harvester.
    adapt_alloc = result["allocations"]["Adaptive"]
    assert adapt_alloc["harvest_frac"] > 0.5


def test_extinction_recorded_in_result():
    """A species that collapses should appear in the extinctions list of
    the generation that drove it to zero."""
    state = SimulationState(
        pool=10000.0,
        initial_tokens=1.0,  # tiny stake -> survival collapses fast
        species_tokens={sp.name: 1.0 for sp in SPECIES},
    )
    result = run_generation(state, generation=1)
    # Every species is below the floor; they should all be marked extinct
    # by the end of this generation.
    assert len(result["extinctions"]) > 0
    for name in result["extinctions"]:
        assert result["species_tokens_after"][name] == 0.0


def test_extinct_species_recolonize():
    """An extinct species gets a recolonization grant at the start of the
    generation *after* the one that drove it extinct, so it can compete again."""
    state = SimulationState(
        pool=10000.0,
        initial_tokens=1000.0,
        species_tokens={"Locust": 0.0},
    )
    # Mark Locust as having gone extinct in the previous generation.
    state.last_extinctions = ["Locust"]

    run_generation(state, generation=1)
    # Recolonization step should have lifted Locust off the floor
    # before the generation's economy ran.
    assert state.species_tokens["Locust"] > EXTINCTION_FLOOR
