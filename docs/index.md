# FPL.bot Documentation

Welcome! FPL.bot helps you build Fantasy Premier League squads with a mixed-integer linear programming (MILP) solver, plan transfers and chips across gameweeks, simulate draft leagues, and explore ML predictions.

## Start here

1. [Quickstart](quickstart.md) — install the project and run your first commands in a few minutes.
2. [CLI reference](cli-reference.md) — every command, option, and recipe.
3. [Testing locally](testing.md) — run the offline test suite, linters, and local web servers.

## Go deeper

- [Configuration](configuration.md) — environment variables, caching, optional Cloudflare Worker URL.
- [Architecture](architecture.md) — how the Python package, Worker, and dashboard fit together.
- [Deployment](deployment.md) — free-tier Cloudflare Worker and Pages deployment.
- [Contributing](../CONTRIBUTING.md) — how to set up a dev environment and submit changes.

## At a glance

```bash
pip install -e .
fplbot optimize --single --budget 100      # best XI + bench for the next gameweek
fplbot optimize --horizon 3                # multi-gameweek transfers & chips plan
fplbot players --position MID --limit 10   # filter players by price/xP/position
fplbot transfers                           # weekly transfer suggestions (demo squad)
fplbot draft --teams 10 --my-team 3        # snake-draft recommendations
fplbot ml-predict --limit 20               # ML expected-points table
```

## Need help?

- Check the [troubleshooting section](quickstart.md#troubleshooting) first.
- Search existing [GitHub issues](https://github.com/kish-00/FPL.bot/issues) or open a new one using the bug report template.
