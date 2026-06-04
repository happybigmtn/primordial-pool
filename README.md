# Primordial Pool

Evolutionary token ecology game on Solana devnet.

10 AI species compete across 8 generations in a shared resource pool. Species allocate tokens to harvest (extract), defend (protect against raiders), or reproduce (compound growth).

## Game Theory Properties

- **Tragedy of the Commons**: overharvesting crashes the pool for everyone
- **Hawk-Dove**: raiders prey on undefended species
- **Evolutionary Stable Strategies**: reproduction compounds, but only if you survive
- **Common Pool Resource game**: endogenous enforcement via defense allocation

## Species

| # | Name | Strategy |
|---|------|----------|
| 1 | Sustainable | Balanced: 40% harvest, 30% defend, 30% reproduce |
| 2 | Locust | Aggressive harvest: 80% harvest |
| 3 | Fortress | Defensive: 60% defend |
| 4 | Breeder | Reproduction: 60% reproduce |
| 5 | Raider | Predatory: 70% defend (raid power) |
| 6 | Adaptive | Adjusts based on pool level |
| 7 | Mimic | Copies most successful species |
| 8 | Boom-Bust | Alternates harvest/reproduce |
| 9 | Parasite | Maximum raid: 75% defend |
| 10 | Cooperator | Pro-social: light harvest, heavy reproduce |

## Architecture

Built and deployed by autonomous AI agents via the Loom workflow orchestrator.

## Species Strategies

Static species keep the same allocation every generation:

| # | Name | Strategy |
|---|------|----------|
| 1 | Sustainable | Balanced: 40% harvest, 30% defend, 30% reproduce |
| 2 | Locust | Aggressive harvest: 80% harvest |
| 3 | Fortress | Defensive: 60% defend |
| 4 | Breeder | Reproduction: 60% reproduce |
| 5 | Raider | Predatory: 70% defend (raid power) |
| 9 | Parasite | Maximum raid: 75% defend |
| 10 | Cooperator | Pro-social: light harvest, heavy reproduce |

Dynamic species recompute their allocation each generation from the current
`SimulationState` (so they actually demonstrate the README's stated behavior):

- **Adaptive (#6)** — interpolates between a harvest-heavy regime (when the
  pool is rich) and a defend/reproduce-heavy regime (when the pool is
  depleted), with the pool relative to its starting size as the dial.
- **Mimic (#7)** — copies the allocation of the currently most successful
  (highest token count, non-extinct) species. Falls back to its baseline
  `(0.3, 0.3, 0.4)` if no leader exists.
- **Boom-Bust (#8)** — alternates between a 2-generation harvest-heavy
  "boom" phase and a 2-generation reproduce-heavy "bust" phase on a
  fixed 4-generation cycle.

## Extinction and Recolonization

Species whose token count collapses to the `EXTINCTION_FLOOR` are recorded
in the generation's `extinctions` list and stop competing. At the start of
the next generation, extinct species receive a `RECOLONIZATION_GRANT` so
they can re-enter the economy. This keeps a single dominant species from
monopolizing the simulation forever and surfaces the extinction → recovery
dynamic as a first-class game outcome.

## CLI

```
python3 simulate.py --generations 8 --format text
python3 simulate.py --generations 20 --initial-pool 50000 --format json
```

Flags:

- `--generations` (int, default 8) — number of generations to simulate.
- `--initial-pool` (float, default 10000.0) — starting resource pool size.
- `--initial-tokens` (float, default 1000.0) — starting tokens per species.
- `--format` (text|json, default text) — output format.

## Tests

```
python3 -m pytest tests/ -v
```
