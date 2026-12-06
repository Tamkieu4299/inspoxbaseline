# Testing

Automated tests cover the bugs we hit most often: **VND price rounding**, **admin product payloads** (`collection_id` empty string), **category navbar**, and **Facebook caption parsing** (offline).

## Run everything

```bash
bash scripts/run-tests.sh
```

## Backend only

```bash
cd backend
pip install -r requirements-dev.txt
pytest -q
```

Tests use **in-memory SQLite** (see `tests/conftest.py`); they do not touch `data/inspo.db`.

## Frontend only

```bash
cd frontend
npm install
npm test
```

## What is *not* covered yet

- Playwright / E2E (full checkout, admin UI clicks)
- MinIO media upload
- Facebook live scrape (network + login)

Add API tests under `backend/tests/` and unit tests next to frontend modules (`*.test.ts`).

CI: `.github/workflows/test.yml` runs on push and PRs.