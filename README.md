# 🎮 GameHub

A collection of game cogs for [Red-DiscordBot](https://github.com/Cog-Creators/Red-DiscordBot) by Jayar (Vainne).

## Installation

Add the repo once, then install the cogs you want:

```
[p]repo add gamehub https://github.com/Atuelliss/GameHub
[p]cog install gamehub <cog>
[p]load <cog>
```

`[p]` is your bot's prefix. Each cog tells you its setup command when it's installed, and its README below covers setup and every command.

To update later:

```
[p]repo update gamehub
[p]cog update
```

## The cogs

| Cog | What it is | Setup | Guide |
|---|---|---|---|
| `highrollerclub` | **The High Roller Club:** a Vegas-style casino with 15 games, including Blackjack, Roulette, Slots, Poker, Texas Hold'em and multiplayer Horse Racing, plus ranks, prestige and titles. | `[p]hrcset setup` | [README](highrollerclub/README.md) |
| `petcord` | **Petcord:** adopt, raise and graduate virtual pets, and earn medals for how well you raise them. | `[p]petsetup` | [README](petcord/README.md) |
| `dinocollector` | **DinoCollector:** an Ark and Pokémon inspired game to catch, trade and sell dinos. | `[p]dcsetup` | [README](dinocollector/README.md) |
| `gafishing` | **Greenacres Fishing:** a fishing simulator with seasons, weather, gear and 20+ fish species. | `[p]fishsetup` | [README](gafishing/README.md) |
| `crimetime` | **CrimeTime:** mug, steal cars, gear up from the Black Market and form gangs. | `[p]ctset setmode <mode> on` | [README](crimetime/README.md) |
| `russian` | **Russian Roulette:** bet on a game of chance, solo or against other players. | `[p]rrset` | [README](russian/README.md) |

## Requirements

- Red-DiscordBot 3.5.3 or newer
- Python 3.10 or newer
- Dependencies (`pydantic`, and `tzdata` for some cogs) are installed automatically with each cog.

## Data

Each cog stores game data per server, keyed by Discord user ID, and none of them store message content. Red's data deletion commands (`[p]mydata`) remove a player's data from every cog.
