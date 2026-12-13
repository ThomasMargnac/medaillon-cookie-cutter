"""Run every silver table, in dependency order: `python -m {{ cookiecutter.project_slug }}.silver`."""

from {{ cookiecutter.project_slug }}.utils.runner import run_modules

MODULES: list[str] = [
    # "{{ cookiecutter.project_slug }}.silver.<domain>_<entity>",
]

if __name__ == "__main__":
    run_modules(MODULES)
