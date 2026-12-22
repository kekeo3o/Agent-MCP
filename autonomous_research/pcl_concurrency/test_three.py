"""Offline only. Never call a model."""
from . import three
import asyncio
import pytest


def test_three():
    jobs=three.sample()
    assert sum(c['wire']==d['wire'] for c,d in zip(three.s.sample(),jobs))==18
    assert len({c['wire'] for c in jobs})==24
    assert set(t['model'] for t in jobs)==set(three.ACTIVE)
    assert sum(t['gold']['writes'] for t in jobs)==6
    assert sum(t['condition']=='ZR' for t in jobs)==3


def test_budget():
    assert three.already_sent()+three.BUDGET==160
    with pytest.raises(PermissionError):
        asyncio.run(three.run(False))
