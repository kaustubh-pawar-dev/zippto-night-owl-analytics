"""Mark the slow tests so everyday runs can skip them.

A test is slow when it works on the real dataset (its name starts with
test_real_) or when it uses the shared `built` fixture, which rebuilds the data.
Run everything with `pytest`, or only the quick tests with `pytest -m "not slow"`.
"""
import pytest


def pytest_collection_modifyitems(items):
    for item in items:
        if item.name.startswith("test_real_") or "built" in item.fixturenames:
            item.add_marker(pytest.mark.slow)
