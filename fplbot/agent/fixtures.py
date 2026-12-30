"""Fixture difficulty matrix, blank and double gameweek detection (Day 5).

Parses the FPL ``/fixtures/`` feed into a team-by-gameweek grid carrying
home/away and the official fixture difficulty rating (FDR, 1 = easiest,
5 = hardest). Exposes:

- ``difficulty(team, gw)`` — FDR for a team in a gameweek
- ``difficulty_window(team, k)`` — average FDR over the next k gameweeks
- ``doubles()`` — gameweeks where a team plays twice (extra minutes)
- ``blanks()`` — gameweeks where a team plays zero times (mass non-scoring)

Designed to be tested offline against a frozen fixtures snapshot so the chip
engine (Days 13-14) and transfer agent (Days 10-11) have deterministic inputs.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from fplbot.core.models import Fixture


@dataclass(frozen=True)
class TeamFixture:
    """One fixture for one team within a gameweek."""

    gameweek: int
    opponent_id: int
    opponent_name: str
    is_home: bool
    difficulty: int  # 1 (easiest) .. 5 (hardest)
    kickoff_time: str | None = None


class FixtureMatrix:
    """Team-by-gameweek difficulty grid plus blank/double detection."""

    def __init__(self, fixtures: list[Fixture]) -> None:
        # gameweek -> team_id -> list[TeamFixture]
        self._by_gw_team: dict[int, dict[int, list[TeamFixture]]] = defaultdict(
            lambda: defaultdict(list)
        )
        # team_id -> set of gameweeks where it has >= 1 fixture
        self._team_gameweeks: dict[int, set[int]] = defaultdict(set)
        self._all_gameweeks: set[int] = set()

        for fx in fixtures:
            gw = fx.gameweek
            self._all_gameweeks.add(gw)
            # Home team fixture
            h = TeamFixture(
                gameweek=gw,
                opponent_id=fx.team_a,
                opponent_name="",
                is_home=True,
                difficulty=fx.difficulty_h or 3,
                kickoff_time=fx.kickoff_time,
            )
            self._by_gw_team[gw][fx.team_h].append(h)
            self._team_gameweeks[fx.team_h].add(gw)
            # Away team fixture
            a = TeamFixture(
                gameweek=gw,
                opponent_id=fx.team_h,
                opponent_name="",
                is_home=False,
                difficulty=fx.difficulty_a or 3,
                kickoff_time=fx.kickoff_time,
            )
            self._by_gw_team[gw][fx.team_a].append(a)
            self._team_gameweeks[fx.team_a].add(gw)

    # ── difficulty lookups ─────────────────────────────────────────────

    def difficulty(self, team_id: int, gameweek: int) -> int | None:
        """FDR for a team in a gameweek (None if no fixture / unknown).

        When a team has two fixtures in a gameweek (double), returns the
        average difficulty rounded down.
        """
        fixtures = self._by_gw_team.get(gameweek, {}).get(team_id, [])
        if not fixtures:
            return None
        return sum(f.difficulty for f in fixtures) // len(fixtures)

    def difficulty_window(self, team_id: int, k: int, start_gw: int | None = None) -> float | None:
        """Average FDR over the next k gameweeks, anchored at ``start_gw``.

        If ``start_gw`` is None, the window starts from the current/next
        gameweek that has fixture data for this team (not from GW1, which
        would cite historical August fixtures in December).

        Returns None if no fixture data exists in the window.
        """
        if k <= 0:
            return None
        gw_sorted = sorted(self._all_gameweeks)
        if not gw_sorted:
            return None
        # Determine the starting index: anchor at start_gw if provided,
        # otherwise at the team's first upcoming gameweek (>= start_gw if given).
        if start_gw is not None and start_gw in gw_sorted:
            start_idx = gw_sorted.index(start_gw)
        else:
            team_gws = sorted(g for g in self._team_gameweeks.get(team_id, []) if g in gw_sorted)
            start_idx = gw_sorted.index(team_gws[0]) if team_gws else 0
        window_gws = gw_sorted[start_idx : start_idx + k]
        values = [
            self.difficulty(team_id, gw)
            for gw in window_gws
            if self.difficulty(team_id, gw) is not None
        ]
        if not values:
            return None
        return sum(values) / len(values)

    # ── blank / double detection ───────────────────────────────────────

    def doubles(self) -> dict[int, list[int]]:
        """Gameweeks where a team plays twice -> {gameweek: [team_id, ...]}."""
        result: dict[int, list[int]] = defaultdict(list)
        for gw, teams in self._by_gw_team.items():
            for team_id, fixtures in teams.items():
                if len(fixtures) >= 2:
                    result[gw].append(team_id)
        return dict(result)

    def blanks(self, team_ids: list[int] | None = None) -> dict[int, list[int]]:
        """Gameweeks where a team plays zero -> {gameweek: [team_id, ...]}.

        By default considers all teams seen in the fixture feed. Pass
        ``team_ids`` to restrict to a subset (e.g. your squad's teams).
        """
        teams = team_ids or sorted(
            {tid for teams in self._team_gameweeks.values() for tid in teams}
        )
        all_gws = sorted(self._all_gameweeks)
        result: dict[int, list[int]] = defaultdict(list)
        for gw in all_gws:
            present = {tid for tid, fixtures in self._by_gw_team.get(gw, {}).items() if fixtures}
            for tid in teams:
                if tid not in present:
                    result[gw].append(tid)
        return dict(result)

    # ── convenience ────────────────────────────────────────────────────

    def gameweeks(self) -> list[int]:
        return sorted(self._all_gameweeks)

    def fixtures_for(self, team_id: int, gameweek: int) -> list[TeamFixture]:
        return list(self._by_gw_team.get(gameweek, {}).get(team_id, []))

    def has_double(self, team_id: int, gameweek: int) -> bool:
        return len(self.fixtures_for(team_id, gameweek)) >= 2

    def has_blank(self, team_id: int, gameweek: int) -> bool:
        return len(self.fixtures_for(team_id, gameweek)) == 0


def build_matrix(fixtures: list[Fixture]) -> FixtureMatrix:
    """Build a FixtureMatrix from a list of Fixture models."""
    return FixtureMatrix(fixtures)
