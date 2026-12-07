<a id="readme-top"></a>

<div align="center">

<br />

<a href="https://docflowai.duckdns.org/">
  <img src="app/static/images/logo-full.png" alt="DocFlow AI logo" width="96" height="96">
</a>

<h3>DocFlow AI</h3>

<p>
  AI-powered document automation: extract data, generate documents and run agents with human approval.
  <br />
  <br />
  <a href="https://docflowai.duckdns.org/"><strong>Live demo »</strong></a>
  &middot;
  <a href="https://github.com/viniciusmachak/docflow/issues/new?labels=bug">Report bug</a>
  &middot;
  <a href="https://github.com/viniciusmachak/docflow/issues/new?labels=enhancement">Request feature</a>
</p>

</div>

<details>
  <summary>Table of contents</summary>
  <ol>
    <li><a href="#about-the-project">About the project</a></li>
    <li><a href="#built-with">Built with</a></li>
    <li><a href="#getting-started">Getting started</a></li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#configuration">Configuration</a></li>
    <li><a href="#api">API</a></li>
    <li><a href="#production">Production</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

## About the project

![DocFlow AI screenshot][product-screenshot]

DocFlow AI turns paperwork into data and data back into documents.

- **Upload** PDF, DOCX and image files.
- **Extract** text, using OCR for scanned pages.
- **Classify** each document and pull structured JSON out of it with an LLM. You can review and correct the result.
- **Generate** DOCX or PDF files from 7 templates, in Portuguese or English, in 3 visual styles.
- **Automate** with AI agents. An agent never produces a document on its own: a person approves it first.

The web app comes in Portuguese and English, with light and dark themes.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Built with

[![Python][python-badge]][python-url]
[![FastAPI][fastapi-badge]][fastapi-url]
[![PostgreSQL][postgres-badge]][postgres-url]
[![SQLAlchemy][sqlalchemy-badge]][sqlalchemy-url]
[![OpenAI][openai-badge]][openai-url]
[![Docker][docker-badge]][docker-url]
[![GitHub Actions][actions-badge]][actions-url]

Also: Pydantic, Alembic, PyMuPDF, Tesseract, docxtpl, LibreOffice and Pytest. The frontend is plain HTML, CSS and JavaScript modules, with no build step.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Getting started

### Prerequisites

- Docker with Docker Compose
- An OpenAI API key

### Installation

1. Clone the repo
   ```sh
   git clone https://github.com/viniciusmachak/docflow.git
   cd docflow
   ```
2. Create your `.env` and set `OPENAI_API_KEY` and `SECRET_KEY`
   ```sh
   cp .env.example .env
   ```
3. Start the stack. Migrations run on startup.
   ```sh
   docker compose up --build
   ```
   The web app runs at http://localhost:8000 and the API docs at `/docs`. If port 5432 is already in use, run `DB_PORT=5433 docker compose up`.
4. Optional: create an admin user
   ```sh
   docker compose exec api python -m scripts.create_admin admin@example.com 'a-strong-password'
   ```

<details>
  <summary>Running without Docker</summary>

You need Python 3.12, PostgreSQL, `tesseract-ocr` (with the `por` and `eng` language packs) and LibreOffice (`soffice` on the PATH).

```sh
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

</details>

### Tests and lint

```sh
pytest -q        # SQLite + mocked OpenAI; OCR/PDF tests are skipped if the binaries are missing
ruff check .
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Usage

### Sign in

Create an account, sign in, or try it with **Continue as guest**, which opens a private temporary account. Switch between PT/EN and light/dark from the login card or the sidebar.

![Login][screenshot-login]

### Documents

Upload files by drag and drop and run extraction. Then review and correct the extracted data, which is checked against the schema for its type: `invoice`, `receipt`, `contract`, `id_document` or `other`.

### Generate

Pick a template and fill in the form, or prefill it from an extracted document. Then choose the language, style (Classic, Modern or Minimal) and format. PDFs are previewed on the page.

| Template | Category | Template | Category |
|---|---|---|---|
| `service_contract` | Legal | `quotation` | Sales |
| `payment_receipt` | Finance | `payment_reminder` | Finance |
| `financial_report` | Finance | `meeting_minutes` | Admin |
| `employment_declaration` | HR | | |

### Agents

Describe a task in plain language and attach documents. The agent extracts the data, picks a template and proposes a document, then waits for your approval.

Agents can only call the tools in `app/services/agents/tools.py`. They can only reach the documents attached to their task, and they cannot delete or send anything.

### History

Every generated document is listed with its language, style and source (you or an agent), ready to preview or download.

<details>
  <summary>Adding a template</summary>

1. Add a builder in `scripts/create_templates.py` and run it to build `templates/pt/` and `templates/en/`.
2. Register the template in `app/services/generation/templates.py` with a Pydantic schema and sample data.
3. Add its title, description and field labels to `app/static/js/i18n.js`.

Templates use docxtpl (Jinja) syntax with language-aware filters (`money`, `date`, `number`, `label`). Fonts and colors come from the chosen style when the document is rendered.

</details>

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Configuration

All settings come from environment variables. See [`.env.example`](.env.example) for the full list.

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | JWT signing key (required in production) | `change-me` |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | OpenAI credentials and model | — / `gpt-4o-mini` |
| `DATABASE_URL` | SQLAlchemy URL | local PostgreSQL |
| `ALLOW_REGISTRATION` | Allow public sign-up | `true` |
| `GUEST_LOGIN` | One-click guest login: each visitor gets a private temporary account | `false` |
| `GUEST_SESSION_HOURS` | Guest session length; the account and its files are deleted 1 h after it ends | `24` |
| `AI_CALLS_PER_HOUR` | LLM calls allowed per user per hour (`0` = no limit; admins are exempt) | `60` |
| `GUEST_AI_CALLS_PER_HOUR` | LLM calls per hour shared by all guests together (`0` = no limit) | `60` |
| `MAX_UPLOAD_MB` | Maximum upload size | `10` |
| `AGENT_MAX_STEPS` | Maximum tool calls per agent run | `8` |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## API

Interactive docs are at `/docs`. Every endpoint needs `Authorization: Bearer <token>`, except `/health` and the public `/auth` routes (`config`, `register`, `login`, `demo`). Users see only their own records; admins see everything.

<details>
  <summary>Endpoints</summary>

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` · `/auth/login` · `/auth/demo` | Sign up, sign in (OAuth2 form) or sign in as guest |
| GET | `/auth/me` · `/auth/config` | Current user · public login settings |
| POST | `/documents/upload` | Upload a file (multipart field `file`) |
| GET · DELETE | `/documents/{id}` | Get metadata · delete |
| GET | `/documents/{id}/file` | Download the original (`?inline=true` to preview) |
| POST | `/documents/{id}/extract` | Run OCR, classification and structured extraction |
| GET · PUT | `/documents/{id}/extraction` | Read · correct the extracted data |
| GET | `/templates` | Templates and the JSON schema of their fields |
| POST | `/documents/generate` | `{template_name, data, output_format, language, style}` |
| GET | `/documents/generated[/{id}[/download]]` | History, metadata and download |
| POST | `/agents/execute` | Start a workflow `{request, document_ids}`; returns 202 |
| GET | `/agents/tasks[/{id}]` | Tasks, steps and pending action |
| POST | `/agents/tasks/{id}/approve` | `{approved, comment?}`; approving runs the pending action |
| DELETE | `/agents/tasks/{id}` | Deletes the task and the documents it generated; 409 while it runs |

Errors return a stable `code` (for example `file_too_large`) and, for invalid data, a list of `errors` by field.

</details>

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Production

```sh
cp .env.example .env   # ENVIRONMENT=production, strong SECRET_KEY and POSTGRES_PASSWORD, OPENAI_API_KEY
docker compose -f docker-compose.prod.yml up -d --build
```

- The API runs migrations on start, then runs as a non-root user. Files are kept in a `storage` volume that is not publicly served.
- A `backup` service writes a daily `pg_dump` to `./backups` and keeps 7 days.
- Logs go to stdout as JSON, each line with a request id. Every LLM call is recorded in the `ai_usage` table, with tokens, latency and errors.
- Put a reverse proxy (Caddy, Nginx or your platform's load balancer) in front for HTTPS.
- CI runs lint and tests and builds the image on every push. Pushes to `main` publish the image to `ghcr.io/viniciusmachak/docflow`.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Acknowledgments

- UI components adapted from [Uiverse.io](https://uiverse.io) (MIT), credited in code comments: ShrinilDhorda, anniekoop, adamgiebl, RiccardoRapelli, xbeat_5120, andrew-demchenk0, Nawsome, SelfMadeSystem, wilsondesouza and PriyanshuGupta28

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[ci-shield]: https://img.shields.io/github/actions/workflow/status/viniciusmachak/docflow/ci.yml?branch=main&style=for-the-badge&label=CI
[ci-url]: https://github.com/viniciusmachak/docflow/actions/workflows/ci.yml
[python-shield]: https://img.shields.io/badge/python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white
[stars-shield]: https://img.shields.io/github/stars/viniciusmachak/docflow.svg?style=for-the-badge
[stars-url]: https://github.com/viniciusmachak/docflow/stargazers
[issues-shield]: https://img.shields.io/github/issues/viniciusmachak/docflow.svg?style=for-the-badge
[issues-url]: https://github.com/viniciusmachak/docflow/issues

[product-screenshot]: app/static/images/main.png
[screenshot-login]: app/static/images/login.png

[python-badge]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[fastapi-badge]: https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white
[fastapi-url]: https://fastapi.tiangolo.com/
[postgres-badge]: https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white
[postgres-url]: https://www.postgresql.org/
[sqlalchemy-badge]: https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white
[sqlalchemy-url]: https://www.sqlalchemy.org/
[openai-badge]: https://img.shields.io/badge/OpenAI-412991?style=for-the-badge&logo=openai&logoColor=white
[openai-url]: https://platform.openai.com/
[docker-badge]: https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white
[docker-url]: https://www.docker.com/
[actions-badge]: https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white
[actions-url]: https://github.com/features/actions
