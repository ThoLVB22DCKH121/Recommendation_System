# Repository Guidelines

## Project Structure & Module Organization

- `backend/app/main.py` wires FastAPI, CORS, and shared error handling.
  `config.py` reads environment settings; `database.py` manages connections.
- `backend/app/products/` groups routes, response schemas, and SQL queries.
  Add `recommendations/` when implementing recommendation behavior.
- `frontend/src/products/` holds React catalog and detail views; `App.tsx` wires
  routing and the shell. Shared theme tokens live in `frontend/src/styles.css`.
- `backend/import_products.py` imports metadata into PostgreSQL using Psycopg;
  `backend/schema.sql` defines the catalog and `compose.yaml` runs PostgreSQL.
- `ml/artifacts/lightgcn/` contains saved user/item embeddings (`.npy`), mappings and train/validation/test interactions (`.parquet`), and model configuration and recorded metrics (`config.json`).
- `ml/metadata/meta_Video_Games.jsonl` contains item metadata. `ml/notebook/` is reserved for notebooks and is currently empty.
- `tests/products/test_api.py` covers product behavior, including database queries;
  `tests/test_import_products.py` covers imports.
  Keep backend logic separate from model preparation and evaluation work.

## Build, Test, and Development Commands

Run these commands from the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

These create an isolated environment and install backend dependencies. Follow
`README.md` for database setup and credentials. Run `docker compose up -d --wait db`
to start PostgreSQL and `python -m backend.import_products` to import the catalog.
Use `--dry-run` to validate without database writes. Start the API with
`python -m uvicorn backend.app.main:app --env-file .env`; inspect `/docs`.
In `frontend/`, run `npm.cmd ci` and `npm.cmd run dev` for the Vite UI on port
5173. Its `/api` proxy expects FastAPI on port 8000. No training entry point exists.

## Coding Style & Naming Conventions

For new Python code, use four-space indentation, `snake_case` for modules and functions, `PascalCase` for classes, and `UPPER_SNAKE_CASE` for constants. Keep functions focused and document input/output shapes for embedding and interaction processing. Use descriptive notebook names that indicate their pipeline stage. No formatter or linter is configured yet.

## Testing Guidelines

Install `backend/requirements-dev.txt`, then run
`python -m unittest discover -s tests -v`. Set `TEST_DATABASE_URL` to include
the PostgreSQL integration test; otherwise it skips. No coverage threshold is set.
Add focused `test_*.py` tests for executable behavior. For recommendation changes,
verify mapping-to-embedding alignment, vector dimensions, and split separation
with small fixtures. Keep test interactions reserved for final evaluation.
For frontend changes, run `npm.cmd run build` and `npm.cmd test` in `frontend/`;
Playwright tests use installed Chrome and API fixtures. Check live integration
separately when API contracts change.

## Commit & Pull Request Guidelines

Git history contains only `Initial commit`, so no established commit convention exists. Use short, imperative subjects describing one coherent change. Pull requests should explain purpose, affected components, validation performed, and any artifact or dependency changes. Link relevant issues and explicitly identify checks that could not run.

## Data & Artifact Handling

Treat embeddings, mappings, and model configuration as a matched set. Document provenance and regeneration steps when replacing them. Keep credentials, local environments, and temporary outputs out of commits; review large dataset and binary additions explicitly before staging.
