# Medaillon Cookie Cutter

A Cookiecutter template for a local medallion data platform (bronze -> silver -> gold) built with Polars, Delta Lake and RustFS.

## Prerequisites

- [Python](https://www.python.org/downloads/) 3.13+
- [Cookiecutter](https://cookiecutter.readthedocs.io/en/stable/installation.html) 2.x
- [Poetry](https://python-poetry.org/docs/#installation) 2.2+
- [Git](https://git-scm.com/downloads) 2.28+, with `user.name` and `user.email` configured
- [Docker](https://docs.docker.com/get-docker/) with the Compose plugin (`docker compose`), to run the storage
- Optional, for the AI agent team: [Claude Code](https://docs.claude.com/en/docs/claude-code/setup) and an [OpenProject](https://www.openproject.org) instance with its MCP server registered in Claude Code as `openproject` (when it is unavailable, the agents track the tickets in local files)

## Usage

```bash
cookiecutter https://github.com/ThomasMargnac/medaillon-cookie-cutter.git
```

This creates the project, installs its dependencies in `.venv/`, initializes a Git repository and installs the pre-commit hooks. Then follow the generated project's `README.md`.
