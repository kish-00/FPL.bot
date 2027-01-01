"""Public (no-auth) FPL squad resolution.

Resolves a real FPL entry's squad from the public
``/entry/{id}/event/{gw}/picks/`` endpoint — no browser login or auth
cookies required. This lets the agent plan (and publish) a plan built on
the user's *actual* team rather than a placeholder (issue #11).

The endpoint returns the picks for a single gameweek. When the target
gameweek has no picks yet (pre-deadline planning) we fall back to the
entry's ``current_event`` picks (the latest completed gameweek) and then
apply any pending transfers made for the target gameweek.
"""

from __future__ import annotations

import logging
from typing import Any

import requests

from fplbot.core.models import Player

FPL_API_BASE = "https://fantasy.premierleague.com/api"
HEADERS = {"Accept": "application/json", "User-Agent": "fplbot/0.1.0"}

logger = logging.getLogger(__name__)


def _get(url: str, timeout: int = 20) -> Any:
    """GET a public FPL API endpoint, returning parsed JSON or {} on 404."""
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    if resp.status_code == 404:
        return {}
    if resp.status_code != 200:
        raise RuntimeError(f"FPL API {url} returned HTTP {resp.status_code}")
    return resp.json()


def _transfers_for_gameweek(entry_id: int, gw: int) -> list[dict[str, Any]]:
    """Transfers already made for a specific gameweek.

    /entry/{id}/transfers/ returns the full season history. We only want
    transfers whose ``event`` is ``gw`` — those are pending transfers made
    pre-deadline that aren't yet reflected in any gameweek's picks.

    Only consulted on the fallback path (target GW has no picks yet).
    Note: if the fallback picks predate the target by more than one
    gameweek (``picks_gw < gameweek - 1``), transfers in intermediate
    gameweeks are ignored — only ``event == gameweek`` transfers apply.
    This is a known limitation of the public-picks path.
    """
    data = _get(f"{FPL_API_BASE}/entry/{entry_id}/transfers/")
    current = data.get("current") if isinstance(data, dict) else data
    current = current if isinstance(current, list) else []
    return [
        t for t in current if t.get("element_in") and t.get("element_out") and t.get("event") == gw
    ]


def fetch_real_squad_state(
    players: list[Player],
    entry_id: int,
    gameweek: int,
) -> tuple[list[Player], int, float, int]:
    """Fetch the user's real squad plus bank/free transfers from public endpoints.

    Tries the target gameweek's picks first; falls back to the entry's
    ``current_event`` picks (latest completed GW) when the target GW has no
    picks yet. Applies pending transfers for the target gameweek on the
    fallback path.

    Bank is read from ``/entry/{id}/history/`` (tenths of £m). Free transfers
    are not exposed by the public endpoints, so they are derived conservatively
    from transfers made this gameweek (1 free per GW, max 2).

    Returns
    -------
    (squad, picks_gw, bank, free_transfers) : tuple[list[Player], int, float, int]
        The resolved squad, the gameweek whose picks were used, the bank in
        £m, and the derived free transfers.
    """

    # ── Resolve picks ──
    def _picks_for(gw: int) -> list[dict[str, Any]]:
        return _get(f"{FPL_API_BASE}/entry/{entry_id}/event/{gw}/picks/").get("picks") or []

    picks = _picks_for(gameweek)
    picks_gw = gameweek

    # Fall back to the entry's current event (latest completed GW) when the
    # target GW has no picks yet (pre-deadline planning).
    if not picks:
        try:
            entry = _get(f"{FPL_API_BASE}/entry/{entry_id}/")
            current_event = entry.get("current_event")
            if current_event and current_event != gameweek:
                picks = _picks_for(current_event)
                picks_gw = current_event
        except Exception:
            # Entry info unavailable — fall through with whatever picks we have.
            pass

    if not picks:
        raise RuntimeError(f"No picks found for entry {entry_id} at GW {gameweek} or current event")

    # ── Bank + free transfers from public history (no auth) ──
    # Bank is in tenths of £m at history.current[].bank.
    # Free transfers are NOT exposed by the public /entry/{id}/history/
    # endpoint, so we derive a conservative FLOOR from this gameweek's
    # transfers (1 free per GW, max 2 rollover). This never overstates the
    # true value but can understate banked free transfers — treat as a lower
    # bound, never as authoritative (mirrored in src/index.ts).
    bank = None
    free_transfers = None
    try:
        history = _get(f"{FPL_API_BASE}/entry/{entry_id}/history/")
        current = history.get("current") if isinstance(history, dict) else history
        current = current if isinstance(current, list) else []
        latest = current[-1] if current else None
        if isinstance(latest, dict):
            bank_value = latest.get("bank", 0) or 0
            bank = float(bank_value) / 10.0
            event_transfers = int(latest.get("event_transfers", 0) or 0)
            free_transfers = max(0, min(2, 1 - event_transfers))
    except Exception:
        # Non-fatal fetch failure; bank/free_transfers stay None and raise below.
        pass

    if bank is None:
        raise RuntimeError(
            f"Cannot resolve bank for entry {entry_id}: entry history unavailable "
            "(no authentication cookies on the public path)"
        )

    # ── Resolve picks to Player objects ──
    picked_ids = {p["element"] for p in picks}
    player_map = {p.id: p for p in players}
    actual_squad = [player_map[pid] for pid in picked_ids if pid in player_map]

    # ── Apply pending transfers for the target gameweek (fallback path) ──
    # Picks already reflect every transfer up to and including picks_gw.
    # Only on the fallback path (picks_gw < gameweek) do we need to apply
    # transfers made between picks_gw and the target gameweek.
    pending_applied = 0
    if picks_gw != gameweek:
        try:
            pending = _transfers_for_gameweek(entry_id, gameweek)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Pending transfers for GW %s unavailable (%s) — skipping transfer replay",
                gameweek,
                exc,
            )
            pending = []
        for t in pending:
            out_id = t.get("element_out")
            in_id = t.get("element_in")
            applied = False
            if out_id and out_id in picked_ids:
                picked_ids.discard(out_id)
                actual_squad = [p for p in actual_squad if p.id != out_id]
                applied = True
            if in_id and in_id in player_map and in_id not in picked_ids:
                picked_ids.add(in_id)
                actual_squad.append(player_map[in_id])
                applied = True
            if applied:
                pending_applied += 1

    # Pending transfers already replayed consume free transfers 1-for-1, so a
    # manager who already made a pre-deadline move isn't advised a "free"
    # transfer that will actually cost −4.
    if free_transfers is not None:
        free_transfers = max(0, free_transfers - pending_applied)

    if len(actual_squad) != 15:
        msg = (
            f"Resolved squad has {len(actual_squad)} players, "
            f"expected 15 (from {len(picked_ids)} picks)"
        )
        raise RuntimeError(msg)
    return actual_squad, picks_gw, bank, free_transfers
