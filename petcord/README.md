# 🐾 Petcord

A virtual pet game for Red-DiscordBot. Players adopt randomly generated pets, care for them as they grow, and graduate them to their Home as adults, earning a gold, silver or bronze medal for how well they were raised.

## Installation

```
[p]repo add gamehub https://github.com/Atuelliss/GameHub
[p]cog install gamehub petcord
[p]load petcord
```

## Setup

Petcord starts **switched off**. The quickest way to set it up is the wizard:

```
[p]petsetup
```

It walks through six settings, saving each as you go:
1. The notification channel for Petcord events
2. Default Home capacity
3. Whether pets can die from neglect while growing
4. Petcoin to server currency conversion (on or off)
5. The conversion rate and limits (skipped if conversion is off)
6. Turning the game on

Run it again any time to review or change settings. To set things up by hand instead, use `[p]pcset enable` plus the `[p]pcset` commands below. `[p]pcset display` shows the current settings.

## How it plays

- **Adopt:** open `[p]petcord` and adopt a pet. Every pet has a random species, coat and pattern.
- **Care:** keep your pet's needs up as it grows through its life stages. Neglected stats drop over time, and if pet death is on, a neglected pet can die.
- **Graduate:** a pet that reaches adulthood graduates to your **Home** with a medal based on how well it was raised. Graduating more pets grows your Home.
- **Remember:** pets that pass away are kept in your **Memorial**.
- **Extras:** earn Petcoin, shop for items and clothing, unlock achievements, and gift pets to friends with `[p]pcgift`.

## Commands

### Player commands
| Command | Description |
|---|---|
| `[p]petcord` | The main pet menu: care for your pet, visit your Home and Memorial, shop (alias `pcpet`). |
| `[p]pcstat [@player]` | Your pet stats, medals and history, or another player's (alias `pcstats`). |
| `[p]pcgift <@player> <pet name>` | Gift a pet from your Home. The recipient must accept. |

### Admin commands
Require Red admin. Backup commands are bot owner only.

**Setup and settings**
| Command | Description |
|---|---|
| `[p]petsetup` | The setup wizard. |
| `[p]pcset enable` / `disable` | Turn Petcord on or off. |
| `[p]pcset display` | Current settings. |
| `[p]pcset channel [#channel]` | Notification channel for Petcord events. |
| `[p]pcset death <true\|false>` | Whether pets can die from neglect while growing. |
| `[p]pcset cooldown <minutes>` | Wait between finding pets to adopt (1–1440 minutes). |
| `[p]pcset settransfer <hours>` | Cooldown between gifting pets. |
| `[p]pcset medals <gold> <silver> <bronze>` | Score needed for each medal. |
| `[p]pcset timezone [timezone]` | Server timezone for time-based features. |
| `[p]pcset convert toggle \| rate <petcoin> <currency> \| minimum \| dailycap \| cooldown` | Petcoin to server currency conversion. |
| `[p]pcset blacklist add \| remove \| list` | Words not allowed in pet names. |

**Players and pets**
| Command | Description |
|---|---|
| `[p]pcset listplayers` / `currentstage` | Every player, or everyone currently raising a pet. |
| `[p]pcset generate <@player> <species id> [coat] [pattern]` | Offer a specific pet to a player. `[p]pcset species` and `[p]pcset petlist` list species IDs. |
| `[p]pcset graduate <@player>` | Graduate a player's pet now. |
| `[p]pcset heal <target> [amount]` / `maxout <@player>` | Restore a pet's health or max its stats. |
| `[p]pcset setstat <@player> <stat> <value>` / `setstats <@player> <value>` | Set a pet's stats. |
| `[p]pcset immortal <@player> <pet name> <true\|false>` | Protect a pet from dying. |
| `[p]pcset setpcoin` / `setlcoin <target> <amount>` | Set Petcoin or Legendary Coin balances. |
| `[p]pcset clearpet <@player>` | Remove a player's current pet without penalty. |
| `[p]pcset cleartimer <@player>` / `clearalltimers` / `clearsleep` | Clear cooldowns. |
| `[p]pcset deleteuser <@player>` / `deleteall` | Delete one player's data, or everyone's. |
| `[p]pcset userinfo export all \| userlist` / `userinfo import` | Export or import player data. |
| `[p]pcset backup list \| create \| restore [number]` | Database backups (bot owner only). |

## Data

Petcord stores each player's pets, interaction history, achievements, coin balances and stats, per server. It doesn't store messages. Red's data deletion commands remove a player's data.
