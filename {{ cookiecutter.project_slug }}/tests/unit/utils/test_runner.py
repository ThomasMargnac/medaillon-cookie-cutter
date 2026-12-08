import sys
import types

import pytest
from {{ cookiecutter.project_slug }}.utils.runner import run_modules


"""
Tests for the `run_modules` function.

These tests ensure that:
- modules run in the given order
- an empty list does nothing
- execution stops at the first failing module
- a module without run() raises an error
"""


@pytest.fixture
def fake_modules(monkeypatch):
    calls = []

    def make(name, fail=False, with_run=True):
        module = types.ModuleType(name)
        if with_run:

            def run():
                calls.append(name)
                if fail:
                    raise RuntimeError(f"{name} failed")

            setattr(module, "run", run)  # ModuleType has no declared attributes
        monkeypatch.setitem(sys.modules, name, module)
        return name

    return make, calls


def test_run_modules_runs_in_order(fake_modules):
    make, calls = fake_modules
    names = [make("fake_a"), make("fake_b"), make("fake_c")]
    run_modules(names)
    assert calls == names


def test_run_modules_empty_list_does_nothing():
    run_modules([])


def test_run_modules_stops_at_first_failure(fake_modules):
    make, calls = fake_modules
    names = [make("fake_ok"), make("fake_ko", fail=True), make("fake_never")]
    with pytest.raises(RuntimeError, match="fake_ko failed"):
        run_modules(names)
    assert calls == ["fake_ok", "fake_ko"]


def test_run_modules_without_run_raises(fake_modules):
    make, _ = fake_modules
    with pytest.raises(AttributeError, match="has no run"):
        run_modules([make("fake_no_run", with_run=False)])
