"""Double prestige by rolls survived: a one-roll cash-out leaves prestige alone, longer runs pay more, busts still cost.

Run from the workspace root:  .venv/Scripts/python.exe -m pytest highrollerclub/tests -q
"""

import asyncio
from types import SimpleNamespace

import pytest

import highrollerclub.views.double_view as double_view
from highrollerclub.common.constants import CONFIGURABLE_RNG, PRESTIGE_BY_ROUNDS
from highrollerclub.common.models import GuildSettings
from highrollerclub.games.double import calculate_pot
from highrollerclub.tests.test_holdem_tables import GUILD, FakeCog, member


@pytest.fixture
def shown(monkeypatch):
    embeds = []

    async def capture(interaction, *, embed, view):
        embeds.append(embed)

    monkeypatch.setattr(double_view, "safe_edit_original_response", capture)
    return embeds


def mid_hand(rolls):
    """A view in the middle of a 100-chip hand with this many successful rolls. Call inside a running loop."""
    cog = FakeCog()
    conf = cog.db.get_conf(GUILD)
    user = conf.get_user(1)
    user.prestige_points = 10.0
    view = double_view.DoubleView(SimpleNamespace(user=member(1), message=None), conf, user, cog)
    view._last_bet = view._bet = 100
    view._depth, view._pot, view._in_hand = rolls, calculate_pot(100, rolls), True
    return view, conf, user


@pytest.mark.parametrize("rolls, scale", [(1, 0), (2, 2.5), (3, 5), (4, 7.5), (9, 7.5)])
def test_cash_out_prestige_follows_rolls(shown, rolls, scale):
    async def run():
        view, conf, user = mid_hand(rolls)
        conf.prestige_win_points = 2.0  # the admin setting still scales it
        chips = user.chip_balance
        await view._resolve_cashout(SimpleNamespace())
        assert user.prestige_points == 10.0 + 2.0 * scale
        assert user.chip_balance == chips + calculate_pot(100, rolls)
        expected = f"Prestige: **+{2.0 * scale:g}**" if scale else "Prestige: no change"
        assert expected in shown[-1].description

    asyncio.run(run())


def test_bust_still_costs_full_prestige(shown):
    async def run():
        view, conf, user = mid_hand(3)
        await view._resolve_loss(SimpleNamespace())
        assert user.prestige_points == 10.0 - conf.prestige_loss_points

    asyncio.run(run())


def test_active_screen_and_rules_show_prestige():
    async def run():
        view, _, _ = mid_hand(1)
        text = view._build_active_embed().description
        assert "**+0** prestige" in text and "**+2.5** prestige" in text
        sent = []

        async def send_message(*, embed, ephemeral):
            sent.append(embed)

        await view._show_info(SimpleNamespace(response=SimpleNamespace(send_message=send_message)))
        rules = next(f.value for f in sent[0].fields if f.name == "Prestige")
        assert "fewer than **2**" in rules and "**4+** successful rolls: **+7.5**" in rules

    asyncio.run(run())


def test_no_cash_out_target_is_worth_farming():
    """Even at the highest admin win chance, the best roll to stop at gains almost nothing per hand."""
    conf = GuildSettings()
    p = CONFIGURABLE_RNG["double"]["win_chance"]["max"]
    for rolls, scale in PRESTIGE_BY_ROUNDS["double"].items():
        average = p**rolls * scale * conf.prestige_win_points - (1 - p**rolls) * conf.prestige_loss_points
        assert average < 0.05
