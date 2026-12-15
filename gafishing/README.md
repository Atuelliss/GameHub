# 🎣 Greenacres Fishing

A fishing simulator for Red-DiscordBot. Players fish ponds, lakes, rivers and the ocean through real seasons, weather and times of day, collect rods, bait and clothing, sell their catch for FishPoints, and chase personal records on over 20 species.

## Installation

```
[p]repo add gamehub https://github.com/Atuelliss/GameHub
[p]cog install gamehub gafishing
[p]load gafishing
```

## Setup

The game starts **switched off**. Run the setup wizard:

```
[p]fishsetup
```

It walks through:
1. **Timezone:** sets the in-game time of day (for example `America/New_York` or `Europe/London`).
2. **Hemisphere:** Northern or Southern, which decides the seasons.
3. **Turning the game on.**
4. **Currency conversion:** whether players can turn FishPoints into server currency, and at what rate.

Optional:
- `[p]fishset channel add <#channel>` limits fishing to certain channels. With none set, every channel is allowed.
- `[p]fishset display` shows the server's settings and stats.

## How it plays

- **Cast:** `[p]fish` opens the fishing menu. Pick a spot (Pond, Lake, River or Ocean), your rod and bait, and cast.
- **The world:** the season, weather and time of day change which fish bite. Some baits work better for some fish.
- **Gear:** better rods and bait help, and hats, coats and boots add luck.
- **Sell and shop:** sell your catch for FishPoints, spend them at the Bait Shop on rods, bait and clothing, or convert them to server currency (if enabled).
- **Records:** `[p]fishinfo` shows your stats and biggest catches, and the menu has leaderboards.

## Commands

### Player commands
| Command | Description |
|---|---|
| `[p]fish` | Start fishing. |
| `[p]fishinfo [@player]` | Fishing stats for you or another player. |

### Admin commands
Require Red admin. The group alias is `fset`.

| Command | Description |
|---|---|
| `[p]fishsetup` | The setup wizard. |
| `[p]fishset startgame` / `stopgame` | Turn the game on or off. |
| `[p]fishset display` | Server settings and stats. |
| `[p]fishset timezone [timezone]` | Set or view the server timezone (alias `tz`). |
| `[p]fishset hemisphere [north\|south]` | Set or view the hemisphere (alias `hemi`). |
| `[p]fishset gametime` | Current game time, day, season and year (alias `gt`). |
| `[p]fishset channel add \| remove <#channel>` / `channel list` | Limit fishing to certain channels. |
| `[p]fishset conversion [on\|off]` / `setrate <rate>` | FishPoints to server currency conversion and its rate. |
| `[p]fishset fpset <@player> <amount>` | Set a player's FishPoints. |
| `[p]fishset listfish [water type]` | Every fish in the game. |
| `[p]fishset clearuser <@player>` | Reset one player so they start fresh. |
| `[p]fishset wipeusers` | ⚠️ Delete every player's data for this server. |
| `[p]fishset spawnfish <@player> <fish id> [weight] [length]` | Queue a fish for a player's next catch (for testing). |
| `[p]fishset debug <@player>` / `debugdownload` / `debugclear` | Debug logging. |

## Data

Greenacres Fishing stores each player's fish, gear, FishPoints, records and stats, per server. It doesn't store messages. Red's data deletion commands remove a player's data.
