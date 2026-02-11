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
