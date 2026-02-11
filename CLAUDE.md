# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

Tool for extracting insights from Discord data export zip files. Reads zip contents in-memory (no extraction to disk). Discord exports are requested via Settings > Privacy & Safety > Request All of My Data.

## Commands

```sh
nix develop                                          # enter dev shell
nix run .# -- data/20260211.zip --list               # list available insights
nix run .# -- data/20260211.zip --insight <name>     # run specific insight
nix run .# -- data/20260211.zip                      # run all insights
python main.py data/20260211.zip --insight <name>    # same, from within nix develop
```

When adding Python dependencies, add them to the `pythonEnv` definition in `flake.nix`. The `sourceByRegex` filter in `flake.nix` must be updated if new top-level source directories are added.

## Architecture

**Plugin-based insight system.** New insights are auto-discovered: drop a Python file in `insights/` that subclasses `Insight` from `insights/base.py`, and it's picked up automatically via `pkgutil` + `__subclasses__()` in `insights/__init__.py`.

**`insights/base.py`** — `Insight` ABC with three required members (`name`, `description`, `run(zip_file)`) and shared helpers:
- `read_json(zip_file, path)` — parse a JSON file from the zip
- `iter_ndjson(zip_file, path)` — stream newline-delimited JSON (critical for the multi-GB event files)
- `find_files(zip_file, pattern)` — glob-match paths inside the zip

**Discord export structure (inside zip):**
- `Activity/reporting/events-*.json` — NDJSON, ~2M events, ~4GB uncompressed. Main telemetry: `send_message`, `session_start`, `session_end`, `channel_opened`, etc. Each event has `timestamp` (quoted ISO string — strip quotes before parsing), `_hour_utc`, `_day_utc`, `city`, `country_code`, `os`, `browser`.
- `Activity/tns/events-*.json` — similar but smaller (~728K events), trust & safety telemetry
- `Activity/analytics/events-*.json` — ML predictions (age/gender). Only present if "Use data to improve Discord" is enabled.
- `Messages/c{id}/` — `channel.json` (metadata) + `messages.json` (array of sent messages)
- `Ads/traits.json` — ad targeting profile
- `Account/user.json` — profile, relationships, settings

**Matplotlib imports are deferred** (imported inside methods, not at module top) so the insight modules can be discovered and listed without matplotlib installed.
