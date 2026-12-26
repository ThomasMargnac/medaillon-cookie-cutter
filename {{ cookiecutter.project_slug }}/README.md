# {{ cookiecutter.project_slug }}
Author: {{ cookiecutter.author }}

## Table of contents

1. [📁 Project structure](#-project-structure)
2. [🚀 Usage](#-usage)
3. [🙏 Credits](#-credits)

## 📁 Project structure

```
├─ .claude/                  <- Claude Code team of agents for this project.
│   ├─ agents/                          <- project-manager (main agent), data-architect, data-engineer, qa-analyst.
│   ├─ settings.json                    <- Makes project-manager the default agent of Claude Code sessions.
│   └─ skills/                          <- Document templates, layer conventions, testing and review checklists.
├─ .env.example              <- Lists the environment variables the project expects, with defaults for non-secret ones. Copy it to `.env`.
├─ .gitignore                <- Specifies files and directories ignored by Git (including `.env`).
├─ .pre-commit-config.yaml   <- pre-commit hooks: ruff (lint + format), mypy (types), gitleaks (secrets), commitizen (commit messages).
├─ .venv/                    <- Local Python virtual environment (not versioned).
├─ CLAUDE.md                 <- Conventions, team protocol and stop cases shared by all agents.
├─ config/                   <- Contains configuration files used by the project.
│   └─ s3-init/                         <- Configuration directory for the AWS CLI container used to manage RustFS (S3) buckets.
│       └─ init.sh                                 <- Shell script executed to initialize RustFS buckets at container startup.
├─ data/                     <- Local landing zone for raw source files: data/landing/<source>/ (not versioned).
├─ docs/                     <- Team documents.
│   ├─ architecture/                    <- Designs, data contracts (contracts/) and ADRs (adr/).
│   └─ tickets/                         <- Ticket tracking when OpenProject is unavailable (only TEMPLATE.md is versioned).
├─ src/                      <- Main source code directory containing the data pipeline logic.
│   ├─ __main__.py                      <- Runs the whole pipeline: `python -m <package>` (bronze -> silver -> gold).
│   ├─ bronze/                          <- Bronze layer: raw data ingestion. `__main__.py` lists the tables to run.
│   ├─ silver/                          <- Silver layer: cleaned, typed, deduplicated data (+ rejected rows).
│   ├─ gold/                            <- Gold layer: business-ready, usage-oriented tables.
│   └─ utils/                           <- Utility modules and helper functions reused across layers.
├─ tests/                    <- All test suites for the project.
│   ├─ unit/                            <- Unit tests of transformations.
│   └─ integration/                     <- Pipeline chains on fixtures, Delta tables in a temporary directory.
├─ docker-compose.yaml       <- Docker Compose file for orchestrating local services.
├─ poetry.lock               <- Lock file ensuring dependency version consistency.
├─ pyproject.toml            <- Project metadata, dependencies, and ruff, mypy, pytest and coverage settings.
└─ README.md                 <- Main documentation file describing setup, usage, and project context.
```

## 🚀 Usage
### Virtual environment

Dependencies are installed in `.venv/` when the project is generated. To reinstall them:
```bash
POETRY_VIRTUALENVS_IN_PROJECT=true poetry install
```

Activate the environment to develop:
```bash
source .venv/bin/activate   # On Linux/Mac
# or
.venv\Scripts\activate      # On Windows
```

### Environment variables

Before running the project, configure your environment variables. `.env.example` lists them, with working defaults for the non-secret ones; the secrets are left empty.
1. Copy the example file:
```bash
cp .env.example .env
```
2. Edit `.env`: fill in `S3_ACCESS_KEY` and `S3_SECRET_KEY`, and change the other values if needed. `.env` is git-ignored: never commit it, and never put a secret in `.env.example` (gitleaks blocks commits that contain secrets).

The code loads `.env` when `ENV=dev` (the default), and Docker Compose reads it automatically. When you add a variable, add it to `.env.example` (with a default value if it isn't a secret, empty otherwise) and describe it below.

| Variable          | Description                                                                                                   | Example                |
|-------------------|---------------------------------------------------------------------------------------------------------------|------------------------|
| `S3_ACCESS_KEY`   | Access key (username) of the RustFS admin account, also used by the code to authenticate against S3           | `admin`                |
| `S3_SECRET_KEY`   | Secret key (password) of the RustFS admin account                                                             | *(strong password)*    |
| `S3_SERVER_NAME`  | Hostname of the RustFS server: used as its container name and to build the S3 endpoint `http://<name>:9000`. Hostname only, no protocol or port | `rustfs` |
| `BUCKETS`         | Space-separated list of buckets to create at startup. Names must be lowercase, 3–63 characters, letters, digits, `-` and `.` only | `"bronze silver gold"` |

> `S3_SECRET_KEY` should be a long random string. Use the following command to generate one:
>
> ```bash
> openssl rand -hex 32
> ```

> The Docker images ([`rustfs/rustfs`](https://hub.docker.com/r/rustfs/rustfs), [`amazon/aws-cli`](https://hub.docker.com/r/amazon/aws-cli)) are pinned to specific versions in `docker-compose.yaml` for reproducible environments: avoid `latest`, and upgrade them deliberately.

### Run the project

You can run the project with Docker Compose:
```bash
docker compose up   # reads .env; use --env-file <path> for another file
```

This starts [RustFS](https://github.com/rustfs/rustfs), an open-source S3-compatible object storage:
- S3 API: http://localhost:9000
- Web console: http://localhost:9001/rustfs/console/ (log in with `S3_ACCESS_KEY` / `S3_SECRET_KEY`)

The buckets listed in `BUCKETS` (space-separated) are created automatically at startup.

### Run the pipelines

```bash
.venv/bin/python -m {{ cookiecutter.project_slug }}          # bronze -> silver -> gold (RustFS must be running)
.venv/bin/python -m {{ cookiecutter.project_slug }}.silver   # a single layer
.venv/bin/pytest tests/unit tests/integration --cov   # unit + integration tests with coverage (no Docker needed)
.venv/bin/pre-commit run --all-files            # ruff lint + format, mypy, gitleaks
```

### Code quality

The rules followed by the code and by the agents (error handling, logging only, types, test-driven development, coverage, secrets) and the Definition of Done are in `CLAUDE.md` (sections 3 to 6). Tools enforce what they can:

| Check | Tool | When |
|---|---|---|
| Lint (no `print`, no silenced errors, docstrings...) and format | ruff | pre-commit |
| Types | mypy (`strict` on `src/`) | pre-commit |
| Secrets | gitleaks | pre-commit |
| Commit messages (Conventional Commits) | commitizen | commit-msg |
| Coverage of `src/` at or above 80 % | pytest-cov | `pytest --cov` |

> **macOS with the python.org installer**: the first pre-commit run downloads Go to build gitleaks, and can fail with `CERTIFICATE_VERIFY_FAILED`. That Python doesn't use the macOS certificates by default. Install them once, adjusting the version to yours, then run pre-commit again:
>
> ```bash
> "/Applications/Python 3.13/Install Certificates.command"
> ```

### Working with Claude Code

Running `claude` in the project starts the **project-manager** agent (set in `.claude/settings.json`), your only point of contact with a team of AI agents:

| Agent | Role |
|---|---|
| `project-manager` | Takes the ticket you name, checks it is ready, runs the team autonomously and checks every handoff before the next step, asks you only the questions the team can't settle (stop cases in `CLAUDE.md` 2.5), hands the work over for acceptance. |
| `data-architect` | Designs the model, writes the data contracts and ADRs, reviews code conformity. |
| `data-engineer` | Implements the pipelines from the design and the contracts. |
| `qa-analyst` | Writes the failing tests first, then tests code and data independently, against the ticket and the contracts. |

Workflow, one ticket at a time: design and contracts -> failing tests written first -> implementation until they pass -> conformity review -> independent verification -> **your acceptance**. The full status workflow is in `CLAUDE.md` (2.3).

Agents commit and push only to the ticket branch (`<type>/<id>-<short-slug>`). They never write to `main` and never merge: you merge during acceptance.

#### OpenProject

Work is tracked in OpenProject, project `{{ cookiecutter.openproject_project }}`. You create a ticket (work package) for each need, with numbered, testable acceptance criteria (`AC-1`, `AC-2`...), then ask the project-manager to take it (`take #123`). Tickets are yours: agents never create tickets or edit their description, they only comment and change statuses.

- Every exchange between agents is a comment on the ticket, in French, starting with `[<sender> → <recipient>] <TYPE>` (`PLAN`, `DESIGN`, `DELIVERY`, `REVIEW`, `TEST`, `QUESTION`). The format is in `CLAUDE.md` (2.4).
- The team stops and asks you only in the cases listed in `CLAUDE.md` (2.5).

Only the architecture (designs, data contracts, ADRs) is versioned in `docs/architecture/`.

The agents use the OpenProject MCP server, which must be registered in Claude Code under the name `openproject`, with its URL and API token passed through environment variables (never committed). The status workflow (OpenProject default statuses) is in `CLAUDE.md`: adjust it if your OpenProject workflow uses other statuses.

#### When OpenProject is unavailable

If the OpenProject MCP server isn't registered or doesn't respond, the team keeps working: the project-manager tells you, then tracks the ticket in `docs/tickets/<id>/` with the same comments, statuses and rules (`CLAUDE.md` 2.7).

- **To start a ticket**, write its description yourself, then ask the project-manager to take it (`take #123`, or `take #L1`):
  ```bash
  mkdir -p docs/tickets/123
  cp docs/tickets/TEMPLATE.md docs/tickets/123/ticket.md   # then fill it in
  ```
  Use the OpenProject number if the ticket exists there, otherwise a local ID: `L1`, `L2`...
- **To follow the work**, read `docs/tickets/<id>/comments.md`. After acceptance, set its `Statut` line to `Closed`.
- **When OpenProject is back**, the project-manager offers to copy the comments and the status there, and does it only if you agree. For a local ID, create the work package first and give its number.

> These files are git-ignored: they exist only on this machine. In a cloud session, they disappear with the container, so save `docs/tickets/` before it ends if the comments haven't been copied to OpenProject.

To start a session without the project-manager, use `claude --agent <other-agent>` or remove the `agent` key from `.claude/settings.json`.

## 🙏 Credits

This project was generated using the [Medaillon Cookie Cutter](https://github.com/ThomasMargnac/medaillon-cookie-cutter).