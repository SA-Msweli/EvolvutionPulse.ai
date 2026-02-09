"""Minimal test to check if pytest works"""

import pytest


def test_simple():
    """Simple test that doesn't require any fixtures"""
    assert 1 + 1 == 2


@pytest.mark.asyncio
async def test_async_simple():
    """Simple async test"""
    assert 1 + 1 == 2
