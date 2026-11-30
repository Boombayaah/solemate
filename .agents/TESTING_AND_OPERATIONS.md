# Testing, Packaging, and Operations

## Before changing code

- Identify the affected API route, schema, ORM model, service, frontend caller, and ML artifact dependency.
- Check whether the change affects persisted database structure or existing joblib artifact compatibility.

## Validation expectations

- Run the automated tests with `pytest` when the test environment is available.
- Run Python syntax/compile checks for changed Python modules.
- For API changes, test authentication, role boundaries, validation failures, success responses, and ownership restrictions.
- For commerce changes, test stock checks, order totals derived from database prices, and order status handling.
- For ML changes, test both training artifact creation and inference using representative inputs, including unknown categories and missing-artifact behavior where applicable.
- For frontend changes, inspect the rendered page and verify that untrusted product/review text is displayed safely.
- Report commands actually executed and distinguish passed tests from checks that could not be run.

## Local setup

The repository README is the canonical quick-start reference. The intended baseline is Python 3.10+ and PostgreSQL 14+, with dependencies installed from `requirements.txt`. The settings module currently has a SQLite development fallback, while `.secrets/.env` can provide deployment-specific configuration.

Typical commands:

```bash
pip install -r requirements.txt
python -m ai_model.training.generate_datasets --customers 1000000 --reviews 12000
python -m ai_model.training.train_all
uvicorn app.main:app --reload
pytest
```

Create the initial administrator explicitly:

```bash
python scripts/create_admin.py --email admin@example.com --password 'Use-A-Strong-Password'
```

## Production notes

- Configure secrets and database connectivity outside source control.
- Set `DEBUG=false`, use HTTPS, and deploy behind a correctly configured reverse proxy.
- Configure database backups, monitoring, rate limiting, and secret management.
- Bank-transfer verification remains a manual administrator action; fulfillment statuses then advance automatically every 15 seconds. Cancellation is limited to unverified payments and restores reserved stock. Do not imply that a payment gateway or courier API is connected.
- The application currently creates ORM tables at startup. `create_all()` is not a schema migration system; use a controlled migration process for existing production databases.
- Run production smoke tests against the actual deployment configuration before declaring a release ready.

## Packaging rules

- Exclude virtual environments, caches, local databases, logs, generated temporary files, and real secrets from release archives.
- Include `.secrets/.env.example`, not a developer's real `.secrets/.env` values.
- Include model artifacts only when they are intentionally part of the release and their provenance is known.
- Verify the archive contents and extractability before sharing it.
