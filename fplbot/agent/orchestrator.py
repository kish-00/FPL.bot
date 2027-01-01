"""Agent orchestrator (Day 15, Milestone M2).

Runs the observe -> orient -> decide -> act -> journal loop to produce one
complete weekly plan (transfers, captaincy, chip timing) with rationales.

    observe:   refresh the FPL cache and validate schemas
    orient:    establish gameweek state (deadline, free transfers, chips)
               from the authenticated /my-team/ session when available;
               otherwise fall back to public data + a placeholder squad
    decide:    chips -> transfers -> captaincy (chips first)
    act:       write plan.json and plan.md
    journal:   append a structured decision journal entry

Degrades gracefully: without a login session the planner uses public data
and a placeholder squad, and the plan states the limitation.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from fplbot.agent.captain_agent import CaptainPick, pick_captain
from fplbot.agent.chip_agent import ChipDecision, PlanDraft, assemble_weekly_plan
from fplbot.agent.fixtures import FixtureMatrix, build_matrix
from fplbot.agent.guardrails import Guardrails, load_json
from fplbot.agent.transfer_plan import TransferDecision, plan_transfers
from fplbot.core.models import Fixture, Player
from fplbot.data.cache import CacheManager
from fplbot.data.fetcher import FPLClient, fetch_fixtures, fetch_players
from fplbot.data.public_picks import fetch_real_squad_state

logger = logging.getLogger(__name__)

PLAN_JSON = Path("data/plan.json")
PLAN_MD = Path("data/plan.md")
JOURNAL_DIR = Path("state")
LAST_RUN = JOURNAL_DIR / "last_run.json"
JOURNAL = JOURNAL_DIR / "journal.md"


def _fetch_element_summary(client: FPLClient, pid: int) -> dict:
    """Fetch one element summary, returning {} on any failure."""
    try:
        return client.get_element_summary(pid)
    except Exception:
        return {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _current_and_next_gameweek(events: list[dict]) -> tuple[int, int]:
    current = next((e["id"] for e in events if e.get("is_current")), None)
    nxt = next((e["id"] for e in events if e.get("is_next")), None)
    return current or nxt or 1, nxt or current or 1


def _parse_event_deadline(event: dict) -> datetime | None:
    """Parse a gameweek event's deadline as an aware UTC datetime.

    FPL returns deadlines both as ``deadline_time_epoch`` (unix int) and,
    on some endpoints, as ``deadline_time`` (ISO-8601 string ending in Z).
    Normalise to a datetime so callers never pass a string to
    :func:`datetime.fromtimestamp`.
    """
    epoch = event.get("deadline_time_epoch")
    if epoch is not None:
        return datetime.fromtimestamp(int(epoch), tz=timezone.utc)

    iso = event.get("deadline_time")
    if iso:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    return None


def _extract_my_team_state(data: dict, current_gw: int) -> tuple[float, int, list[dict]]:
    """Extract bank, free_transfers and chips from a /my-team/ response.

    FPL /my-team/ returns:
      - ``bank`` in tenths of a million at top level
      - ``entry_history`` as a LIST of per-gameweek entries (current GW shows
        the latest bank and transfers made)
      - ``chips`` at top level
      - ``free_transfers`` is not directly exposed — FPL grants 1 per GW
        (rolls over, max 2) — so we derive it from transfers made this GW.

    Returns (bank, free_transfers, chips).
    """
    # Bank: top-level field first (current available bank), then current GW's
    # entry_history entry (tenths of £m).
    bank_raw = data.get("bank")
    entry_history = data.get("entry_history") or []
    if isinstance(entry_history, dict):
        entry_history = [entry_history]
    if not isinstance(entry_history, list):
        entry_history = []

    current_entry = {}
    for e in entry_history:
        if isinstance(e, dict) and e.get("event") == current_gw:
            current_entry = e
            break
    if not current_entry and entry_history:
        current_entry = entry_history[-1]

    if bank_raw is None:
        bank_raw = current_entry.get("bank", 0)
    bank = float(bank_raw or 0) / 10.0

    # Free transfers: try top-level, then entry_history, then derive from
    # transfers made this GW (1 free per GW, max 2).
    free_transfers_raw = data.get("free_transfers")
    if free_transfers_raw is None and isinstance(current_entry, dict):
        free_transfers_raw = current_entry.get("free_transfers")
    if free_transfers_raw is None:
        event_transfers = int(current_entry.get("event_transfers", 0) or 0)
        free_transfers_raw = max(0, min(2, 1 - event_transfers))
    free_transfers = int(free_transfers_raw)

    chips = data.get("chips") or []
    return bank, free_transfers, chips


def _teams_lookup(bootstrap: dict) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for t in bootstrap.get("teams", []):
        out[int(t["id"])] = {
            "name": t.get("name", ""),
            "strength_defence_home": int(t.get("strength_defence_home", 3) or 3),
            "strength_defence_away": int(t.get("strength_defence_away", 3) or 3),
        }
    return out


class Orchestrator:
    """The weekly agent loop."""

    def __init__(
        self,
        client: FPLClient | None = None,
        cache: CacheManager | None = None,
        entry_id: int | None = None,
        guardrails: Guardrails | None = None,
    ) -> None:
        self.client = client or FPLClient()
        self.cache = cache or CacheManager(cache_dir="data/cache")
        self.entry_id = entry_id
        self.guardrails = guardrails or Guardrails()  # dry-run default

    # ── observe ──

    def observe(self) -> tuple[dict, list[Fixture], FixtureMatrix]:
        """Refresh the public cache and build the fixture matrix."""
        bootstrap = self.client.get_bootstrap()
        self.cache.put("bootstrap-static/", bootstrap)
        fixtures = fetch_fixtures(client=self.client)
        self.cache.put("fixtures/", [f.model_dump() for f in fixtures])
        matrix = build_matrix(fixtures)
        return bootstrap, fixtures, matrix

    # ── orient ──

    def orient(self, bootstrap: dict, current_gw: int) -> dict:
        """Establish gameweek state.

        Tries the authenticated /my-team/ session; falls back to public data
        plus a placeholder squad (top 15 players by ep_next) when unavailable.
        """
        events = bootstrap.get("events", [])
        deadline = ""
        for ev in events:
            if ev.get("id") == current_gw:
                deadline = ev.get("deadline_time", "")
                break

        players = fetch_players(client=self.client)
        # Placeholder squad: a valid optimal 15-man squad from the solver
        # (used when no authenticated session is available). If the solver
        # fails we do NOT silently substitute a phantom squad the user
        # doesn't own (issue #27) — we use an empty squad and let the plan
        # state the limitation.
        placeholder: list[Player] = []
        try:
            from fplbot.optimize.single_period import solve_single_period

            placeholder_result = solve_single_period(players=players, budget=100.0, use_ml=False)
            placeholder = list(placeholder_result.squad)
        except Exception as exc:
            logger.warning(
                "Solver failed to build placeholder squad: %s — using empty placeholder", exc
            )

        # Build the squad: if an authenticated session is available, use the
        # user's actual picks from /my-team/. If the session isn't available
        # (no browser login captured), fall back to the user's REAL squad from
        # the public /entry/{id}/event/{gw}/picks/ endpoint — no auth needed.
        # Only when neither is available do we use a placeholder squad, which
        # the CLI refuses to publish (issue #11).
        #
        # ``squad_note`` records why the real squad could not be read and is
        # surfaced in plan artifacts and the CLI, so a placeholder plan is
        # never mistaken for a personal one.
        squad_note = ""
        if self.entry_id is None:
            squad_note = "no entry id supplied — placeholder squad"
        if self.entry_id is not None:
            # ── 1. Authenticated /my-team/ session (real squad + chips) ──
            # Only attempt /my-team/ when a captured storage_state exists; an
            # interactive browser login is inappropriate for automated runs,
            # so skip straight to public picks when no session was captured.
            from fplbot.agent.session_manager import SessionManager

            mgr = SessionManager(entry_id=self.entry_id)
            if mgr.load_storage_state() is None:
                mgr.close()
            else:
                try:
                    ctx = mgr.ensure_session(headless=True, allow_interactive=False)
                    my_team = ctx.request.get(
                        f"{self.client.base_url.rstrip('/')}/my-team/{self.entry_id}/"
                    )
                    if my_team.status == 200:
                        data = my_team.json()
                        # Extract the user's chosen players from /my-team/.
                        # FPL /my-team/ uses "element" for the player index.
                        picks = data.get("picks") or []
                        picked_ids = {p["element"] for p in picks}
                        # Resolve picks to Player objects using the players list
                        # already fetched during orient (Player models with .id).
                        player_map = {p.id: p for p in players}
                        actual_squad = [player_map[pid] for pid in picked_ids if pid in player_map]

                        bank, free_transfers, chips = _extract_my_team_state(data, current_gw)
                        # FPL chip codes map to the title-case names the chip
                        # agent expects.
                        chip_name_map = {
                            "wildcard": "Wildcard",
                            "freehit": "Free Hit",
                            "bboost": "Bench Boost",
                            "3xc": "Triple Captain",
                        }
                        chips_remaining = [
                            chip_name_map.get(c["name"], c["name"])
                            for c in chips
                            if not c.get("played", False)
                        ]
                        chips_used = [
                            chip_name_map.get(c["name"], c["name"])
                            for c in chips
                            if c.get("played", False)
                        ]

                        state = {
                            "gameweek": current_gw,
                            "deadline": deadline,
                            "session_available": True,
                            "squad_source": "my-team",
                            "squad": actual_squad,
                            "bank": bank,
                            "free_transfers": free_transfers,
                            "chips_remaining": chips_remaining,
                            "chips_used": chips_used,
                            "placeholder": False,
                            "squad_note": "",
                        }
                        return state
                    logger.warning(
                        "/my-team/ returned %s — falling back to public picks", my_team.status
                    )
                except Exception as exc:
                    squad_note = f"authenticated session unavailable ({type(exc).__name__}: {exc})"
                    logger.warning(
                        "Session failed (entry_id=%s): %s — falling back to public picks",
                        self.entry_id,
                        exc,
                    )
                finally:
                    mgr.close()

            # ── 2. Public picks fallback (real squad, no auth) ──
            try:
                actual_squad, picks_gw, bank, free_transfers = fetch_real_squad_state(
                    players, self.entry_id, current_gw
                )
            except Exception as exc:
                squad_note = f"public picks unavailable ({type(exc).__name__}: {exc})"
                logger.warning(
                    "Public picks failed (entry_id=%s): %s — falling back to placeholder squad",
                    self.entry_id,
                    exc,
                )
            else:
                state = {
                    "gameweek": current_gw,
                    "deadline": deadline,
                    "session_available": False,
                    "squad_source": "public-picks",
                    "squad": actual_squad,
                    "bank": bank,
                    "free_transfers": free_transfers,
                    # Chips aren't exposed by the public endpoints; unknown
                    # rather than guessed, so the chip engine holds.
                    "chips_remaining": [],
                    "chips_used": [],
                    "picks_gw": picks_gw,
                    "placeholder": False,
                    "squad_note": squad_note,
                }
                return state

        state = {
            "gameweek": current_gw,
            "deadline": deadline,
            "session_available": False,
            "squad_source": "placeholder",
            "squad": placeholder,
            "bank": 100.0,
            "free_transfers": 2,
            "chips_remaining": ["Wildcard", "Free Hit", "Bench Boost", "Triple Captain"],
            "chips_used": [],
            "placeholder": True,
            "squad_note": squad_note,
        }
        return state

    # ── decide ──

    def _summaries_for(self, player_ids: list[int]) -> dict[int, dict]:
        """Fetch element summaries (cached) for a subset of players."""
        summaries: dict[int, dict] = {}
        for pid in player_ids:
            summaries[pid] = _fetch_element_summary(self.client, pid)
        return summaries

    def decide(
        self,
        matrix: FixtureMatrix,
        bootstrap: dict,
        state: dict,
    ) -> tuple[ChipDecision | None, TransferDecision | None, list[CaptainPick]]:
        """Run chips -> transfers -> captaincy."""
        squad: list[Player] = state["squad"]
        bank: float = state["bank"]
        free_transfers: int = state["free_transfers"]
        gameweek: int = state["gameweek"]

        # Element summaries for the squad (form index source).
        summaries = self._summaries_for([p.id for p in squad])

        # Chips first (a chip can change the transfer context).
        all_players = fetch_players(client=self.client)
        gameweeks = list(range(gameweek, min(gameweek + 6, 39)))
        chip_decision = None
        if state["chips_remaining"]:
            from fplbot.agent.chip_agent import evaluate

            chip_decision = evaluate(
                matrix=matrix,
                squad=squad,
                market=all_players,
                bank=bank,
                free_transfers=free_transfers,
                available_chips=state["chips_remaining"],
                gameweeks=gameweeks,
            )

        # Transfers.
        transfer_decision = None
        if squad:
            from fplbot.agent.transfer_agent import buy_candidates, sell_candidates

            squad_ids = {p.id for p in squad}
            sells = sell_candidates(squad, summaries, matrix, gameweek=gameweek)
            market = [p for p in all_players if p.id not in squad_ids]
            buys = buy_candidates(market, squad, summaries, matrix, bank, gameweek=gameweek)
            transfer_decision = plan_transfers(
                squad=squad,
                bank=bank,
                free_transfers=free_transfers,
                sells=sells,
                buys=buys,
                matrix=matrix,
                gameweek=gameweek,
            )

        # Captaincy.
        teams = _teams_lookup(bootstrap)
        captain_picks = pick_captain(
            starters=squad,
            summaries=summaries,
            matrix=matrix,
            teams=teams,
            gameweek=gameweek,
        )

        return chip_decision, transfer_decision, captain_picks

    # ── act ──

    def act(
        self,
        gameweek: int,
        chip_decision: ChipDecision | None,
        transfer_decision: TransferDecision | None,
        captain_picks: list[CaptainPick],
        state: dict,
    ) -> PlanDraft:
        """Write plan.json, plan.md and return a PlanDraft."""
        captain = captain_picks[0] if captain_picks else None

        draft = assemble_weekly_plan(
            gameweek=gameweek,
            transfer_decision=transfer_decision,
            captain_pick=captain,
            chip_decision=chip_decision,
            chips_remaining=state.get("chips_remaining", []),
        )
        draft.placeholder_squad = state.get("placeholder", False)
        draft.squad_source = state.get("squad_source", "unknown")
        draft.chips_remaining = state.get("chips_remaining", [])
        draft.squad_note = state.get("squad_note", "") or ""

        # --- plan.json (machine-readable) ---
        plan_json = {
            "gameweek": gameweek,
            "deadline": state["deadline"],
            "generated_at": _now_iso(),
            "session_available": state["session_available"],
            "placeholder_squad": state.get("placeholder", False),
            "squad_source": state.get("squad_source", "unknown"),
            "squad_note": draft.squad_note,
            "squad_state": {
                "bank": state["bank"],
                "free_transfers": state["free_transfers"],
                "chips_remaining": state["chips_remaining"],
                "chips_used": state["chips_used"],
            },
            "chip": (
                {
                    "chip": chip_decision.chip,
                    "gameweek": chip_decision.gameweek,
                    "why": chip_decision.why,
                    "expected_value": chip_decision.expected_value,
                    "baseline_value": chip_decision.baseline_value,
                    "uplift": chip_decision.uplift,
                }
                if chip_decision
                else None
            ),
            "transfers": [
                {
                    "player_out": t.player_out.web_name,
                    "player_in": t.player_in.web_name,
                    "cost_delta": t.cost_delta,
                }
                for t in (transfer_decision.transfers if transfer_decision else [])
            ],
            "captain": (
                {
                    "player": captain.player.web_name,
                    "score": captain.score,
                    "rationale": captain.rationale,
                }
                if captain
                else None
            ),
            "rationale_summary": draft.rationale_summary,
        }
        # Dry-run computes and explains without writing artifacts. Only
        # persist plan.json / plan.md when writes are explicitly enabled.
        if self.guardrails.write_enabled:
            PLAN_JSON.parent.mkdir(parents=True, exist_ok=True)
            PLAN_JSON.write_text(json.dumps(plan_json, indent=2))

            # --- plan.md (human-readable) ---
            lines = [
                f"# FPL.bot Weekly Plan — Gameweek {gameweek}",
                f"Generated: {_now_iso()} | Deadline: {state['deadline']}",
            ]
            sess = "yes" if state["session_available"] else "no (public data only)"
            lines.append(f"Authenticated session: {sess}")
            if state.get("placeholder", False):
                lines.append("")
                lines.append("---")
                lines.append("PLACEHOLDER SQUAD — not your team")
                lines.append(
                    "The agent could not authenticate your /my-team/ session; "
                    "all recommendations are based on a fallback squad."
                )
                lines.append("---")
                lines.append("")
            lines += ["", "## Summary", draft.rationale_summary, ""]
            if chip_decision:
                lines += [
                    "## Chip",
                    f"- {chip_decision.chip or 'Hold'} in gameweek "
                    f"{chip_decision.gameweek or 'n/a'}",
                    f"- {chip_decision.why}",
                    "",
                ]
            if transfer_decision:
                lines += ["## Transfers"]
                if transfer_decision.transfers:
                    for t in transfer_decision.transfers:
                        lines.append(
                            f"- OUT {t.player_out.web_name} -> IN {t.player_in.web_name} "
                            f"(£{t.cost_delta:+.1f})"
                        )
                    lines.append(f"- Hit cost: {transfer_decision.hit_cost} pts")
                    lines.append(
                        f"- Expected gain (2 GWs): {transfer_decision.expected_gain_2gw} EP"
                    )
                else:
                    lines.append("- Hold (no change justified)")
                lines.append("")
            if captain:
                lines.append("## Captain")
                lines.append(f"- {captain.player.web_name} (score {captain.score})")
                lines.append(f"- {captain.rationale}")
                lines.append("")
            lines.append(
                "> This is a recommendation. Review before making changes to your FPL team."
            )
            PLAN_MD.write_text("\n".join(lines))

        return draft

    # ── journal ──

    def journal(
        self,
        gameweek: int,
        state: dict,
        chip_decision: ChipDecision | None,
        transfer_decision: TransferDecision | None,
        captain_picks: list[CaptainPick],
        skip: bool = False,
    ) -> None:
        """Append a structured decision journal entry.

        When ``skip`` is True (idempotent skip), only the journal file is
        appended — ``state/last_run.json`` is left untouched so a previously
        published plan is never overwritten or locked out by a skip.
        """
        JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
        entry = {
            "gameweek": gameweek,
            "timestamp": _now_iso(),
            "session_available": state["session_available"],
            "chip": chip_decision.chip if chip_decision else None,
            "chip_gameweek": chip_decision.gameweek if chip_decision else None,
            "transfers": [
                {"out": t.player_out.web_name, "in": t.player_in.web_name}
                for t in (transfer_decision.transfers if transfer_decision else [])
            ],
            "captain": captain_picks[0].player.web_name if captain_picks else None,
        }
        if not skip:
            last = {
                "last_run": entry["timestamp"],
                "gameweek": gameweek,
                "decisions": entry,
            }
            LAST_RUN.write_text(json.dumps(last, indent=2))
        with JOURNAL.open("a") as f:
            f.write(f"\n## Gameweek {gameweek} — {entry['timestamp']}\n")
            sess = "authenticated" if state["session_available"] else "public-only"
            f.write(f"- Session: {sess}\n")
            f.write(f"- Chip: {entry['chip'] or 'hold'}\n")
            f.write(f"- Transfers: {len(entry['transfers'])}\n")
            f.write(f"- Captain: {entry['captain'] or 'none'}\n")

    def record_outcome(
        self,
        gameweek: int,
        actual_transfers: list[dict] | None = None,
        actual_captain: str | None = None,
        actual_chip: str | None = None,
        notes: str | None = None,
    ) -> None:
        """Append an outcome-tracking entry to the journal.

        Records what actually happened after a gameweek completes so the
        agent's predictions can be compared against reality ("last week we
        said X, you got Y"). Intended to be called post-gameweek, once
        actual FPL results are known.
        """
        JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a") as f:
            f.write(f"\n## Gameweek {gameweek} — Outcome tracking (post-GW)\n")
            f.write(f"- Recorded: {_now_iso()}\n")
            if actual_transfers is not None:
                f.write(f"- Actual transfers: {len(actual_transfers)}\n")
                for t in actual_transfers:
                    f.write(f"  - {t.get('out', '?')} -> {t.get('in', '?')}\n")
            else:
                f.write("- Actual transfers: not recorded\n")
            f.write(f"- Actual captain: {actual_captain or 'not recorded'}\n")
            f.write(f"- Actual chip: {actual_chip or 'hold/not recorded'}\n")
            if notes:
                f.write(f"- Notes: {notes}\n")

    # ── full loop ──

    def _already_processed(self, gameweek: int | None) -> bool:
        """Idempotency check: skip if this gameweek was already processed."""
        if gameweek is None:
            return False
        last = load_json(LAST_RUN)
        if not last:
            return False
        return int(last.get("gameweek", -1)) == int(gameweek)

    def _last_draft(self) -> PlanDraft:
        """Return a no-op draft when a run is skipped for idempotency."""
        from fplbot.agent.chip_agent import ChipDecision

        return PlanDraft(
            gameweek=int((load_json(LAST_RUN) or {}).get("gameweek", 0)),
            transfers=[],
            captain=None,
            chip=ChipDecision(
                chip=None,
                gameweek=None,
                why="hold: idempotent skip (gameweek already processed)",
                expected_value=0.0,
                baseline_value=0.0,
                uplift=0.0,
                option_value_note="",
            ),
            rationale_summary="hold: idempotent skip (gameweek already processed)",
            kind="skip",
        )

    def run(self, gameweek: int | None = None, entry_id: int | None = None) -> PlanDraft:
        """Run one observe -> orient -> decide -> act -> journal loop.

        Idempotent: if this gameweek was already processed in the last run
        and nothing has changed, the run is skipped (no duplicate
        recommendations). A skip journal entry is appended; the previously
        published plan stays live on the Worker.
        """
        if entry_id is not None:
            self.entry_id = entry_id
        if self._already_processed(gameweek):
            logger.info("Idempotent skip: gameweek already processed")
            # Journal the skip so the audit trail records it, but do NOT
            # touch state/last_run.json — the previously published plan stays
            # live on the Worker API and a skip must never overwrite it.
            self.journal(
                gameweek or (load_json(LAST_RUN) or {}).get("gameweek", 0),
                {"session_available": False},  # skip has no real session state
                None,  # chip_decision
                None,  # transfer_decision
                [],  # captain_picks
                skip=True,
            )
            return self._last_draft()
        bootstrap, fixtures, matrix = self.observe()
        current_gw, next_gw = _current_and_next_gameweek(bootstrap.get("events", []))
        # Prefer the next gameweek if the current one's deadline has already
        # passed (i.e. we are past the deadline and planning for the wrong GW).
        # Fall back to current_gw only when next_gw is unavailable or the current
        # GW deadline has not yet passed.
        if gameweek is not None:
            gw = gameweek
        elif next_gw is not None:
            # Deadline-aware fallback: only switch to next_gw if the current
            # GW's deadline has already passed.
            events = bootstrap.get("events", [])
            current_event = next((e for e in events if e.get("id") == current_gw), None)
            if current_event and current_event.get("deadline_time"):
                deadline = _parse_event_deadline(current_event)
                if deadline is not None:
                    gw = next_gw if deadline < datetime.now(tz=timezone.utc) else current_gw
            else:
                gw = next_gw  # no deadline info, default to next
        else:
            gw = current_gw
        state = self.orient(bootstrap, gw)
        chip_decision, transfer_decision, captain_picks = self.decide(matrix, bootstrap, state)
        draft = self.act(gw, chip_decision, transfer_decision, captain_picks, state)

        # Only journal (marking the gameweek processed) when writes are
        # enabled. Dry-run computes and explains without marking anything.
        if self.guardrails.write_enabled:
            self.journal(gw, state, chip_decision, transfer_decision, captain_picks)

        # Structured decision log via guardrails (audit trail).
        self.guardrails.log_decision(
            gw,
            {
                "chip": chip_decision.chip if chip_decision else None,
                "chip_gameweek": chip_decision.gameweek if chip_decision else None,
                "transfers": len(transfer_decision.transfers) if transfer_decision else 0,
                "hit_cost": transfer_decision.hit_cost if transfer_decision else 0,
                "captain": captain_picks[0].player.web_name if captain_picks else None,
                "dry_run": self.guardrails.dry_run,
            },
        )
        return draft


def _optional_int(value: str) -> int | None:
    """Parse an optional int CLI argument; treat an empty value as omitted."""
    return int(value) if value.strip() else None


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint: run the agent loop once."""
    import argparse

    parser = argparse.ArgumentParser(description="Run the FPL.bot agent loop once.")
    parser.add_argument("--entry-id", type=_optional_int, default=None, help="FPL entry id")
    parser.add_argument("--gameweek", type=_optional_int, default=None, help="Target gameweek")
    args = parser.parse_args(argv)

    orch = Orchestrator(entry_id=args.entry_id)
    draft = orch.run(gameweek=args.gameweek)
    print(f"FPL.bot agent run complete — Gameweek {draft.gameweek} ({draft.kind})")
    if draft.chip:
        print(f"  Chip: {draft.chip.chip or 'hold'} (GW {draft.chip.gameweek})")
    if draft.captain:
        print(f"  Captain: {draft.captain.player.web_name}")
    print(f"  Transfers: {len(draft.transfers)}")
    if orch.guardrails.write_enabled:
        print("  Plan written to data/plan.json and data/plan.md")
    else:
        print("  Dry-run: plan computed but not written. Use --confirm to persist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
