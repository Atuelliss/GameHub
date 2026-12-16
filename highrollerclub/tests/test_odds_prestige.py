"""Big Six and Keno prestige follows the odds: longer shots earn more, and no bet is worth farming or a steep drain.

Run from the workspace root:  .venv/Scripts/python.exe -m pytest highrollerclub/tests -q
"""

import asyncio
from math import comb
from types import SimpleNamespace

import pytest

import highrollerclub.views.big_6_wheel_view as big6_view
import highrollerclub.views.keno_view as keno_view
from highrollerclub.commands.helper_functions import odds_prestige_win, prestige_loss
from highrollerclub.common.constants import BIG6_HOUSE_SEGMENT_OPTIONS, BIG6_PAYOUTS
from highrollerclub.common.models import GuildSettings, User
from highrollerclub.games.big_6_wheel import PLAYER_SEGMENTS, win_probability
from highrollerclub.games.keno import DRAW_COUNT, KENO_PAYTABLE, POOL_SIZE
from highrollerclub.tests.test_holdem_tables import GUILD, FakeCog, member


def average(slug, wins, rank):
    """Average prestige a round for a bet with these (chance, profit multiple) wins."""
    conf = GuildSettings()
    lose = 1 - sum(chance for chance, _ in wins)
    return (sum(chance * odds_prestige_win(conf, slug, multiple) for chance, multiple in wins)
            - lose * prestige_loss(conf, User(rank=rank), slug))


def keno_wins(spots):
    return [
        (comb(DRAW_COUNT, hits) * comb(POOL_SIZE - DRAW_COUNT, spots - hits) / comb(POOL_SIZE, spots), mult - 1)
        for hits, mult in KENO_PAYTABLE[spots].items()
    ]


@pytest.mark.parametrize("rank", [1, 2, 3, 4])
def test_no_bet_is_worth_farming_or_a_steep_drain(rank):
    for house in BIG6_HOUSE_SEGMENT_OPTIONS:
        for seg in PLAYER_SEGMENTS:
            assert -0.20 < average("big6", [(win_probability(seg, house), BIG6_PAYOUTS[seg])], rank) < 0.035
    for spots in KENO_PAYTABLE:
        assert -0.20 < average("keno", keno_wins(spots), rank) < 0.035


@pytest.fixture
def shown(monkeypatch):
    embeds = []

    async def capture(interaction, *, embed, view):
        embeds.append(embed)

    async def not_expired(view, interaction):
        return False

    for module in (big6_view, keno_view):
        monkeypatch.setattr(module, "safe_edit_original_response", capture)
        monkeypatch.setattr(module, "session_expired", not_expired)
    return embeds


def open_game(view_class, prestige=10.0):
    cog = FakeCog()
    conf = cog.db.get_conf(GUILD)
    user = conf.get_user(1)
    user.chip_balance, user.prestige_points = 1000, prestige
    return view_class(SimpleNamespace(user=member(1), message=None), conf, user, cog), user


@pytest.mark.parametrize("bet_on, lands, change, text", [
    ("$1", "$1", 0.3, "**+0.3**"),
    ("$5", "$5", 1.5, "**+1.5**"),
    ("$10", "$10", 3.0, "**+3**"),
    ("jackpot", "jackpot", 4.0, "**+4**"),
    ("$1", "house", -0.225, "**-0.2"),
])
def test_big6_prestige(monkeypatch, shown, bet_on, lands, change, text):
    async def run():
        view, user = open_game(big6_view.Big6WheelView)
        view._last_bet, view._last_segment = 50, bet_on
        monkeypatch.setattr(big6_view, "spin_wheel", lambda wheel: lands)
        await view._resolve(SimpleNamespace())
        assert user.prestige_points == pytest.approx(10.0 + change)
        assert f"Prestige: {text}" in shown[-1].description

    asyncio.run(run())


@pytest.mark.parametrize("spots, hits, change, text", [
    (1, 1, 0.78, "Prestige: **+0.78**"),
    (4, 2, 0.0, "Prestige: no change"),   # a 1x payout only returns the bet
    (4, 3, 1.8, "Prestige: **+1.8**"),
    (10, 10, 4.0, "Prestige: **+4**"),
    (4, 0, -0.225, "Prestige: **-0.2"),
])
def test_keno_prestige(monkeypatch, shown, spots, hits, change, text):
    async def run():
        view, user = open_game(keno_view.KenoView)
        drawn = frozenset([*range(1, hits + 1), *range(50, 70 - hits)])
        monkeypatch.setattr(keno_view, "draw_numbers", lambda: drawn)
        await view._resolve(SimpleNamespace(), 50, list(range(1, spots + 1)))
        assert user.prestige_points == pytest.approx(10.0 + change)
        assert text in shown[-1].description

    asyncio.run(run())


def test_a_loss_at_zero_prestige_shows_no_change(monkeypatch, shown):
    async def run():
        view, user = open_game(big6_view.Big6WheelView, prestige=0.0)
        view._last_bet, view._last_segment = 50, "$1"
        monkeypatch.setattr(big6_view, "spin_wheel", lambda wheel: "house")
        await view._resolve(SimpleNamespace())
        assert user.prestige_points == 0 and "Prestige: no change" in shown[-1].description

    asyncio.run(run())


def test_how_to_play_shows_prestige():
    async def rules(view_class):
        view, _ = open_game(view_class)
        sent = []

        async def send_message(*, embed, ephemeral):
            sent.append(embed)

        await view._show_info(SimpleNamespace(response=SimpleNamespace(send_message=send_message)))
        assert all(len(field.value) <= 1024 for field in sent[0].fields)  # Discord's limit
        return next(field.value for field in sent[0].fields if field.name == "Prestige")

    async def run():
        big6 = await rules(big6_view.Big6WheelView)
        assert "$5 **+1.5**" in big6 and "Jackpot **+4**" in big6
        keno = await rules(keno_view.KenoView)
        assert "up to **+4**" in keno and "3.6x **+0.78**" in keno
        print(big6, keno, sep="\n---\n")

    asyncio.run(run())
