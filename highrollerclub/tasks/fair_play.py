"""Fair play alerts: post newly flagged pairs to the admins.

The rules and the evidence live in common/fair_play.py. This mixin only turns a
flagged pair into a message in GuildSettings.fairplay_channel_id that pings the
server's casino admin roles (`[p]hrcset roles add`), or Red's admin roles if none are set.
"""

from __future__ import annotations

import logging
from datetime import datetime

import discord

from ..abc import CompositeMetaClass
from ..common import fair_play as fp
from ..common.constants import PALETTE_GOLD
from ..common.models import GuildSettings, PairRecord

log = logging.getLogger("red.highrollerclub.fairplay")

GAME_NAMES: dict[str, str] = {"clubpoker": "Club Poker", "holdem": "Texas Hold'em"}


def _name(guild: discord.Guild | None, user_id: int) -> str:
    member = guild.get_member(user_id) if guild else None
    return f"{member.mention} ({member.display_name})" if member else f"<@{user_id}>"


def describe_pair(guild: discord.Guild | None, key: str, pair: PairRecord, reasons: list[str], currency: str) -> str:
    """A few lines on one pair: who, how many hands, and the evidence behind each reason."""
    a, b = fp.pair_ids(key)
    hands = ", ".join(f"{n} {GAME_NAMES.get(g, g)}" for g, n in pair.hands.items() if n) or "no hands"
    lines = [f"{_name(guild, a)} and {_name(guild, b)}", f"Hands decided between them: {hands}"]
    for reason in reasons:
        if reason == "better_folds":
            for uid, n in pair.better_folds.items():
                if n:
                    lines.append(f"• {_name(guild, uid)} folded the better hand **{n}** time{'s' if n != 1 else ''}")
        elif reason == "timeouts":
            for uid, n in pair.timeouts.items():
                if n:
                    lines.append(f"• {_name(guild, uid)} lost **{n}** hand{'s' if n != 1 else ''} by running out the clock")
        elif reason == "one_way":
            top, net, share = fp.money_flow(pair)
            if top is not None:
                lines.append(f"• **{share:.0%}** of the chips moved went to {_name(guild, top)} (net **{net:,} {currency}**)")
    if pair.last_seen:
        lines.append(f"Last hand: <t:{int(datetime.fromisoformat(pair.last_seen).timestamp())}:R>")
    return "\n".join(lines)


class FairPlayMonitor(metaclass=CompositeMetaClass):
    """Cog mixin: alerts for pairs the fair play checks flag."""

    async def fp_report(self, guild: discord.Guild | None, conf: GuildSettings, keys: list[str]) -> None:
        """Post an alert for each pair with a reason not reported yet, then mark it reported.

        Never raises: a missing channel or permission is logged and the reasons stay
        unreported, so the next hand between them tries again.
        """
        if not keys or guild is None or not conf.fairplay_enabled:
            return
        channel = guild.get_channel(conf.fairplay_channel_id) if conf.fairplay_channel_id else None
        if not isinstance(channel, discord.TextChannel):
            log.warning("Fair play: no alert channel in guild %s; %s pair(s) not reported", guild.id, len(keys))
            return
        roles = [r for r in (guild.get_role(rid) for rid in conf.admin_roles) if r is not None]
        if not roles:
            try:
                roles = list(await self.bot.get_admin_roles(guild))
            except Exception:
                roles = []
        currency = await self.hr_currency(guild, conf.payment_mode)
        for key in keys:
            pair = conf.pvp_pairs.get(key)
            if pair is None:
                continue
            fresh = fp.new_reasons(pair)
            if not fresh:
                continue
            reasons = fp.flag_reasons(pair)
            embed = discord.Embed(
                title="🚩 Possible staged hands",
                color=PALETTE_GOLD,
                description=describe_pair(guild, key, pair, reasons, currency),
            )
            embed.add_field(
                name="New",
                value=", ".join(fp.REASON_LABELS[r] for r in fresh),
                inline=False,
            )
            embed.set_footer(text="Worth a look, not proof. See hrcset suspicious for every flagged pair.")
            content = " ".join(r.mention for r in roles) or None
            try:
                await channel.send(
                    content=content,
                    embed=embed,
                    allowed_mentions=discord.AllowedMentions(roles=list(roles), users=False, everyone=False),
                )
            except discord.HTTPException:
                log.warning("Fair play: can't post in alert channel %s of guild %s", channel.id, guild.id)
                return
            pair.alerted.extend(fresh)
        self.save()
