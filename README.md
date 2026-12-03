# DocFlow AI

DocFlow AI is an AI-powered document automation API. It can:

- upload PDF, DOCX and image files;
- extract text, using OCR for scanned files;
- classify each document and extract structured JSON with an LLM;
- generate DOCX or PDF documents from templates;
- run AI agent workflows. Any action that produces a document waits for human approval first.

**Stack:** Python 3.12 · FastAPI · Pydantic · PostgreSQL · SQLAlchemy · Alembic · OpenAI · PyMuPDF · Tesseract · docxtpl · LibreOffice · Pytest · Docker · GitHub Actions

## Quick start (Docker)

```bash
cp .env.example .env          # set OPENAI_API_KEY and SECRET_KEY
docker compose up --build     # web app on http://localhost:8000, API docs at /docs
```

If port 5432 is already taken on your machine, run `DB_PORT=5433 docker compose up`.

Migrations run on startup. To create an admin user:

```bash
docker compose exec api python -m scripts.create_admin admin@example.com 'a-strong-password'
```

## Local development without Docker

You need Python 3.12, PostgreSQL, `tesseract-ocr` (with the `por` and `eng` language packs) and LibreOffice (`soffice` on the PATH).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

## Tests and lint

```bash
pytest -q          # SQLite + mocked OpenAI; OCR/PDF tests skip if binaries are missing
ruff check .
# or the full suite inside the image:
docker compose run --rm api pytest -q
```

## Web interface

The web app is available in Portuguese and English and is served by FastAPI at `/app/`; `/` redirects there. It is plain HTML, CSS and JavaScript modules in `app/static/`, with no build step. Screens:

- **Login / sign-up**
- **Documentos:** upload files by drag and drop, run extraction, then review and correct the extracted data. Search by file name and filter by status and type.
- **Gerar documento:** pick one of 7 templates, filtered by category or search. The form is split into sections. Items are edited as a table with line totals and subtotal. You can prefill the form from an extracted document, or fill it with sample data. Choose the document language (PT/EN), visual style (Clássico, Moderno, Minimalista) and format (PDF or DOCX). A generated PDF is previewed on the page.
- **Agentes:** create a task, follow its steps, and approve or reject the document the agent proposes
- **Histórico:** every generated document, with language, style, preview and download. Search and filter by template and source.

Switch the language with the PT/EN buttons on the login card or in the sidebar. The choice is saved; on the first visit it follows the browser language. All texts live in `app/static/js/i18n.js`.

Error responses include a stable `code` (for example `file_too_large` or `validation_error`) and, for invalid forms, a list of `errors` with the field and error type. The web app turns these into friendly messages in the chosen language and highlights the affected fields. Destructive actions ask for confirmation in a custom dialog.

The interface has light and dark themes. A switch on the login card and in the sidebar changes the theme; the choice is saved, and on the first visit it follows the system setting. The login card flips between "Sign in" and "Create account"; the flip switch is hidden when registration is off.

Several UI pieces are adapted from [Uiverse.io](https://uiverse.io) components (MIT License), credited in comments next to the code: buttons (ShrinilDhorda), inputs (anniekoop), cards (adamgiebl), the sun/moon theme switch (RiccardoRapelli), the PT/EN pixel radios (xbeat_5120), the login flip card (andrew-demchenk0), the typewriter loader (Nawsome), the login background (SelfMadeSystem) and the social links (wilsondesouza, PriyanshuGupta28).

The login token is stored in `localStorage`. User data is always inserted into the page as text, never as HTML. Colors are defined as CSS variables at the top of `app/static/css/styles.css`. Images live in `app/static/images/`. Monochrome icons are recolored with the accent color through a CSS mask.

## Configuration

All settings come from environment variables. See `.env.example` for the full list.

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL | `postgresql+psycopg://docflow:docflow@localhost:5432/docflow` |
| `SECRET_KEY` | JWT signing key (required in production) | `change-me` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime | `60` |
| `ALLOW_REGISTRATION` | Allow public sign-up | `true` |
| `DEMO_EMAIL` | Email of an existing non-admin account. When set, the login screen shows "Continue as guest", which signs visitors in to it without a password. Empty turns it off | — |
| `OPENAI_API_KEY` | OpenAI key | — |
| `OPENAI_MODEL` | Model for extraction and agents | `gpt-4o-mini` |
| `OPENAI_TIMEOUT_SECONDS` / `OPENAI_MAX_RETRIES` | Timeout and retry settings for LLM calls | `60` / `2` |
| `STORAGE_DIR` | Where uploaded and generated files are stored | `storage` |
| `MAX_UPLOAD_MB` | Maximum upload size | `10` |
| `AGENT_MAX_STEPS` | Maximum tool calls per agent run | `8` |
| `AI_CALLS_PER_HOUR` | Maximum LLM calls per user in the last hour; extraction and agent requests get `429 ai_rate_limited` beyond it. `0` disables the limit; admins are exempt | `60` |
| `CORS_ORIGINS` | JSON list of allowed origins | `[]` |

## API

Every endpoint except `/health`, `/auth/config`, `/auth/register`, `/auth/login` and `/auth/demo` needs `Authorization: Bearer <token>`. Users can only see their own documents and tasks; admins can see everything. Interactive docs are at `/docs`.

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Checks the API and the database |
| POST | `/auth/register` | Create a user `{email, password}` |
| POST | `/auth/login` | OAuth2 form (`username`, `password`) → JWT |
| GET | `/auth/me` | Current user |
| GET | `/auth/config` | Public login settings: `allow_registration` (hides the sign-up tab when `false`) and `demo_login` (shows the guest button) |
| POST | `/auth/demo` | JWT for the `DEMO_EMAIL` account; 404 `demo_disabled` when unset, missing or an admin |
| POST | `/documents/upload` | Upload a file (multipart field `file`) |
| GET | `/documents` | List documents (`limit`, `offset`) |
| GET | `/documents/{id}` | Document metadata |
| GET | `/documents/{id}/file` | Download the original file (`?inline=true` to preview) |
| DELETE | `/documents/{id}` | Delete a document and its file |
| POST | `/documents/{id}/extract` | Run OCR/text extraction, classification and structured extraction |
| GET | `/documents/{id}/extraction` | Get the extracted JSON |
| PUT | `/documents/{id}/extraction` | Save reviewed or corrected data (validated against the schema for the document type) |
| GET | `/templates` | List templates and the JSON schema of their fields |
| POST | `/documents/generate` | `{template_name, data, output_format: docx\|pdf, language: pt\|en, style: classic\|modern\|minimal}` |
| GET | `/documents/generated` | Generation history |
| GET | `/documents/generated/{id}` | Metadata for a generated document |
| GET | `/documents/generated/{id}/download` | Download a generated file (`?inline=true` to preview) |
| POST | `/agents/execute` | Start a workflow `{request, document_ids}` → 202 + task |
| GET | `/agents/tasks` | List tasks |
| GET | `/agents/tasks/{id}` | Task status, step history, pending action and result |
| POST | `/agents/tasks/{id}/approve` | `{approved: bool, comment?}`. Approving runs the pending action |

### Extraction

The extractor recognises these document types: `invoice`, `receipt`, `contract`, `id_document` and `other`. The output schema for each type is defined in `app/schemas/extraction.py`. Example output for an invoice:

```json
{"supplier": "Example Company", "tax_id": "12345678000199", "invoice_number": "1024",
 "issue_date": "2026-12-01", "total_amount": 1500.0, "currency": "BRL", "items": []}
```

### Templates

| Template | Category | Notes |
|---|---|---|
| `employment_declaration` | HR | contract type, hours, salary |
| `financial_report` | Finance | invoice summary with items and taxes |
| `payment_receipt` | Finance | amount, payment method and date |
| `service_contract` | Legal | scope, term, fees, termination, jurisdiction |
| `quotation` | Sales | items; subtotal, discount and total are calculated |
| `payment_reminder` | Finance | days overdue, late fee and total due are calculated |
| `meeting_minutes` | Admin | participants, agenda, decisions, action items |

Each template exists in Portuguese and English: `templates/pt/` and `templates/en/`. Both are built by `python scripts/create_templates.py`. Templates use docxtpl (Jinja) syntax with language-aware filters from `app/services/generation/formatting.py`:

- `money(currency)`: `R$ 1.234,56` in Portuguese, `R$ 1,234.56` in English;
- `date`: `2 de dezembro de 2026` or `December 2, 2026`;
- `number`;
- `label('field')`: human labels for option values.

Fonts, colors and table headers come from the chosen style, applied at render time in `renderer.py`, so templates only hold structure and wording. Only item lists should be tables (`Table Grid` style): their first row is styled as the header.

To add a template:

1. Add a builder in `scripts/create_templates.py`.
2. Register it in `app/services/generation/templates.py` with a Pydantic schema and sample data. Use `_field(group=...)` so the form groups its fields into sections.
3. Add its title, description and any new field labels to `app/static/js/i18n.js`.

### Agents

An agent can only call the tools in `app/services/agents/tools.py`:

- `get_document_info`
- `extract_document`
- `list_templates`
- `validate_template_data`
- `generate_document`

It can only reach the documents attached to its task. Agents have no tools for deleting files or sending anything outside the system.

`generate_document` requires approval. When the agent calls it, the data is validated, the task moves to `awaiting_approval`, and the document is only generated after `POST /agents/tasks/{id}/approve`. Each tool call is stored in the task's `steps`. If the AI service fails, the run is retried once; if it fails again, the task is marked `failed`.

Every LLM call is logged in the `ai_usage` table, which records:

- the operation and model;
- tokens used;
- latency;
- whether the call succeeded.

Use this table to track AI costs and failures.

## Production

```bash
cp .env.example .env    # ENVIRONMENT=production, strong SECRET_KEY and POSTGRES_PASSWORD, OPENAI_API_KEY
docker compose -f docker-compose.prod.yml up -d --build
```

- **Server:** the API image runs migrations on start, then uvicorn as a non-root user. Files are kept in the `storage` volume, which is not publicly served. The container starts as root only long enough for `scripts/docker-entrypoint.sh` to give `appuser` ownership of the storage directory, so disks mounted as root (for example on Render) stay writable.
- **Backups:** the `backup` service writes a daily `pg_dump` to `./backups` and keeps the last 7 days (`BACKUP_RETENTION_DAYS`).
- **Logs:** written to stdout as JSON, with a request id on each line (`X-Request-ID`).
- **HTTPS:** put a reverse proxy in front of the API to handle TLS (for example Caddy, Nginx or your platform's load balancer).
- **CI** (`.github/workflows/ci.yml`): every push and pull request runs lint and tests and builds the image. Pushes to `main` also publish the image to `ghcr.io/<owner>/<repo>`. On the server, set `API_IMAGE` to that image to deploy it.
