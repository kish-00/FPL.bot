"""Core data models for FPL entities."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

Position = Literal["GK", "DEF", "MID", "FWD"]


class Player(BaseModel):
    """A single FPL player with static and dynamic attributes."""

    id: int
    web_name: str
    first_name: str
    last_name: str
    team_name: str
    position: Position
    price: float  # in millions (e.g. 8.5)
    now_cost: int  # raw FPL cost in tenths
    element_type: int  # FPL internal type id (1=GK, 2=DEF, 3=MID, 4=FWD)
    team_id: int
    status: str = "a"  # a = available, d = doubtful, n = not available, u = unavailable
    chance_of_playing_next_round: int | None = None
    chance_of_playing_this_round: int | None = None
    selected_by_percent: float = 0.0
    form: float = 0.0
    points_per_game: float = 0.0
    ict_index: float = 0.0
    ep_this: float = 0.0  # expected points this gameweek
    ep_next: float = 0.0  # expected points next gameweek
    minutes: int = 0
    goals_scored: int = 0
    assists: int = 0
    clean_sheets: int = 0
    goals_conceded: int = 0
    bonus: int = 0
    bps: int = 0
    influence: float = 0.0
    creativity: float = 0.0
    threat: float = 0.0
    transfers_in: int = 0
    transfers_out: int = 0
    transfers_in_event: int = 0
    transfers_out_event: int = 0
    news: str = ""
    news_dt: str | None = None
    cost_change_start: float = 0.0
    cost_change_event: float = 0.0

    @property
    def is_available(self) -> bool:
        return self.status == "a"

    @property
    def value_form(self) -> float:
        """Points per million (form / price)."""
        if self.price <= 0:
            return 0.0
        return self.form / self.price

    @property
    def value_ep(self) -> float:
        """Expected points per million."""
        if self.price <= 0:
            return 0.0
        return self.ep_next / self.price


class Team(BaseModel):
    """An FPL team (real-life Premier League club)."""

    id: int
    name: str
    short_name: str
    strength: int = 3  # 1-5 overall team strength
    strength_attack_home: int = 3
    strength_attack_away: int = 3
    strength_defence_home: int = 3
    strength_defence_away: int = 3


class Fixture(BaseModel):
    """A single Premier League fixture."""

    id: int
    gameweek: int
    team_h: int  # home team id
    team_a: int  # away team id
    team_h_score: int | None = None
    team_a_score: int | None = None
    finished: bool = False
    kickoff_time: str | None = None
    difficulty_h: int | None = None  # FPL fixture difficulty for home
    difficulty_a: int | None = None  # FPL fixture difficulty for away

    def is_home_for(self, team_id: int) -> bool:
        """Return True if the given team is playing at home in this fixture."""
        return self.team_h == team_id


class Gameweek(BaseModel):
    """A single gameweek."""

    id: int
    name: str
    deadline_time: str
    is_current: bool = False
    is_next: bool = False
    is_previous: bool = False
    average_entry_score: int = 0


@dataclass
class Squad:
    """An FPL squad: 15 players with formation constraints."""

    players: list[Player] = field(default_factory=list)
    formation: tuple[int, int, int, int] = (1, 4, 4, 2)  # GK, DEF, MID, FWD

    @property
    def total_cost(self) -> float:
        return sum(p.price for p in self.players)

    @property
    def by_position(self) -> dict[str, list[Player]]:
        result: dict[str, list[Player]] = {"GK": [], "DEF": [], "MID": [], "FWD": []}
        for p in self.players:
            result[p.position].append(p)
        return result

    @property
    def is_valid(self) -> bool:
        if len(self.players) != 15:
            return False
        pos_counts = {pos: len(players) for pos, players in self.by_position.items()}
        return pos_counts == {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}

    @property
    def teams(self) -> set[int]:
        return {p.team_id for p in self.players}

    def team_count(self, team_id: int) -> int:
        return sum(1 for p in self.players if p.team_id == team_id)


@dataclass
class OptimizationResult:
    """Result from the optimization engine."""

    squad: list[Player]
    starting_11: list[Player]
    bench: list[Player]
    captain: Player | None = None
    vice_captain: Player | None = None
    total_expected_points: float = 0.0
    total_cost: float = 0.0
    gameweek: int | None = None
    solver_status: str = ""
    solve_time_seconds: float = 0.0

    @property
    def bench_order(self) -> list[Player]:
        """Bench sorted by FPL substitution priority (GK first, then by order)."""
        bench = list(self.bench)
        gks = [p for p in bench if p.position == "GK"]
        outfield = [p for p in bench if p.position != "GK"]
        return gks + outfield


class TransferPlan(BaseModel):
    """A recommended transfer: player out, player in, cost delta."""

    gameweek: int
    player_out: Player
    player_in: Player
    cost_delta: float = 0.0
    reason: str = ""
    expected_point_gain: float = 0.0
