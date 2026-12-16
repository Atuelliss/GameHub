"""Quick near-even games change prestige less per round, win or lose, so they can't be repeated for a fast climb.

Run from the workspace root:  .venv/Scripts/python.exe -m pytest highrollerclub/tests -q
"""

import asyncio
from types import SimpleNamespace

import pytest

from highrollerclub.commands.admin_commands import _Page15FairPlay, _WizardState
from highrollerclub.commands.helper_functions import record_loss, record_win
from highrollerclub.common.constants import PRESTIGE_SCALE
from highrollerclub.common.models import GuildSettings

# Best chances to win and lose a round at default settings (blackjack's missing part is pushes).
BEST_PLAY = {
    "war": (0.503, 0.497),
    "roulette": (18 / 38, 20 / 38),
    "blackjack": (0.436, 0.480),
    "videopoker": (0.471, 0.529),
    "allin": (0.45, 0.55),
}


@pytest.mark.parametrize("slug", BEST_PLAY)
def test_scaled_win_loss_and_average(slug):
    conf = GuildSettings()
    user = conf.get_user(1)
    user.prestige_points = 10.0
    scale = PRESTIGE_SCALE[slug]
    record_win(conf, user, slug, 200, 100)
    assert user.prestige_points == pytest.approx(10.0 + scale)
    record_loss(conf, user, slug, 100)
    assert user.prestige_points == pytest.approx(10.0 + scale * 0.25)
    win, loss = BEST_PLAY[slug]
    assert scale * (win * conf.prestige_win_points - loss * conf.prestige_loss_points) < 0.04


def test_wizard_shows_and_saves_the_holdem_cap():
    async def run():
        conf = GuildSettings()
        state = _WizardState(conf)
        page = _Page15FairPlay(SimpleNamespace(author=SimpleNamespace(id=1)), state, None)
        assert "Hold'em Daily Hands (20)" in [getattr(b, "label", None) for b in page.children]

        class Modal:
            value = "35"

            def __init__(self, *args, **kwargs):
                pass

            async def wait(self):
                return False

        async def ok(*args, **kwargs):
            pass

        import highrollerclub.commands.admin_commands as admin
        original = admin._SingleInputModal, admin.safe_edit_original_response
        admin._SingleInputModal, admin.safe_edit_original_response = Modal, ok
        try:
            await page._edit_holdem_cap(SimpleNamespace(response=SimpleNamespace(send_modal=ok)))
        finally:
            admin._SingleInputModal, admin.safe_edit_original_response = original
        state.apply(conf)
        assert conf.holdem_daily_ranked_hands == 35 and conf.pvp_daily_ranked_hands == 5
        assert "35 per player" in "".join(f.value for f in page._build_embed().fields)

    asyncio.run(run())
