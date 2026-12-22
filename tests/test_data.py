"""Tests for the data module."""

import os
import tempfile

import pandas as pd

from fpl_bot.config import FPLConfig
from fpl_bot.data import get_merged_data


def test_config_defaults():
    config = FPLConfig()
    assert config.api_base_url == "https://fantasy.premierleague.com/api"
    assert config.budget == 100.0
    assert config.solver == "cbc"


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("FPL_BUDGET", "85.0")
    monkeypatch.setenv("FPL_SOLVER", "cbc")
    config = FPLConfig.from_env()
    assert config.budget == 85.0
    assert config.solver == "cbc"


def test_merged_data_structure(monkeypatch):
    """get_merged_data should return the expected keys without network."""
    # We monkeypatch fetch_bootstrap to avoid network calls in CI.
    import fpl_bot.data as data_mod

    fake_elements = pd.DataFrame([
        {"id": 1, "web_name": "Player1", "team": 1, "element_type": 1, "now_cost": 45, "total_points": 10},
        {"id": 2, "web_name": "Player2", "team": 1, "element_type": 2, "now_cost": 50, "total_points": 20},
    ])
    fake_teams = pd.DataFrame([{"id": 1, "name": "Arsenal"}])
    fake_types = pd.DataFrame([{"id": 1, "singular_name": "GKP"}, {"id": 2, "singular_name": "DEF"}])

    class FakeResp:
        def raise_for_status(self):
            pass
        def json(self):
            return {"elements": fake_elements, "teams": fake_teams, "element_types": fake_types}

    monkeypatch.setattr(data_mod.requests, "get", lambda *a, **k: FakeResp())

    result = data_mod.get_merged_data(FPLConfig(request_timeout=5))
    assert set(result.keys()) == {"merged_data", "team_data", "type_data", "next_gw"}
    assert isinstance(result["merged_data"], pd.DataFrame)
    assert isinstance(result["team_data"], pd.DataFrame)
    assert isinstance(result["type_data"], pd.DataFrame)
    assert isinstance(result["next_gw"], int)
