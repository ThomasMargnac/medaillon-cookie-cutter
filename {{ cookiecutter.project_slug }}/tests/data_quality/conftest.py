import urllib.error
import urllib.request

import pytest
from {{ cookiecutter.project_slug }}.utils.config import STORAGE_OPTIONS


"""
Shared fixtures for data quality tests.

Data quality tests read the real Delta tables produced by `python -m {{ cookiecutter.project_slug }}`.
They are read-only: never write to s3:// from a test.
"""


@pytest.fixture(scope="session")
def storage_options() -> dict[str, str]:
    """Return the S3 storage options, or skip when RustFS is unreachable."""
    try:
        urllib.request.urlopen(STORAGE_OPTIONS["AWS_ENDPOINT_URL"], timeout=2)
    except urllib.error.HTTPError:
        pass  # The server answered (e.g. 403): it is reachable.
    except (OSError, ValueError):
        pytest.skip("RustFS not reachable: run `docker compose up` and `python -m {{ cookiecutter.project_slug }}` first")
    return STORAGE_OPTIONS
