"""Configuration read from environment variables.

Locally, `.env` (git-ignored) is loaded when `ENV=dev` (the default). The
variables expected are listed, without values, in `.env.example`.
"""

import os

from dotenv import load_dotenv

if os.getenv("ENV", "dev") == "dev":
    load_dotenv(dotenv_path=".env")

STORAGE_OPTIONS: dict[str, str] = {
    "AWS_ACCESS_KEY_ID": os.getenv("S3_ACCESS_KEY", ""),
    "AWS_SECRET_ACCESS_KEY": os.getenv("S3_SECRET_KEY", ""),
    "AWS_REGION": "us-east-1",
    "AWS_ENDPOINT_URL": f"http://{os.getenv('S3_SERVER_NAME', 'localhost')}:9000",
    "AWS_ALLOW_HTTP": "true",
    "aws_conditional_put": "etag",
}
