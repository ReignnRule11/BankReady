# BankReady API

## Requirements

- Python 3.12
- pip

## Local development

From the repository root:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`.

- Health: `GET /healthz`
- OpenAPI: `/docs`

The health endpoint confirms that the API process responds. It does not claim that a database or external dependency is ready; those checks will be added when dependencies are provisioned.

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```

This is an initial service skeleton. Authentication, persistence, ledger operations, and document handling are not implemented yet.
