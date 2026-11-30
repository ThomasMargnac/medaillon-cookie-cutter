# {{ cookiecutter.project_slug }}
Author: {{ cookiecutter.author }}

## Table of contents

1. [📁 Project structure](#-project-structure)
2. [🚀 Usage](#-usage)
3. [🙏 Credits](#-credits)

## 📁 Project structure

```
├─ .gitignore                <- Specifies files and directories ignored by Git.
├─ .pre-commit-config.yaml   <- Configuration for pre-commit hooks to enforce code style.
├─ .venv/                    <- Local Python virtual environment (not versioned).
├─ config/                   <- Contains configuration files used by the project.
│   └─ s3-init/                         <- Configuration directory for the AWS CLI container used to manage RustFS (S3) buckets.
│       └─ init.sh                                 <- Shell script executed to initialize RustFS buckets at container startup.
├─ docs/                     <- Documentation related to the project.
├─ src/                      <- Main source code directory containing the data pipeline logic.
│   ├─ bronze/                          <- Bronze layer: raw data ingestion.
│   ├─ silver/                          <- Silver layer: standardized and cleaned data transformations.
│   ├─ gold/                            <- Gold layer: curated and enriched data ready for analytics or exposure.
│   └─ utils/                           <- Utility modules and helper functions reused across layers.
├─ tests/                    <- All test suites for the project.
│   ├─ integration/                     <- Integration tests verifying that components work together.
│   └─ unit/                            <- Unit tests for individual functions or classes.
├─ docker-compose.yaml       <- Docker Compose file for orchestrating local services.
├─ poetry.lock               <- Lock file ensuring dependency version consistency.
├─ pyproject.toml            <- Project metadata and dependencies configuration.
├─ README.md                 <- Main documentation file describing setup, usage, and project context.
└─ template.env              <- Example environment file (.env) to define environment variables and secrets.
```

## 🚀 Usage
### Virtual environment

Activate the environment to develop:
```bash
source .venv/bin/activate   # On Linux/Mac
# or
.venv\Scripts\activate      # On Windows
```

### Environment variables

Before running the project, configure your environment variables. An example file is provided as `template.env`.
1. Copy the template file:
```bash
cp template.env .env
```
2. Edit `.env` with your own configuration values.

| Variable          | Description                                                                                                   | Example                |
|-------------------|---------------------------------------------------------------------------------------------------------------|------------------------|
| `RUSTFS_VERSION`  | Tag of the [`rustfs/rustfs`](https://hub.docker.com/r/rustfs/rustfs) Docker image                             | `latest`               |
| `S3_ACCESS_KEY`   | Access key (username) of the RustFS admin account, also used by the code to authenticate against S3           | `admin`                |
| `S3_SECRET_KEY`   | Secret key (password) of the RustFS admin account                                                             | *(strong password)*    |
| `S3_SERVER_NAME`  | Hostname of the RustFS server: used as its container name and to build the S3 endpoint `http://<name>:9000`. Hostname only, no protocol or port | `rustfs` |
| `AWS_CLI_VERSION` | Tag of the [`amazon/aws-cli`](https://hub.docker.com/r/amazon/aws-cli) Docker image used to create the buckets | `latest`               |
| `BUCKETS`         | Space-separated list of buckets to create at startup. Names must be lowercase, 3–63 characters, letters, digits, `-` and `.` only | `"bronze silver gold"` |

> `S3_SECRET_KEY` should be a long random string. Use the following command to generate one:
>
> ```bash
> openssl rand -hex 32
> ```

> Pin `RUSTFS_VERSION` and `AWS_CLI_VERSION` to specific versions for reproducible environments.

### Run the project

You can run the project with Docker Compose:
```bash
docker compose --env-file <path_to_env_file> up
```

This starts [RustFS](https://github.com/rustfs/rustfs), an open-source S3-compatible object storage:
- S3 API: http://localhost:9000
- Web console: http://localhost:9001/rustfs/console/ (log in with `S3_ACCESS_KEY` / `S3_SECRET_KEY`)

The buckets listed in `BUCKETS` (space-separated) are created automatically at startup.

## 🙏 Credits

This project was generated using the [Medaillon Cookie Cutter](https://github.com/ThomasMargnac/medaillon-cookie-cutter).