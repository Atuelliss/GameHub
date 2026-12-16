"""Fair play: limits and evidence for player-vs-player games (Club Poker, Texas Hold'em).

Two players can trade wins on purpose: one throws hands so the other gains prestige,
titles and leaderboard places. Two defences live here.

1. Daily caps (always on). Club Poker hands between the same two players count toward
   progress only up to GuildSettings.pvp_daily_ranked_hands a day (UTC). Later hands
   still play for real money but are recorded as unranked (see record_win). Texas
   Hold'em hands count only with 3+ players, and only the first
   GuildSettings.holdem_daily_ranked_hands a day for each player. That cap is per
   player, not per pair, so bringing more friends to fold to one player doesn't raise it.

2. Monitoring (GuildSettings.fairplay_enabled). For every pair of players who decide
   a hand between them, a PairRecord keeps:
     - won:          chips each has won from the other,
     - better_folds: folds made while holding the better hand. Club Poker knows both
                     final hands at every betting-round fold; Hold'em knows them on
                     the river, when the board is complete,
     - timeouts:     Club Poker hands lost by letting the clock fold them.
   flag_reasons() turns a record into the reasons it looks staged. A new reason is
   reported to the admins once; `hrcset suspicious` lists every flagged pair.

Flags are for an admin to look at, never automatic punishment: beginners fold good
hands and lucky players win streaks, so the thresholds only point at what's worth a look.

No Discord code here: the cog's FairPlayMonitor (tasks/fair_play.py) posts the alerts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Sequence

from ..games.holdem import best_hand
from .models import GuildSettings, PairRecord, User

# Thresholds. Each one is per pair and per player (a one-way pattern).
BETTER_FOLDS_FLAG = 3          # folds with the better hand to the same opponent
TIMEOUTS_FLAG = 3              # Club Poker hands lost to the same opponent by running out the clock
FLOW_MIN_HANDS = 15            # hands between them before the money flow is judged
FLOW_SHARE_FLAG = 0.85         # share of the chips that moved between them going one way

DAILY_CAP_RANGE: tuple[int, int] = (0, 50)  # admin range for pvp_daily_ranked_hands
HOLDEM_DAILY_CAP_RANGE: tuple[int, int] = (0, 200)  # admin range for holdem_daily_ranked_hands

REASON_LABELS: dict[str, str] = {
    "better_folds": "folds while holding the better hand",
    "timeouts": "hands lost by running out the clock",
    "one_way": "money flowing one way",
}


def pair_key(a: int, b: int) -> str:
    low, high = sorted((a, b))
    return f"{low}:{high}"


def pair_ids(key: str) -> tuple[int, int]:
    low, high = key.split(":")
    return int(low), int(high)


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def get_pair(conf: GuildSettings, a: int, b: int) -> PairRecord:
    return conf.pvp_pairs.setdefault(pair_key(a, b), PairRecord())


# ---------------------------------------------------------------------------
# The daily caps (Club Poker per pair, Texas Hold'em per player)
# ---------------------------------------------------------------------------

def take_ranked_slot(conf: GuildSettings, a: int, b: int, today: str | None = None) -> bool:
    """Use one of today's counted hands for this pair. False once the cap is reached."""
    pair = get_pair(conf, a, b)
    today = today or _today()
    if pair.day != today:
        pair.day = today
        pair.day_ranked = 0
    if pair.day_ranked >= conf.pvp_daily_ranked_hands:
        return False
    pair.day_ranked += 1
    return True


def holdem_slots_left(conf: GuildSettings, user: User, today: str | None = None) -> int:
    """How many more Hold'em hands count toward this player's progress today."""
    today = today or _today()
    if user.holdem_day != today:
        user.holdem_day = today
        user.holdem_day_ranked = 0
    return max(0, conf.holdem_daily_ranked_hands - user.holdem_day_ranked)


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------

@dataclass
class HandEvidence:
    """What one hand showed about one pair: loser gave `amount` to winner."""
    winner: int
    loser: int
    amount: int = 0
    better_fold: bool = False   # the loser folded the better hand
    timeout: bool = False       # the loser lost by running out the clock


def record_evidence(conf: GuildSettings, game_slug: str, evidence: Iterable[HandEvidence]) -> list[str]:
    """Add one hand's evidence (monitoring must be on; callers check). Returns the
    pair keys whose flag reasons grew and haven't been reported yet."""
    now = datetime.now(timezone.utc).isoformat()
    touched: list[str] = []
    for ev in evidence:
        if ev.winner == ev.loser:
            continue
        key = pair_key(ev.winner, ev.loser)
        pair = conf.pvp_pairs.setdefault(key, PairRecord())
        pair.hands[game_slug] = pair.hands.get(game_slug, 0) + 1
        pair.won[ev.winner] = pair.won.get(ev.winner, 0) + max(0, ev.amount)
        if ev.better_fold:
            pair.better_folds[ev.loser] = pair.better_folds.get(ev.loser, 0) + 1
        if ev.timeout:
            pair.timeouts[ev.loser] = pair.timeouts.get(ev.loser, 0) + 1
        pair.last_seen = now
        if key not in touched:
            touched.append(key)
    return [k for k in touched if new_reasons(conf.pvp_pairs[k])]


def flag_reasons(pair: PairRecord) -> list[str]:
    """Why this pair looks staged (REASON_LABELS keys), or [] if it doesn't."""
    reasons: list[str] = []
    if any(n >= BETTER_FOLDS_FLAG for n in pair.better_folds.values()):
        reasons.append("better_folds")
    if any(n >= TIMEOUTS_FLAG for n in pair.timeouts.values()):
        reasons.append("timeouts")
    total = sum(pair.won.values())
    if sum(pair.hands.values()) >= FLOW_MIN_HANDS and total > 0 and max(pair.won.values()) / total >= FLOW_SHARE_FLAG:
        reasons.append("one_way")
    return reasons


def new_reasons(pair: PairRecord) -> list[str]:
    return [r for r in flag_reasons(pair) if r not in pair.alerted]


def flagged_pairs(conf: GuildSettings) -> list[tuple[str, PairRecord, list[str]]]:
    """Every flagged pair, most evidence first."""
    out = [(k, p, flag_reasons(p)) for k, p in conf.pvp_pairs.items()]
    out = [row for row in out if row[2]]
    out.sort(key=lambda row: (len(row[2]), sum(row[1].better_folds.values()), sum(row[1].hands.values())), reverse=True)
    return out


def money_flow(pair: PairRecord) -> tuple[int | None, int, float]:
    """(player the money went to, net amount, share of all chips moved that went to them)."""
    if not pair.won:
        return None, 0, 0.0
    top = max(pair.won, key=lambda uid: pair.won[uid])
    total = sum(pair.won.values())
    rest = total - pair.won[top]
    return top, pair.won[top] - rest, (pair.won[top] / total if total else 0.0)


def forget_player(conf: GuildSettings, user_id: int) -> bool:
    """Drop every pair record that includes this player (data deletion requests)."""
    keys = [k for k in conf.pvp_pairs if user_id in pair_ids(k)]
    for k in keys:
        del conf.pvp_pairs[k]
    return bool(keys)


# ---------------------------------------------------------------------------
# Texas Hold'em: who gave chips to whom, and river folds with the better hand
# ---------------------------------------------------------------------------

def holdem_evidence(
    net: dict[int, int],
    history: Sequence[tuple[str, int, str, int, int]],
    holes: dict[int, list],
    board: list,
) -> list[HandEvidence]:
    """Evidence from one finished Hold'em hand.

    Chips: each loser's loss is split across the winners in proportion to what
    they won. River folds: a player who folded on the river while holding a hand
    better than every hand still in at that moment folded the better hand; that
    counts against them toward every winner of the hand.
    """
    winners = {uid: n for uid, n in net.items() if n > 0}
    losers = {uid: -n for uid, n in net.items() if n < 0}
    won_total = sum(winners.values())
    evidence: dict[tuple[int, int], HandEvidence] = {}
    for loser, lost in losers.items():
        for winner, gain in winners.items():
            evidence[(winner, loser)] = HandEvidence(winner, loser, lost * gain // won_total if won_total else 0)

    if len(board) == 5:
        folded: set[int] = set()
        for street, uid, action, _added, _bet in history:
            if action != "fold":
                continue
            if street == "river" and uid in holes and uid not in winners:
                still_in = [p for p in holes if p != uid and p not in folded]
                mine = best_hand(list(holes[uid]) + list(board)).key
                if still_in and all(mine > best_hand(list(holes[p]) + list(board)).key for p in still_in):
                    for winner in winners:
                        ev = evidence.setdefault((winner, uid), HandEvidence(winner, uid))
                        ev.better_fold = True
            folded.add(uid)
    return list(evidence.values())
