"""Tests for the optimization modules."""

import pandas as pd

from fpl_bot.optimization.single_period import solve_single_period_fpl
from fpl_bot.optimization.goalkeeper import solve_goalkeeper_selection


def test_single_period_returns_error_without_sasoptpy(monkeypatch):
    """If sasoptpy is not importable, solve returns an error dict."""
    import fpl_bot.optimization.single_period as sp

    monkeypatch.setattr(sp, "_HAS_SASOPT", False)

    merged = pd.DataFrame(index=[1, 2])
    result = solve_single_period_fpl(merged, pd.DataFrame(), pd.DataFrame(), budget=100.0)
    assert "error" in result


def test_goalkeeper_returns_error_without_sasoptpy(monkeypatch):
    import fpl_bot.optimization.goalkeeper as gk

    monkeypatch.setattr(gk, "_HAS_SASOPT", False)

    gks = pd.DataFrame(index=[1, 2])
    result = solve_goalkeeper_selection(gks, budget_for_gk=10.0)
    assert "error" in result


def test_single_period_with_sasoptpy_mock(monkeypatch):
    """When sasoptpy is available, the model builds and returns expected keys."""
    import fpl_bot.optimization.single_period as sp
    import types

    monkeypatch.setattr(sp, "_HAS_SASOPT", True)

    # Minimal fake sasoptpy module
    class FakeVar:
        def __init__(self, name):
            self.name = name
            self._val = 0
        def get_value(self):
            return self._val
        def __le__(self, other):
            return self
        def __ge__(self, other):
            return self
        def __add__(self, other):
            return self
        def __radd__(self, other):
            return self
        def __mul__(self, other):
            return self
        def __rmul__(self, other):
            return self

    class FakeModel:
        def __init__(self, name):
            self.name = name
            self._obj = None
        def add_variables(self, idx, name, vartype):
            return {i: FakeVar(f"{name}[{i}]") for i in idx}
        def add_constraint(self, expr, name):
            return None
        def set_objective(self, expr, sense, name):
            self._obj = (expr, sense, name)
        def solve(self, solver):
            return "optimal"
        def get_objective_value(self):
            return 42.0

    fake_so = types.SimpleNamespace(
        Model=FakeModel,
        binary="binary",
        expr_sum=lambda terms: 0,
        MAX="max",
    )
    monkeypatch.setattr(sp, "so", fake_so)

    merged = pd.DataFrame(
        index=[1, 2],
        data={
            "now_cost": [45, 50],
            "element_type": [1, 2],
            "team": [1, 1],
            "total_points": [10, 20],
        },
    )
    teams = pd.DataFrame([{"id": 1, "name": "Arsenal"}])
    types = pd.DataFrame([{"id": 1, "singular_name": "GKP"}, {"id": 2, "singular_name": "DEF"}])

    result = solve_single_period_fpl(merged, teams, types, budget=100.0, solver="cbc")
    assert "squad" in result
    assert "lineup" in result
    assert "captain" in result
    assert "vicecaptain" in result
    assert "objective" in result
