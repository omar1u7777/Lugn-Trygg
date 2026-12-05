"""Every `ai_services.<method>` a route calls exists on AIServices.

Was: three forecast routes (/mood/predictive-forecast, /ai/forecast,
/predictive/mood-forecast) first called
ai_services.predictive_mood_forecasting_sklearn, which AIServices never had.
Each call raised AttributeError, was caught, logged a warning in production
("Sklearn forecast failed ... has no attribute") and fell back to
predictive_mood_analytics. The tests mocked AIServices without a spec, so
the missing method looked present.
Now: the routes call predictive_mood_analytics, and this test reads every
route module and fails on any ai_services call AIServices does not have.
"""
import ast
from pathlib import Path

import pytest

from src.services.ai_service import AIServices

ROUTES = sorted((Path(__file__).resolve().parents[1] / 'src' / 'routes').glob('*.py'))


def _ai_service_calls(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id == 'ai_services'):
            yield node.attr, node.lineno


@pytest.mark.parametrize('path', ROUTES, ids=lambda p: p.name)
def test_route_calls_only_methods_ai_services_has(path):
    missing = [f'{name} (line {line})' for name, line in _ai_service_calls(path) if not hasattr(AIServices, name)]
    assert missing == []
