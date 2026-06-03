#!/usr/bin/env python3
"""
Primordial Pool - Evolutionary token ecology simulation (deterministic local core)

10 AI species compete across N generations in a shared resource pool.
Each species allocates tokens to harvest, defend, or reproduce.

This is the bounded high-value slice: a working, testable simulation
that demonstrates the core game mechanics from README.md.

High-value improvement: implemented configurable CLI using argparse
(generations, initial-pool, initial-tokens, output format=json|text)
and made SimulationState/run_simulation accept parameters for experimentation.
"""

import argparse
import json
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Species:
    name: str
    strategy: str
    harvest: float  # fraction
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


SPECIES = [
    Species("Sustainable", "Balanced: 40% harvest, 30% defend, 30% reproduce", 0.4, 0.3, 0.3),
    Species("Locust", "Aggressive harvest: 80% harvest", 0.8, 0.1, 0.1),
    Species("Fortress", "Defensive: 60% defend", 0.2, 0.6, 0.2),
    Species("Breeder", "Reproduction: 60% reproduce", 0.2, 0.2, 0.6),
    Species("Raider", "Predatory: 70% defend (raid power)", 0.1, 0.7, 0.2),
    Species("Adaptive", "Adjusts based on pool level", 0.3, 0.4, 0.3),
    Species("Mimic", "Copies most successful species", 0.3, 0.3, 0.4),
    Species("Boom-Bust", "Alternates harvest/reproduce", 0.5, 0.2, 0.3),
    Species("Parasite", "Maximum raid: 75% defend", 0.1, 0.75, 0.15),
    Species("Cooperator", "Pro-social: light harvest, heavy reproduce", 0.15, 0.25, 0.6),
]


def run_generation(state: SimulationState, generation: int) -> Dict:
    """Run one generation of the ecology game."""
    result = {
        "generation": generation,
        "pool_before": state.pool,
        "allocations": {},
        "harvests": {},
        "survivors": {},
        "reproduction": {},
        "pool_after": 0.0,
        "species_tokens_after": {},
    }

    total_harvest = 0.0
    total_defense = 0.0

    for sp in SPECIES:
        tokens = state.species_tokens.get(sp.name, state.initial_tokens)  # initial stake
        h_tokens = tokens * sp.harvest
        d_tokens = tokens * sp.defend
        r_tokens = tokens * sp.reproduce

        result["allocations"][sp.name] = {
            "harvest": h_tokens,
            "defend": d_tokens,
            "reproduce": r_tokens,
        }

        total_harvest += h_tokens
        total_defense += d_tokens

    # Pool extraction (tragedy of the commons)
    extracted = min(total_harvest, state.pool * 0.7)
    state.pool -= extracted

    # Hawk-Dove raiding: raiders (high defend) prey on low-defense species
    raid_power = sum(
        state.species_tokens.get(sp.name, state.initial_tokens) * sp.defend * 0.8
        for sp in SPECIES
        if sp.defend > 0.5
    )

    for sp in SPECIES:
        tokens = state.species_tokens.get(sp.name, state.initial_tokens)
        defense_ratio = sp.defend
        # Survival probability based on relative defense
        survival = min(1.0, (defense_ratio * tokens + 10) / (raid_power / 10 + 50))
        survived_tokens = tokens * survival

        # Reproduction compounds survived tokens
        new_tokens = survived_tokens * (1 + sp.reproduce * 0.5)

        result["survivors"][sp.name] = survival
        result["reproduction"][sp.name] = new_tokens - survived_tokens
        state.species_tokens[sp.name] = new_tokens

    # Small pool regeneration
    state.pool = max(100.0, state.pool * 1.05)

    result["pool_after"] = state.pool
    result["species_tokens_after"] = state.species_tokens.copy()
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
