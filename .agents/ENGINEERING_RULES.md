# Engineering Rules for Code Agents

## General approach

- Read the relevant implementation and its callers before modifying a module.
- Make the smallest coherent change that satisfies the task; avoid unrelated rewrites and speculative abstractions.
- Preserve the existing Python package layout and import conventions unless a migration is intentional and documented.
- Use clear, descriptive names and type annotations for public functions and service boundaries.
- Keep business logic out of route handlers when it is reusable or substantial; place shared logic in `app/services/`.
- Do not duplicate model feature definitions across training and inference. If a feature contract changes, update training, persisted artifact metadata, inference, callers, and tests together.

## Layer responsibilities

- `app/models/`: SQLAlchemy persistence definitions and relationships only.
- `app/schemas/`: Pydantic input validation and response contracts. Add explicit bounds and allowed-value validation where appropriate.
- `app/routers/`: HTTP concerns, dependency injection, status codes, and authorization. Delegate reusable business logic to services.
- `app/services/`: business workflows, reporting, and orchestration between persistence and ML inference.
- `authorization/`: application settings, password hashing, token creation/validation, and role enforcement.
- `session/`: database engine/session lifecycle and shared declarative base.
- `ai_model/training/`: reproducible dataset generation, preprocessing, training, and evaluation.
- `ai_model/inference/`: loading version-compatible artifacts and prediction only; do not train models during a request.

## API and database changes

- Validate all client-controlled input with Pydantic schemas and enforce domain constraints server-side.
- Use SQLAlchemy sessions through `Depends(get_db)`; close sessions through the existing dependency lifecycle.
- Keep database changes consistent with ORM models and `database/INIT_POSTGRE.sql`. If schema evolution is introduced, document the migration path; do not assume `create_all()` alters existing tables.
- Preserve ownership checks: ordinary users may access only their own orders; administrators may access administrative data.
- Avoid leaking password hashes, tokens, secret values, or internal exception details in API responses.
- Keep transaction boundaries explicit and roll back on failure where multi-step database writes are introduced.

## Frontend changes

- Keep templates in `app/templates/` and browser assets in `app/static/`.
- Treat all API and user-generated text as untrusted. Render comments and product text as text, not executable HTML.
- Do not use inline event handlers or unsafe HTML insertion for untrusted values. Prefer `textContent` and DOM APIs that do not interpret markup.
- Keep frontend API paths, payload shapes, authentication handling, and response expectations synchronized with the FastAPI schemas and routers.

## Dependencies and compatibility

- Add a dependency only when it is needed and maintained; update `requirements.txt` and relevant setup documentation together.
- Avoid introducing paid services or external APIs without an explicit requirement and configuration strategy.
- Do not silently replace the current ML algorithms or data contract. Explain material trade-offs and update the relevant documentation and tests.
