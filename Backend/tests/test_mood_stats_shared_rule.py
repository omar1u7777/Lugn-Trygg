"""The backend's mood statistics follow the same rule as the frontend's.

The cases are shared with src/features/mood/__tests__/moodStats.test.ts, so a
change to the rule on one side fails the other side's tests.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.utils.mood_stats import mood_stats

CASES = json.loads((Path(__file__).resolve().parents[2] / 'shared' / 'mood_stats_cases.json').read_text())['cases']


@pytest.mark.parametrize('case', CASES, ids=[c['name'] for c in CASES])
def test_the_shared_cases(case):
    now = datetime.fromisoformat(f"{case['today']}T11:00:00").replace(tzinfo=UTC)

    assert mood_stats(case['logs'], now) == case['expected']
