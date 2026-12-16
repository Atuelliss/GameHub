"""Video Poker: the paytable keeps a house edge, and a pair of Jacks or better is a push.

Run from the workspace root:  .venv/Scripts/python.exe -m pytest highrollerclub/tests -q
"""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import highrollerclub.views.poker_view as poker_view
from highrollerclub.commands.helper_functions import prestige_loss
from highrollerclub.common.constants import PRESTIGE_SCALE, VIDEO_POKER_WIN_PRESTIGE_SCALE
from highrollerclub.common.models import GuildSettings, User
from highrollerclub.games.poker import VP_PAYTABLE, Card, calculate_vp_payout
from highrollerclub.tests.test_holdem_tables import GUILD, FakeCog, member

# How often each final hand comes up with perfect 9/6 Jacks or Better play (the rest lose).
PERFECT_PLAY = {
    "royal_flush":     0.00002476,
    "straight_flush":  0.00010931,
    "four_of_a_kind":  0.00236255,
    "full_house":      0.01151221,
    "flush":           0.01101451,
    "straight":        0.01122937,
    "three_of_a_kind": 0.07444870,
    "two_pair":        0.12927890,
    "jacks_or_better": 0.21458503,
}

HANDS = {
    "jacks_or_better": [Card(11, "♠"), Card(11, "♥"), Card(2, "♦"), Card(5, "♣"), Card(9, "♠")],
    "two_pair":        [Card(11, "♠"), Card(11, "♥"), Card(2, "♦"), Card(2, "♣"), Card(9, "♠")],
    "nothing":         [Card(10, "♠"), Card(10, "♥"), Card(2, "♦"), Card(5, "♣"), Card(9, "♠")],
}


def test_average_return_is_below_100_percent():
    """Total returned per chip bet, stake included. Above 1.0 the game hands out free money."""
    average = sum(chance * calculate_vp_payout(1, hand) for hand, chance in PERFECT_PLAY.items())
    assert average < 1.0
    assert average == pytest.approx(0.9954, abs=0.0005)  # standard 9/6


def play(monkeypatch, hand_rank, bet=100, streak=False):
    """Play one hand that holds every card. Returns the user, the chips gained and the result text."""
    shown = []

    async def capture(interaction, *, embed, view):
        shown.append(embed)

    async def not_expired(view, interaction):
        return False

    monkeypatch.setattr(poker_view, "safe_edit_original_response", capture)
    monkeypatch.setattr(poker_view, "session_expired", not_expired)

    async def run():
        cog = FakeCog()
        conf = cog.db.get_conf(GUILD)
        user = conf.get_user(1)
        user.chip_balance, user.prestige_points, user.current_win_streak = 1000, 10.0, 2
        if streak:
            user.lucky_streak_expiry = datetime.now(timezone.utc) + timedelta(hours=1)
        view = poker_view.VideoPokerView(SimpleNamespace(user=member(1), message=None), conf, user, cog)
        await view._start_deal_phase(SimpleNamespace(), bet)
        assert user.chip_balance == 1000 - bet
        view._hand, view._held = list(HANDS[hand_rank]), [True] * 5
        await view._resolve(SimpleNamespace())
        return user

    user = asyncio.run(run())
    return user, user.chip_balance - 1000, shown[-1].description


@pytest.mark.parametrize("streak", [False, True])
def test_jacks_or_better_is_a_push(monkeypatch, streak):
    user, gained, text = play(monkeypatch, "jacks_or_better", streak=streak)
    assert gained == 0
    assert (user.total_wins, user.total_losses, user.total_wagered) == (0, 0, 0)
    assert user.prestige_points == 10.0 and user.current_win_streak == 2
    assert (user.lucky_streak_expiry is not None) == streak  # kept, not cancelled
    assert "Push" in text and "lost" not in text


def test_two_pair_wins_one_bet(monkeypatch):
    user, gained, text = play(monkeypatch, "two_pair")
    assert gained == 100
    assert (user.total_wins, user.total_payout_earned) == (1, 100)
    assert user.prestige_points == pytest.approx(10.7) and "+100 profit" in text


def test_low_pair_loses_the_bet(monkeypatch):
    user, gained, _ = play(monkeypatch, "nothing", streak=True)
    assert gained == -100
    assert user.total_losses == 1 and user.lucky_streak_expiry is None
    assert user.prestige_points == pytest.approx(9.7)


@pytest.mark.parametrize("rank, average", [(1, 0.004), (2, -0.004), (3, -0.012), (4, -0.020)])
def test_prestige_is_about_break_even(rank, average):
    """Average prestige per hand with perfect play: no farming, and no steep drain."""
    conf = GuildSettings()
    push = PERFECT_PLAY["jacks_or_better"]
    win = sum(PERFECT_PLAY.values()) - push
    gain = conf.prestige_win_points * PRESTIGE_SCALE["videopoker"] * VIDEO_POKER_WIN_PRESTIGE_SCALE
    loss = prestige_loss(conf, User(rank=rank), "videopoker")
    assert win * gain - (1 - win - push) * loss == pytest.approx(average, abs=0.001)


def test_shown_paytable_matches_payouts():
    for slug, name in poker_view._PAYTABLE_NAMES:
        assert f"`{VP_PAYTABLE[slug]:>3}x`  {name}" in poker_view._PAYTABLE_TEXT
    assert {slug for slug, _ in poker_view._PAYTABLE_NAMES} == set(VP_PAYTABLE) - {"nothing"}
