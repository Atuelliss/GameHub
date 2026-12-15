# 🕶️ CrimeTime

A criminal mini-game for Red-DiscordBot. Players mug NPCs and each other, steal cars, buy gear on the Black Market, form gangs, and grow their wealth in cash, gold bars and gems.

## Installation

```
[p]repo add gamehub https://github.com/Atuelliss/GameHub
[p]cog install gamehub crimetime
[p]load crimetime
```

## Setup

Every game mode starts **switched off**. An admin turns on the ones the server wants:

```
[p]ctset setmode mug on
[p]ctset setmode carjacking on
[p]ctset setmode events on
```

The modes are `mug`, `carjacking`, `robbery`, `heist` and `events`. Robbery and heist have switches but no gameplay yet.

Optional:
- `[p]ctset conversion on` lets players turn gems into server currency with `[p]ctconvert`. Set the rate with `[p]ctset conversionvalue <amount>`.
- `[p]ctset gemvalue <amount>` and `[p]ctset goldvalue <amount>` set what gems and gold bars are worth in cash.
- `[p]ctset display` shows the server's settings and stats.

Players can see every player command with `[p]crimetime`.

## How it plays

- **Mugging:** `[p]mug` robs an NPC, `[p]mug @player` robs another player. `[p]mug consider @player` compares your odds first. Wins and losses build your record.
- **Carjacking:** `[p]ctcarjack hunt` searches for cars to steal. Rarer cars are worth more.
- **Gear:** buy weapons and armor from the rotating Black Market (`[p]ctbm`) and wear them (`[p]ctinv`) to improve your odds.
- **Wealth:** keep cash, or invest it in gold bars and gems (`[p]ctinvest`) and cash out later (`[p]ctliquidate`).
- **Gangs:** create a gang for $5,000 and invite up to four members.
- **Events:** admins can start group events with `[p]ctevent`.

## Commands

### Player commands
| Command | Description |
|---|---|
| `[p]crimetime` | Overview of every player command. |
| `[p]mug [@player]` | Mug an NPC, or another player. |
| `[p]mug consider <@player>` | Compare your combat stats against a player. |
| `[p]cttarget` | Your recent mugging targets. |
| `[p]ctstat [@player]` | Wealth, gear and stats (alias `ctstats`). |
| `[p]ctwealth [@player]` | Total assets. |
| `[p]mugcheck [@player]` | Balance, wins, losses and ratio. |
| `[p]mugclear` | Reset your PvP record (costs cash, more each time). |
| `[p]muglb <balance\|wins\|ratio>` | Mugging leaderboard. |
| `[p]ctcarjack hunt \| inv \| list` | Steal cars, see your collection, see every car (alias `ctcj`). |
| `[p]ctbm list \| buy <#> \| sell <slot> <keyword>` | The Black Market (selling returns 50–70% of value). |
| `[p]ctinv all \| owned \| worn \| wear <keyword> \| remove <slot>` | Your gear. |
| `[p]ctinvest bars \| gems \| b2g <amount>` | Cash to gold bars or gems, or gold bars to gems. |
| `[p]ctliquidate bars \| gems <amount>` | Gold bars or gems back to cash (alias `ctld`). |
| `[p]ctgive cash \| bars <@player> <amount>` | Give cash or gold bars to another player. |
| `[p]ctconvert <amount>` | Gems to server currency (when enabled). |
| `[p]ctgang create \| info \| list \| invite \| remove \| leave \| transfer \| disband` | Gangs. |

### Admin commands
Require Red admin or the bot owner.

| Command | Description |
|---|---|
| `[p]ctset setmode <mode> <on\|off>` | Turn a game mode on or off. |
| `[p]ctset display` | Server settings and stats. |
| `[p]ctset conversion <on\|off>` / `conversionvalue <amount>` | Gem to server currency conversion. |
| `[p]ctset gemvalue <amount>` / `goldvalue <amount>` | Value of gems and gold bars. |
| `[p]ctset view <@player>` | Everything about a player. |
| `[p]ctset balance \| bars \| gems <@player> <amount>` | Set a player's cash, gold bars or gems. |
| `[p]ctset pwin \| ploss \| rwin \| rloss \| hwin \| hloss <@player> <amount>` | Set a player's PvP, robbery or heist record. |
| `[p]ctclear all \| balance \| bars \| gems \| pstats \| rstats \| hstats <@player>` | Reset part of a player's data to 0. |
| `[p]ctevent` | Start a group event. |
| `[p]ctdatabase info \| download \| upload` | Back up or restore this server's CrimeTime data (alias `ctdb`). |

## Data

CrimeTime stores each player's cash, gold bars, gems, gear, stats, gang membership and recent targets, per server. It doesn't store messages. Red's data deletion commands remove a player's data. A gang whose leader is deleted passes to its longest-standing member, or is disbanded if it has none.
