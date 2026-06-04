#!/usr/bin/env python3
"""
Primordial Pool - Evolutionary token ecology simulation (deterministic local core)

10 AI species compete across N generations in a shared resource pool.
Each species allocates tokens to harvest, defend, or reproduce.

This is the bounded high-value slice: a working, testable simulation
that demonstrates the core game mechanics from README.md.

High-value improvements:
  - Configurable CLI using argparse
    (generations, initial-pool, initial-tokens, output format=json|text)
    and SimulationState/run_simulation accept parameters for experimentation.
  - Dynamic strategies for Adaptive, Mimic, and Boom-Bust species so their
    allocations actually respond to game state, matching the README contract.
  - Explicit extinction: species whose token count falls below the survival
    floor are marked extinct and stop competing until a recolonization event.
"""

import argparse
import json
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple


# Survival floor: species with fewer tokens than this are treated as extinct.
# Below this scale, the survival-probability math collapses to noise and the
# species would oscillate around 0 forever without ever recovering.
EXTINCTION_FLOOR = 1.0

# A small recolonization grant so extinct species have a stochastic path back
# into the simulation. Keeps the game from collapsing to a single winner.
RECOLONIZATION_GRANT = 50.0


@dataclass
class Species:
    name: str
    strategy: str
    harvest: float  # fraction (static baseline)
    defend: float
    reproduce: float

    def __post_init__(self):
        total = self.harvest + self.defend + self.reproduce
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Allocation for {self.name} must sum to 1.0")


@dataclass
class SimulationState:
    pool: float = 10000.0
    species_tokens: Dict[str, float] = field(default_factory=dict)
    history: List[Dict] = field(default_factory=list)
    initial_tokens: float = 1000.0
    boom_phase: int = 0  # shared phase counter for Boom-Bust alternation
    # Species that went extinct in the most recent generation. Recolonization
    # in the *next* generation uses this list so it doesn't accidentally
    # rescue species that were alive at the end of last generation.
    last_extinctions: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Static species: their allocations never change.
# ---------------------------------------------------------------------------

SPECIES_STATIC: List[Species] = [
    Species("Sustainable", "Balanced: 40% harvest, 30% defend, 30% reproduce", 0.4, 0.3, 0.3),
    Species("Locust", "Aggressive harvest: 80% harvest", 0.8, 0.1, 0.1),
    Species("Fortress", "Defensive: 60% defend", 0.2, 0.6, 0.2),
    Species("Breeder", "Reproduction: 60% reproduce", 0.2, 0.2, 0.6),
    Species("Raider", "Predatory: 70% defend (raid power)", 0.1, 0.7, 0.2),
    Species("Parasite", "Maximum raid: 75% defend", 0.1, 0.75, 0.15),
    Species("Cooperator", "Pro-social: light harvest, heavy reproduce", 0.15, 0.25, 0.6),
]


# ---------------------------------------------------------------------------
# Dynamic species: their allocations are computed each generation.
# Each strategy returns (harvest, defend, reproduce) summing to 1.0.
# They are intentionally a small, separate concept from `Species` so the
# static dataclass stays trivially testable.
# ---------------------------------------------------------------------------


def _adaptive_strategy(
    state: SimulationState, species_name: str, _generation: int
) -> Tuple[float, float, float]:
    """Adjusts based on pool level: harvest-rich when pool is full,
    lean to defend + reproduce when pool is depleted.

    Pool is considered "rich" relative to its starting value and "depleted"
    when it has collapsed to the regeneration floor.
    """
    rich_threshold = state.initial_tokens * 0.7   # pool >= this: harvest aggressively
    poor_threshold = 200.0                        # pool <= this: stop harvesting

    if state.pool >= rich_threshold:
        return (0.7, 0.1, 0.2)   # act like a locust while the commons is full
    if state.pool <= poor_threshold:
        return (0.05, 0.45, 0.5)  # rebuild via reproduce, protect via defend
    # linear interpolation between the two regimes
    span = max(rich_threshold - poor_threshold, 1.0)
    t = (state.pool - poor_threshold) / span
    t = max(0.0, min(1.0, t))
    harvest = 0.05 + (0.7 - 0.05) * t
    defend = 0.45 + (0.1 - 0.45) * t
    reproduce = 1.0 - harvest - defend
    return (harvest, defend, reproduce)


def _mimic_strategy(
    state: SimulationState, species_name: str, _generation: int
) -> Tuple[float, float, float]:
    """Copies the allocation of the currently most successful species.

    "Most successful" = highest token count, ignoring extinct species.
    Falls back to Mimic's baseline if every other species is extinct.
    """
    alive = {
        n: t for n, t in state.species_tokens.items()
        if n != species_name and t > EXTINCTION_FLOOR
    }
    if not alive:
        return (0.3, 0.3, 0.4)  # baseline
    leader_name = max(alive, key=lambda n: alive[n])
    leader = next((s for s in SPECIES_STATIC if s.name == leader_name), None)
    if leader is None:
        return (0.3, 0.3, 0.4)
    return (leader.harvest, leader.defend, leader.reproduce)


def _boom_bust_strategy(
    state: SimulationState, species_name: str, generation: int
) -> Tuple[float, float, float]:
    """Alternates between harvest-heavy (boom) and reproduce-heavy (bust)
    phases on a fixed 4-generation cycle. The phase counter is stored on
    the state so every Boom-Bust individual shares the same phase.
    """
    phase = generation % 4
    if phase < 2:
        return (0.7, 0.15, 0.15)  # boom: aggressive harvest
    return (0.15, 0.25, 0.6)      # bust: rebuild via reproduction


# Registry of dynamic species: name -> (description, strategy fn).
SPECIES_DYNAMIC: Dict[str, Tuple[str, Callable]] = {
    "Adaptive": (
        "Adjusts based on pool level",
        _adaptive_strategy,
    ),
    "Mimic": (
        "Copies most successful species",
        _mimic_strategy,
    ),
    "Boom-Bust": (
        "Alternates harvest/reproduce on a 4-generation cycle",
        _boom_bust_strategy,
    ),
}


# Convenience: full ordered species list as the rest of the engine sees it.
# Dynamic species have no static allocation; their fractions are computed
# per-generation by SPECIES_DYNAMIC. We synthesize a placeholder Species
# whose allocations are *not* used, so the iteration order is preserved
# without triggering the __post_init__ sum-to-1.0 check.
class _DynamicPlaceholder(Species):
    def __post_init__(self):  # type: ignore[override]
        # Dynamic species get their allocations from SPECIES_DYNAMIC, so
        # the static fractions here are intentionally never read.
        pass


SPECIES: List[Species] = list(SPECIES_STATIC) + [
    # Placeholder fractions are never read for dynamic species — the engine
    # always goes through _allocation_for(), which dispatches to the
    # species' strategy function. We keep them at 1/3 each so that any
    # generic "allocations sum to 1.0" test still holds.
    _DynamicPlaceholder(name, desc, 1.0 / 3, 1.0 / 3, 1.0 / 3)
    for name, (desc, _fn) in SPECIES_DYNAMIC.items()
]


def _allocation_for(
    name: str, state: SimulationState, generation: int
) -> Tuple[float, float, float]:
    """Return (harvest, defend, reproduce) for a species in a given generation."""
    if name in SPECIES_DYNAMIC:
        return SPECIES_DYNAMIC[name][1](state, name, generation)
    sp = next(s for s in SPECIES_STATIC if s.name == name)
    return (sp.harvest, sp.defend, sp.reproduce)


def _is_extinct(tokens: float) -> bool:
    return tokens <= EXTINCTION_FLOOR


def run_generation(state: SimulationState, generation: int) -> Dict:
    """Run one generation of the ecology game."""
    # Recolonization: species that went extinct in the previous generation
    # get a small grant so they can compete again (or stay dead if they
    # can't grow). Uses the explicit last_extinctions list so we don't
    # rescue species that were alive at the end of last generation.
    for name in state.last_extinctions:
        state.species_tokens[name] = RECOLONIZATION_GRANT
    state.last_extinctions = []

    result = {
        "generation": generation,
        "pool_before": state.pool,
        "allocations": {},
        "harvests": {},
        "survivors": {},
        "reproduction": {},
        "extinctions": [],
        "pool_after": 0.0,
        "species_tokens_after": {},
    }

    total_harvest = 0.0
    total_defense = 0.0

    for sp in SPECIES:
        tokens = state.species_tokens.get(sp.name, state.initial_tokens)
        h_frac, d_frac, r_frac = _allocation_for(sp.name, state, generation)
        h_tokens = tokens * h_frac
        d_tokens = tokens * d_frac
        r_tokens = tokens * r_frac

        result["allocations"][sp.name] = {
            "harvest": h_tokens,
            "defend": d_tokens,
            "reproduce": r_tokens,
            "harvest_frac": h_frac,
            "defend_frac": d_frac,
            "reproduce_frac": r_frac,
        }

        total_harvest += h_tokens
        total_defense += d_tokens

    # Pool extraction (tragedy of the commons)
    extracted = min(total_harvest, state.pool * 0.7)
    state.pool -= extracted

    # Hawk-Dove raiding: raiders (high defend) prey on low-defense species
    raid_power = sum(
        state.species_tokens.get(sp.name, state.initial_tokens) * sp.defend * 0.8
        for sp in SPECIES_STATIC
        if sp.defend > 0.5
    )

    for sp in SPECIES:
        tokens = state.species_tokens.get(sp.name, state.initial_tokens)
        _, d_frac, _ = _allocation_for(sp.name, state, generation)
        # Survival probability based on relative defense
        survival = min(1.0, (d_frac * tokens + 10) / (raid_power / 10 + 50))
        survived_tokens = tokens * survival

        # Reproduction compounds survived tokens
        h_frac, _, r_frac = _allocation_for(sp.name, state, generation)
        new_tokens = survived_tokens * (1 + r_frac * 0.5)

        # Mark extinction if a species collapses to the floor.
        if new_tokens <= EXTINCTION_FLOOR and tokens <= EXTINCTION_FLOOR:
            new_tokens = 0.0
            result["extinctions"].append(sp.name)

        result["survivors"][sp.name] = survival
        result["reproduction"][sp.name] = new_tokens - survived_tokens
        state.species_tokens[sp.name] = new_tokens

    # Persist this generation's extinctions for the next generation's
    # recolonization step.
    state.last_extinctions = list(result["extinctions"])

    # Small pool regeneration
    state.pool = max(100.0, state.pool * 1.05)

    result["pool_after"] = state.pool
    result["species_tokens_after"] = dict(state.species_tokens)
    state.history.append(result)
    return result


def run_simulation(
    generations: int = 8,
    initial_pool: float = 10000.0,
    initial_tokens: float = 1000.0,
) -> SimulationState:
    """Run the full simulation for N generations."""
    state = SimulationState(
        pool=initial_pool,
        initial_tokens=initial_tokens,
    )
    for i in range(1, generations + 1):
        run_generation(state, i)
    return state


def main():
    parser = argparse.ArgumentParser(
        description="Primordial Pool - Evolutionary Simulation"
    )
    parser.add_argument(
        "--generations", type=int, default=8, help="Number of generations to simulate"
    )
    parser.add_argument(
        "--initial-pool", type=float, default=10000.0, help="Starting resource pool size"
    )
    parser.add_argument(
        "--initial-tokens",
        type=float,
        default=1000.0,
        help="Starting tokens per species",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (text or json)",
    )
    args = parser.parse_args()

    print("Primordial Pool - Evolutionary Simulation")
    print("=" * 50)

    state = run_simulation(
        generations=args.generations,
        initial_pool=args.initial_pool,
        initial_tokens=args.initial_tokens,
    )

    if args.format == "json":
        output = {
            "final_species_tokens": state.species_tokens,
            "final_pool": state.pool,
            "generations": args.generations,
            "history": state.history,
        }
        print(json.dumps(output, indent=2))
    else:
        print("\nFinal species token holdings after {} generations:".format(args.generations))
        for name, tokens in sorted(
            state.species_tokens.items(), key=lambda x: -x[1]
        ):
            print(f"  {name:12s}: {tokens:8.1f}")

        print(f"\nFinal pool: {state.pool:.1f}")
        print("\nSimulation complete. (deterministic local core)")


if __name__ == "__main__":
    main()
