"""
Pytest configuration for unit tests.

Unit tests don't require database initialization, so this conftest.py
overrides the session-scoped fixtures from the parent conftest.py.

This prevents the db_manager_initialized fixture from running for unit tests,
which was causing pytest to hang during test collection.
"""

import pytest


# Override the autouse fixtures from parent conftest.py
# by providing empty implementations for unit tests

@pytest.fixture(scope="session", autouse=True)
def db_manager_initialized():
    """
    Override parent fixture - unit tests don't need db_manager initialization.
    
    This fixture is intentionally empty to prevent the parent conftest.py's
    db_manager_initialized fixture from running for unit tests.
    """
    print("[OK] Unit tests - db_manager initialization skipped")
    yield
    print("[OK] Unit tests - cleanup complete")
