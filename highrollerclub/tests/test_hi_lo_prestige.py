"""Hi-Lo prestige by rounds survived: short cash-outs leave prestige alone, longer ones pay more, losses still cost.

Run from the workspace root:  .venv/Scripts/python.exe -m pytest highrollerclub/tests -q
"""

import asyncio
from types import SimpleNamespace

import pytest

from highrollerclub.games.hi_lo import Card, Deck
from highrollerclub.tests.test_holdem_tables import GUILD, FakeCog, member
from highrollerclub.views.hi_lo_view import HiLoView


async def mid_hand(rounds):
    """A view in the middle of a 100-chip hand with this many correct guesses."""
    cog = FakeCog()
    conf = cog.db.get_conf(GUILD)
    user = conf.get_user(1)
    user.prestige_points = 10.0
    view = HiLoView(SimpleNamespace(user=member(1), message=None), conf, user, cog)
    view._last_bet, view._chain_depth, view._multiplier, view._in_hand = 100, rounds, 2.0, True
    view._deck, view._current_card = Deck(), Card(8, "♠")
    shown = []

    async def capture(interaction, *, embed, view):
        shown.append(embed)

    view._edit_game_message = capture
    return view, conf, user, shown


@pytest.mark.parametrize("rounds, scale", [(1, 0), (2, 0), (3, 0), (4, 1.5), (5, 2.25), (6, 3), (12, 3)])
def test_cash_out_prestige_follows_rounds(rounds, scale):
    async def run():
        view, conf, user, shown = await mid_hand(rounds)
        conf.prestige_win_points = 2.0  # the admin setting still scales it
        chips = user.chip_balance
        await view._resolve_cashout(SimpleNamespace())
        assert user.prestige_points == 10.0 + 2.0 * scale
        assert user.chip_balance == chips + 200  # the payout doesn't depend on rounds
        assert user.game_win_counts["hilo"] == 1
        expected = f"Prestige: **+{2.0 * scale:g}**" if scale else "Prestige: no change"
        assert expected in shown[-1].description

    asyncio.run(run())


def test_loss_still_costs_full_prestige():
    async def run():
        view, conf, user, _ = await mid_hand(5)
        await view._resolve_loss(SimpleNamespace(), Card(8, "♠"), Card(3, "♠"), "higher", False)
        assert user.prestige_points == 10.0 - conf.prestige_loss_points

    asyncio.run(run())


def test_guess_screen_and_rules_show_prestige():
    async def run():
        view, _, _, _ = await mid_hand(4)
        embed = view._build_guess_embed(Card(5, "♠"), Card(8, "♠"), "higher", True)
        assert "**+1.5** prestige" in embed.description
        sent = []

        async def send_message(*, embed, ephemeral):
            sent.append(embed)

        await view._show_info(SimpleNamespace(response=SimpleNamespace(send_message=send_message)))
        rules = next(f.value for f in sent[0].fields if f.name == "Prestige")
        assert "fewer than **4**" in rules and "**6+** correct guesses: **+3**" in rules

    asyncio.run(run())
