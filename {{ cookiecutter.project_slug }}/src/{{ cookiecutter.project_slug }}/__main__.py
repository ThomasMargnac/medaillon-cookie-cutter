"""Run the whole pipeline, bronze -> silver -> gold: `python -m {{ cookiecutter.project_slug }}`.

Run a single layer with `python -m {{ cookiecutter.project_slug }}.<layer>`.
"""

from {{ cookiecutter.project_slug }}.bronze.__main__ import MODULES as BRONZE
from {{ cookiecutter.project_slug }}.gold.__main__ import MODULES as GOLD
from {{ cookiecutter.project_slug }}.silver.__main__ import MODULES as SILVER
from {{ cookiecutter.project_slug }}.utils.runner import run_modules

if __name__ == "__main__":
    run_modules(BRONZE + SILVER + GOLD)
