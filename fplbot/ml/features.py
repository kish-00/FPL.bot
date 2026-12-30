"""Feature engineering for FML ML models.

Builds feature vectors from FPL player data (bootstrap, fixtures, history)
for training and inference.
"""

from __future__ import annotations

import pandas as pd

POSITION_MAP = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def build_player_features(
    players_df: pd.DataFrame,
    fixtures_df: pd.DataFrame | None = None,
    team_strength_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build feature DataFrame from raw FPL player data.

    Parameters
    ----------
    players_df : pd.DataFrame
        Raw FPL elements data from bootstrap-static.
    fixtures_df : pd.DataFrame, optional
        Raw FPL fixtures data (for fixture difficulty).
    team_strength_df : pd.DataFrame, optional
        Team strength data (from bootstrap teams).

    Returns
    -------
    pd.DataFrame
        Feature matrix with one row per player.
    """
    df = players_df.copy()

    # Position
    df["position"] = df["element_type"].map(POSITION_MAP).fillna("UNK")
    df["is_gk"] = (df["element_type"] == 1).astype(int)
    df["is_def"] = (df["element_type"] == 2).astype(int)
    df["is_mid"] = (df["element_type"] == 3).astype(int)
    df["is_fwd"] = (df["element_type"] == 4).astype(int)

    # Price (in millions)
    df["price"] = df["now_cost"] / 10.0

    # Form and points per game (already in FPL data as strings)
    df["form"] = pd.to_numeric(df.get("form", 0), errors="coerce").fillna(0.0)
    df["points_per_game"] = pd.to_numeric(df.get("points_per_game", 0), errors="coerce").fillna(0.0)
    df["ict_index"] = pd.to_numeric(df.get("ict_index", 0), errors="coerce").fillna(0.0)

    # Expected points (FPL's own ep_next)
    df["ep_next"] = pd.to_numeric(df.get("ep_next", 0), errors="coerce").fillna(0.0)
    df["ep_this"] = pd.to_numeric(df.get("ep_this", 0), errors="coerce").fillna(0.0)

    # Minutes and involvement
    df["minutes"] = pd.to_numeric(df.get("minutes", 0), errors="coerce").fillna(0)
    df["goals_scored"] = pd.to_numeric(df.get("goals_scored", 0), errors="coerce").fillna(0)
    df["assists"] = pd.to_numeric(df.get("assists", 0), errors="coerce").fillna(0)
    df["clean_sheets"] = pd.to_numeric(df.get("clean_sheets", 0), errors="coerce").fillna(0)
    df["goals_conceded"] = pd.to_numeric(df.get("goals_conceded", 0), errors="coerce").fillna(0)
    df["bonus"] = pd.to_numeric(df.get("bonus", 0), errors="coerce").fillna(0)
    df["bps"] = pd.to_numeric(df.get("bps", 0), errors="coerce").fillna(0)

    # Influence, creativity, threat
    df["influence"] = pd.to_numeric(df.get("influence", 0), errors="coerce").fillna(0.0)
    df["creativity"] = pd.to_numeric(df.get("creativity", 0), errors="coerce").fillna(0.0)
    df["threat"] = pd.to_numeric(df.get("threat", 0), errors="coerce").fillna(0.0)

    # Transfers and ownership
    df["selected_by_percent"] = pd.to_numeric(
        df.get("selected_by_percent", 0), errors="coerce"
    ).fillna(0.0)
    df["transfers_in_event"] = pd.to_numeric(
        df.get("transfers_in_event", 0), errors="coerce"
    ).fillna(0)
    df["transfers_out_event"] = pd.to_numeric(
        df.get("transfers_out_event", 0), errors="coerce"
    ).fillna(0)
    df["transfers_in"] = pd.to_numeric(df.get("transfers_in", 0), errors="coerce").fillna(0)
    df["transfers_out"] = pd.to_numeric(df.get("transfers_out", 0), errors="coerce").fillna(0)

    # Chance of playing
    df["chance_next_round"] = pd.to_numeric(
        df.get("chance_of_playing_next_round", 100), errors="coerce"
    ).fillna(100.0)

    # Cost changes
    df["cost_change_event"] = pd.to_numeric(df.get("cost_change_event", 0), errors="coerce").fillna(
        0
    )
    df["cost_change_start"] = pd.to_numeric(df.get("cost_change_start", 0), errors="coerce").fillna(
        0
    )

    # Status (availability)
    df["is_available"] = (df.get("status", "a") == "a").astype(int)

    # Team strength (if provided)
    if team_strength_df is not None and "team" in df.columns:
        strength_map = team_strength_df.set_index("id")["strength"].to_dict()
        df["team_strength"] = df["team"].map(strength_map).fillna(3)

    # Fixture difficulty for next GW (if fixtures provided)
    if fixtures_df is not None and "team" in df.columns:
        # Map team -> next fixture difficulty
        if "finished" in fixtures_df.columns:
            upcoming = fixtures_df[fixtures_df["finished"] == False]  # noqa: E712
        else:
            upcoming = fixtures_df
        if not upcoming.empty:
            # For simplicity: average difficulty of team's next 2 fixtures
            team_diff: dict[int, list[float]] = {}
            for _, fx in upcoming.iterrows():
                th = fx.get("team_h")
                ta = fx.get("team_a")
                dh = fx.get("difficulty_h")
                da = fx.get("difficulty_a")
                if th is not None and dh is not None:
                    team_diff.setdefault(int(th), []).append(float(dh))
                if ta is not None and da is not None:
                    team_diff.setdefault(int(ta), []).append(float(da))

            avg_diff = {t: sum(vals) / len(vals) for t, vals in team_diff.items()}
            df["fixture_difficulty"] = df["team"].map(avg_diff).fillna(3.0)
        else:
            df["fixture_difficulty"] = 3.0
    else:
        df["fixture_difficulty"] = 3.0

    # Value metrics
    # ``value_form`` is kept: form/price is a leading value signal that does
    # not encode the XP target. ``value_ep`` (ep_next / price) was removed:
    # it directly encodes the ep_next target and is dead weight.
    df["value_form"] = df.apply(lambda r: r["form"] / r["price"] if r["price"] > 0 else 0.0, axis=1)

    # Points per 90 minutes
    df["points_per_90"] = df.apply(
        lambda r: (r["points_per_game"] * 90 / r["minutes"]) if r["minutes"] > 0 else 0.0,
        axis=1,
    )

    return df


def get_feature_columns() -> list[str]:
    """Return the shared base feature column names used by the ML models.

    ``ep_next`` and ``ep_this`` are deliberately EXCLUDED: they are FPL's own
    expected-points estimates and including them as features while training
    against ``ep_next`` as the target would be target leakage (the model
    would simply learn to echo its input).

    ``value_ep`` is also EXCLUDED: it is computed as ``ep_next / price``,
    so it directly encodes the XP target.

    ``cost_change_event`` and ``cost_change_start`` are EXCLUDED from the
    shared feature set: they are the inputs that determine the price-change
    direction target, so giving them to PriceChangeModel would let it echo
    its own label. They are not leading indicators of future points either,
    so dropping them does not hurt XP or Minutes modeling.

    ``minutes`` IS included here because it is a legitimate leading indicator
    for XP and price-change modeling. It is excluded only for MinutesModel
    (see get_minutes_feature_columns), since MinutesModel's target is binned
    minutes — including it would be direct target leakage.
    """
    return [
        "price",
        "form",
        "points_per_game",
        "ict_index",
        "minutes",
        "goals_scored",
        "assists",
        "clean_sheets",
        "goals_conceded",
        "bonus",
        "bps",
        "influence",
        "creativity",
        "threat",
        "selected_by_percent",
        "transfers_in_event",
        "transfers_out_event",
        "transfers_in",
        "transfers_out",
        "chance_next_round",
        "is_available",
        "team_strength",
        "fixture_difficulty",
        "is_gk",
        "is_def",
        "is_mid",
        "is_fwd",
        "value_form",
        "points_per_90",
    ]


def get_xp_feature_columns() -> list[str]:
    """Feature columns for XPModel (target: ep_next).

    Uses the shared base features; ep_next/ep_this are already excluded
    from the base set, so no further exclusions are needed.
    """
    return list(get_feature_columns())


def get_minutes_feature_columns() -> list[str]:
    """Feature columns for MinutesModel (target: binned minutes).

    ``minutes`` is excluded from the base set because it directly encodes
    the target (MinutesModel predicts a bin of the minutes feature itself).
    All other base features are legitimate leading indicators of future
    availability.
    """
    base = get_feature_columns()
    base.remove("minutes")
    return base


def get_price_change_feature_columns() -> list[str]:
    """Feature columns for PriceChangeModel (target: price change direction).

    Uses the shared base features; cost_change_event/cost_change_start are
    already excluded from the base set, so no further exclusions are needed.
    """
    return list(get_feature_columns())
