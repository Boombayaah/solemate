# SoleMate — Code Agent Project Map

This file is the entry point for AI coding agents working in this repository. Read it first, then consult the relevant guidance in `.agents/` before changing code.

## Project purpose

SoleMate is a FastAPI application for selling sporty and casual shoes. It combines a web storefront, role-based administration, PostgreSQL persistence, and three machine-learning workflows: customer clustering, shoe-category recommendation, and Indonesian review sentiment classification.

## Directory map

```text
.
├── .agents/                  # Agent-specific project context and engineering rules
├── .secrets/                 # Local environment configuration; never commit real secrets
│   ├── .env                  # Local environment values (sensitive)
│   └── .env.example          # Safe configuration template
├── ai_model/
│   ├── artifacts/            # Serialized trained models/scalers (*.joblib)
│   ├── inference/            # Production-time model loading and prediction
│   ├── training/             # Synthetic data generation, notebooks, and training pipeline
│   └── text_processing.py    # Indonesian text normalization used by sentiment training
├── app/
│   ├── main.py               # FastAPI application, startup initialization, route registration
│   ├── models/               # SQLAlchemy ORM entities
│   ├── schemas/              # Pydantic request/response validation
│   ├── routers/              # HTTP endpoints and access-control dependencies
│   ├── services/              # Shared application and reporting services
│   ├── templates/            # Jinja2 HTML templates
│   └── static/               # Browser-side JavaScript and CSS
├── authorization/            # Settings, password hashing, JWT authentication, role checks
├── database/                 # PostgreSQL initialization SQL
├── scripts/                  # Operational scripts, including explicit admin creation
├── session/                  # SQLAlchemy engine/session and user dependency helper
├── tests/                    # Automated smoke tests
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md                  # Setup, training, and deployment notes
```

## Main application flow

- `app/main.py` creates the FastAPI app, mounts static assets, configures Jinja2 templates, initializes ORM tables, seeds a small catalogue only when the product table is empty, and registers routers.
- `authorization/auth.py` provides bcrypt password hashing, JWT issuance/validation, `get_current_user`, and `require_admin`.
- `session/database_session.py` owns the SQLAlchemy engine, session factory, declarative base, and request-scoped database dependency.
- `app/models/` defines `User`, `Product`, `Order`, `OrderItem`, and `Review`.
- `app/schemas/` validates API payloads and serializes selected ORM objects.
- `app/routers/` exposes authentication, product, order, review, admin, and recommendation endpoints.
- `app/services/` contains shared ML imports and PDF/reporting and sentiment-summary functions.
- `ai_model/training/` generates synthetic datasets and trains all three models. Model artifacts are written to `ai_model/artifacts/`.
- `ai_model/inference/` loads those artifacts and serves prediction functions called by the API layer.

## Important domain rules

- The catalogue supports only `sport` and `casual` categories.
- All storefront API routes that expose customer-facing data require an authenticated user unless the route explicitly documents otherwise. Administrator operations use `require_admin`.
- New registrations are assigned the `user` role. Create the first administrator through `scripts/create_admin.py`; never add a public admin-registration path or hard-coded default admin credentials.
- Checkout uses bank transfer instructions from settings. Payment is not automatically confirmed: an administrator must verify it.
- After verification, order statuses progress automatically every 15 seconds from verified payment through processing, shipping, and completion. Customers and administrators may cancel only before payment verification; cancellation restores reserved product stock.
- There is no carrier API integration or manual shipping/tracking update in the current implementation.
- Reviews are text and a 1–5 star rating. Do not add file-upload handling for reviews. Treat review content as untrusted plain text and escape it in the browser.
- Customer clustering is calculated from purchasing customers and transaction-derived values; it is not a segmentation of every registered user.
- Recommendation output orders products in the predicted category first, while retaining other active products below them.

## Agent reading order

1. `.agents/PROJECT_CONTEXT.md` for business requirements and current behavior.
2. `.agents/ENGINEERING_RULES.md` for code organization and implementation conventions.
3. `.agents/SECURITY_RULES.md` before touching authentication, user input, or deployment configuration.
4. `.agents/ML_WORKFLOW.md` before changing datasets, training, artifacts, or inference.
5. `.agents/TESTING_AND_OPERATIONS.md` before testing, packaging, or deployment work.

## Change discipline

Inspect the existing implementation before editing. Prefer focused, backward-compatible changes. Keep ORM models, Pydantic schemas, routers, services, training, and inference responsibilities separate. Update tests and documentation when behavior or setup changes. Do not claim a feature is production-ready merely because the application starts; state what was actually tested and identify remaining operational requirements.
