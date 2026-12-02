"""Run every gold table, in dependency order: `python -m {{ cookiecutter.project_slug }}.gold`."""

from {{ cookiecutter.project_slug }}.utils.runner import run_modules

MODULES: list[str] = [
    # "{{ cookiecutter.project_slug }}.gold.<domain>_<entity>",
]

if __name__ == "__main__":
    run_modules(MODULES)
