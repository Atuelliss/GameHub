"""Club Poker: money safety for hands in progress.

A Club Poker hand lives in memory, but its antes and bets have already left the
players' balances. GuildSettings.clubpoker_holds records, per hand, what was taken
from whom and in which payment mode, so the money is never lost:

- views/club_poker_view.py adds to a hold whenever it takes an ante or a bet, and
  removes the hold when the hand is settled or cancelled, just before paying out
  (so an unload during the payout can't refund it as well).
- On unload, every live hand is stopped and its hold refunded.
- On load, any hold still there means the bot stopped mid-hand: it is refunded.
- A refund that fails with a retryable error (a bank error) keeps that stake in
  the hold for the next load. Refunds go through _hr_pay (tasks/horse_races.py).
"""

from __future__ import annotations

import asyncio
import logging
import secrets

import discord

from ..abc import CompositeMetaClass
from ..common.models import ClubPokerHold, GuildSettings

log = logging.getLogger("red.highrollerclub.clubpoker")

_RESTART_NOTICE = "🃏 **Club Poker hand cancelled.** The casino restarted, so every ante and bet was refunded."


class ClubPokerHoldKeeper(metaclass=CompositeMetaClass):
    """Cog mixin: saved holds for Club Poker hands and their refunds."""

    def cp_live_sessions(self) -> set:
        sessions = getattr(self, "_cp_sessions", None)
        if sessions is None:
            sessions = self._cp_sessions = set()
        return sessions

    @staticmethod
    def cp_new_hand_id() -> str:
        return secrets.token_hex(6)

    @staticmethod
    def cp_hold_add(conf: GuildSettings, hand_id: str, mode: str, channel_id: int | None, user_id: int, amount: int) -> None:
        hold = conf.clubpoker_holds.setdefault(hand_id, ClubPokerHold(payment_mode=mode, channel_id=channel_id))
        hold.stakes[user_id] = hold.stakes.get(user_id, 0) + int(amount)

    @staticmethod
    def cp_hold_clear(conf: GuildSettings, hand_id: str) -> None:
        conf.clubpoker_holds.pop(hand_id, None)

    async def _cp_refund_holds(self, guild: discord.Guild | None, conf: GuildSettings, notify: bool = True) -> int:
        """Refund every saved hold. Returns how many hands were refunded in full."""
        refunded = 0
        for hand_id, hold in list(conf.clubpoker_holds.items()):
            for user_id, amount in list(hold.stakes.items()):
                if await self._hr_pay(guild, conf, hold.payment_mode, user_id, amount, label="Club Poker") is None:
                    continue  # retryable: stays in the hold for the next load
                del hold.stakes[user_id]
                self.save()
            if hold.stakes:
                continue
            del conf.clubpoker_holds[hand_id]
            refunded += 1
            self.save()
            channel = guild.get_channel(hold.channel_id) if guild and hold.channel_id else None
            if notify and isinstance(channel, discord.TextChannel):
                try:
                    await asyncio.wait_for(channel.send(_RESTART_NOTICE), timeout=5)
                except (discord.HTTPException, asyncio.TimeoutError):
                    pass
        return refunded

    async def cp_recover(self) -> None:
        """On load: refund Club Poker hands cut off by a restart."""
        for guild_id, conf in self.db.configs.items():
            if conf.clubpoker_holds:
                count = await self._cp_refund_holds(self.bot.get_guild(guild_id), conf, notify=True)
                log.info("Club Poker: refunded %s interrupted hand(s) in guild %s", count, guild_id)

    async def cp_shutdown(self) -> None:
        """On unload: stop every live hand (so no timer can pay it later) and refund it."""
        for session in list(self.cp_live_sessions()):
            session.abandon()
        self.cp_live_sessions().clear()
        for guild_id, conf in self.db.configs.items():
            if conf.clubpoker_holds:
                try:
                    await self._cp_refund_holds(self.bot.get_guild(guild_id), conf)
                except Exception:
                    log.exception("Club Poker: refund on unload failed in guild %s; it will be retried on load", guild_id)
