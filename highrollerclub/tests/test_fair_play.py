"""Fair play: the daily counted-hands cap, evidence and flags, Hold'em river folds,
Club Poker holds (refunds after a restart or unload), and a Club Poker hand end to end.

Run from the workspace root:  .venv/Scripts/python.exe -m pytest highrollerclub/tests -q
"""

import asyncio
from types import SimpleNamespace

from highrollerclub.commands.helper_functions import ranked_stat
from highrollerclub.common import fair_play as fp
from highrollerclub.common.fair_play import HandEvidence
from highrollerclub.common.models import GuildSettings
from highrollerclub.games.poker import SUITS, Card
from highrollerclub.tasks.club_poker_holds import ClubPokerHoldKeeper
from highrollerclub.views.club_poker_view import _ClubPokerSession

S, H, D, C = SUITS


# ---------------------------------------------------------------------------
# The daily cap
# ---------------------------------------------------------------------------

def test_daily_cap_counts_per_pair_and_resets_each_day():
    conf = GuildSettings()
    conf.pvp_daily_ranked_hands = 2
    assert fp.take_ranked_slot(conf, 1, 2, "2026-12-15")
    assert fp.take_ranked_slot(conf, 2, 1, "2026-12-15")       # same pair either way round
    assert not fp.take_ranked_slot(conf, 1, 2, "2026-12-15")
    assert fp.take_ranked_slot(conf, 1, 3, "2026-12-15")        # a different opponent has its own count
    assert fp.take_ranked_slot(conf, 1, 2, "2026-12-16")        # a new day
    conf.pvp_daily_ranked_hands = 0
    assert not fp.take_ranked_slot(conf, 4, 5, "2026-12-16")    # 0 = Club Poker never counts


# ---------------------------------------------------------------------------
# Evidence and flags
# ---------------------------------------------------------------------------

def test_better_folds_flag_once_then_only_new_reasons():
    conf = GuildSettings()
    for i in range(fp.BETTER_FOLDS_FLAG):
        flagged = fp.record_evidence(conf, "clubpoker", [HandEvidence(1, 2, 100, better_fold=True)])
        assert flagged == ([] if i < fp.BETTER_FOLDS_FLAG - 1 else ["1:2"])
    pair = conf.pvp_pairs["1:2"]
    assert pair.better_folds == {2: 3} and pair.won == {1: 300} and pair.hands == {"clubpoker": 3}
    pair.alerted.append("better_folds")                          # what fp_report does after posting
    assert fp.record_evidence(conf, "clubpoker", [HandEvidence(1, 2, 100, better_fold=True)]) == []


def test_timeouts_flag():
    conf = GuildSettings()
    for _ in range(fp.TIMEOUTS_FLAG):
        fp.record_evidence(conf, "clubpoker", [HandEvidence(1, 2, 100, timeout=True)])
    assert fp.flag_reasons(conf.pvp_pairs["1:2"]) == ["timeouts"]


def test_one_way_money_needs_enough_hands():
    conf = GuildSettings()
    for _ in range(fp.FLOW_MIN_HANDS - 1):
        fp.record_evidence(conf, "clubpoker", [HandEvidence(1, 2, 100)])
    assert fp.flag_reasons(conf.pvp_pairs["1:2"]) == []           # too few hands to judge
    fp.record_evidence(conf, "clubpoker", [HandEvidence(1, 2, 100)])
    assert fp.flag_reasons(conf.pvp_pairs["1:2"]) == ["one_way"]
    top, net, share = fp.money_flow(conf.pvp_pairs["1:2"])
    assert (top, net, share) == (1, 1500, 1.0)


def test_even_rivalry_isnt_flagged():
    conf = GuildSettings()
    for i in range(40):
        winner, loser = (1, 2) if i % 2 else (2, 1)
        fp.record_evidence(conf, "clubpoker", [HandEvidence(winner, loser, 100)])
    assert fp.flagged_pairs(conf) == []


def test_forget_player_drops_their_pairs():
    conf = GuildSettings()
    fp.record_evidence(conf, "clubpoker", [HandEvidence(1, 2, 100), HandEvidence(3, 4, 100)])
    assert fp.forget_player(conf, 2)
    assert list(conf.pvp_pairs) == ["3:4"]


# ---------------------------------------------------------------------------
# Texas Hold'em
# ---------------------------------------------------------------------------

BOARD = [Card(2, S), Card(7, H), Card(9, D), Card(12, C), Card(13, S)]


def test_holdem_chips_split_across_winners():
    ev = fp.holdem_evidence({1: 300, 2: 100, 3: -400}, [], {}, [])
    by_pair = {(e.winner, e.loser): e.amount for e in ev}
    assert by_pair == {(1, 3): 300, (2, 3): 100}


def test_holdem_river_fold_with_the_best_hand():
    holes = {1: [Card(3, H), Card(4, D)],          # nothing
             2: [Card(1, S), Card(1, H)]}          # pair of aces: the best hand
    history = [("river", 1, "raise", 500, 500), ("river", 2, "fold", 0, 0)]
    ev = fp.holdem_evidence({1: 200, 2: -200}, history, holes, BOARD)
    assert len(ev) == 1 and ev[0].winner == 1 and ev[0].loser == 2 and ev[0].better_fold


def test_holdem_fold_with_the_worse_hand_or_before_the_river_isnt_counted():
    holes = {1: [Card(1, S), Card(1, H)], 2: [Card(3, H), Card(4, D)]}
    worse = fp.holdem_evidence({1: 200, 2: -200}, [("river", 2, "fold", 0, 0)], holes, BOARD)
    assert not worse[0].better_fold
    holes = {1: [Card(3, H), Card(4, D)], 2: [Card(1, S), Card(1, H)]}
    early = fp.holdem_evidence({1: 200, 2: -200}, [("turn", 2, "fold", 0, 0)], holes, BOARD[:4])
    assert not early[0].better_fold


def test_holdem_river_fold_must_beat_everyone_still_in():
    holes = {1: [Card(3, H), Card(4, D)],            # nothing
             2: [Card(13, H), Card(13, D)],          # three kings: still in, best
             3: [Card(1, S), Card(1, H)]}            # aces: beats 1 but not 2
    history = [("river", 3, "fold", 0, 0), ("river", 1, "fold", 0, 0)]
    ev = fp.holdem_evidence({2: 400, 1: -200, 3: -200}, history, holes, BOARD)
    assert not any(e.better_fold for e in ev)


# ---------------------------------------------------------------------------
# Club Poker holds
# ---------------------------------------------------------------------------

class FakeCog:
    """Just enough cog for Club Poker: real hold bookkeeping, chips mode, no Discord."""

    cp_live_sessions = ClubPokerHoldKeeper.cp_live_sessions
    cp_new_hand_id = staticmethod(ClubPokerHoldKeeper.cp_new_hand_id)
    cp_hold_add = staticmethod(ClubPokerHoldKeeper.cp_hold_add)
    cp_hold_clear = staticmethod(ClubPokerHoldKeeper.cp_hold_clear)
    _cp_refund_holds = ClubPokerHoldKeeper._cp_refund_holds
    cp_shutdown = ClubPokerHoldKeeper.cp_shutdown

    def __init__(self, conf):
        self.db = SimpleNamespace(configs={1: conf})
        self.bot = SimpleNamespace(get_guild=lambda gid: None)
        self.fail_pay: set[int] = set()
        self.reported: list[str] = []

    def save(self):
        pass

    async def _hr_pay(self, guild, conf, mode, user_id, amount, label="Horse Racing"):
        if user_id in self.fail_pay:
            return None
        conf.get_user(user_id).chip_balance += amount
        return 0

    async def fp_report(self, guild, conf, keys):
        self.reported.extend(keys)


def test_hold_refund_keeps_failed_stakes_for_next_load():
    conf = GuildSettings()
    cog = FakeCog(conf)
    cog.cp_hold_add(conf, "h1", "chips", None, 1, 100)
    cog.cp_hold_add(conf, "h1", "chips", None, 2, 100)
    cog.cp_hold_add(conf, "h1", "chips", None, 2, 100)            # a bet on top of the ante
    cog.fail_pay = {2}
    assert asyncio.run(cog._cp_refund_holds(None, conf)) == 0
    assert conf.get_user(1).chip_balance == 100
    assert conf.clubpoker_holds["h1"].stakes == {2: 200}          # retried on the next load
    cog.fail_pay = set()
    assert asyncio.run(cog._cp_refund_holds(None, conf)) == 1
    assert conf.get_user(2).chip_balance == 200 and conf.clubpoker_holds == {}


# ---------------------------------------------------------------------------
# A Club Poker hand end to end (chips mode)
# ---------------------------------------------------------------------------

GUILD = SimpleNamespace(id=1, get_member=lambda uid: None)


def member(uid):
    return SimpleNamespace(id=uid, mention=f"<@{uid}>", display_name=f"P{uid}", guild=GUILD)


def start_hand(conf, cog, ante=100):
    """What accepting a challenge does: both antes taken and held, the session registered."""
    for uid in (1, 2):
        conf.get_user(uid).chip_balance -= ante
    session = _ClubPokerSession(member(1), conf.get_user(1), member(2), conf.get_user(2), conf, cog, ante, "chips")
    session.hold(1, ante, 10)
    session.hold(2, ante, 10)
    cog.cp_live_sessions().add(session)
    return session


def play_to_fold(session, winner_hand, loser_hand):
    """Challenger (1) bets, challenged (2) folds holding loser_hand."""
    async def run():
        session.challenger.hand = list(winner_hand)
        session.challenged.hand = list(loser_hand)
        session.challenger.held = [True] * 5
        session.challenged.held = [True] * 5
        await session.lock_draw(1)
        await session.lock_draw(2)
        session.challenger.hand = list(winner_hand)   # held cards aren't replaced, but be explicit
        session.challenged.hand = list(loser_hand)
        assert await session.open_bet(1) is None
        await session.fold_hand(2)
        session.stop_turn_timer()
        if session._muck_task:
            session._muck_task.cancel()
    asyncio.run(run())


NOTHING = [Card(2, S), Card(5, H), Card(8, D), Card(11, C), Card(13, S)]
ACES = [Card(1, S), Card(1, H), Card(1, D), Card(6, C), Card(9, S)]


def test_club_poker_fold_pays_records_and_clears_the_hold():
    conf = GuildSettings(payment_mode="chips")
    conf.fairplay_enabled = True
    for uid in (1, 2):
        conf.get_user(uid).chip_balance = 1000
    cog = FakeCog(conf)
    session = start_hand(conf, cog)
    play_to_fold(session, NOTHING, ACES)                          # 2 folds three aces to nothing
    assert conf.clubpoker_holds == {} and session not in cog.cp_live_sessions()
    assert conf.get_user(1).chip_balance == 1100                   # ante + bet in (200), pot of 300 back
    assert conf.get_user(2).chip_balance == 900
    pair = conf.pvp_pairs["1:2"]
    assert pair.better_folds == {2: 1} and pair.won == {1: 100} and pair.day_ranked == 1
    assert ranked_stat(conf.get_user(1), "game_win_counts", "clubpoker") == 1


def test_club_poker_hands_past_the_cap_are_unranked():
    conf = GuildSettings(payment_mode="chips")
    conf.pvp_daily_ranked_hands = 1
    for uid in (1, 2):
        conf.get_user(uid).chip_balance = 1000
    cog = FakeCog(conf)
    play_to_fold(start_hand(conf, cog), ACES, NOTHING)
    prestige = conf.get_user(1).prestige_points
    second = start_hand(conf, cog)
    play_to_fold(second, ACES, NOTHING)
    winner = conf.get_user(1)
    assert second.unranked
    assert winner.prestige_points == prestige                      # no prestige for the second hand
    assert winner.game_win_counts["clubpoker"] == 2                # the money stats still count it
    assert ranked_stat(winner, "game_win_counts", "clubpoker") == 1
    assert winner.chip_balance == 1200                             # and the money really moved (+100 a hand)
    assert conf.pvp_pairs["1:2"].hands == {}                       # monitoring off: no evidence kept


def test_unload_stops_live_hands_and_refunds_them_once():
    conf = GuildSettings(payment_mode="chips")
    for uid in (1, 2):
        conf.get_user(uid).chip_balance = 1000
    cog = FakeCog(conf)
    session = start_hand(conf, cog)

    async def run():
        session.start_turn_timer()
        await cog.cp_shutdown()
        # A late action or timer on the stopped hand pays nothing more.
        await session.resolve_hand(fold_user_id=2)
        await session.cancel_and_refund("late")

    asyncio.run(run())
    assert session._resolved and session.phase == "cancelled"
    assert conf.clubpoker_holds == {}
    assert conf.get_user(1).chip_balance == 1000 and conf.get_user(2).chip_balance == 1000
