"""Hi-Lo -- Pure game logic for HighRollerClub.

A press-your-luck card-guessing chain. The dealer reveals one card; the player
predicts whether the next card will be Higher or Lower in rank. A correct
prediction raises the multiplier and the player may continue chaining guesses or
cash out. A wrong prediction ends the game immediately with no payout.

Multiplier (gross payout, bet included)
---------------------------------------
Every correct guess multiplies the running multiplier by HILO_RETURN / p,
where p is the chance of the side the player picked (from the cards left in
the deck, exactly as shown on screen). Each guess therefore returns
HILO_RETURN (97%) of its value on average, whichever side is picked, so no
cash-out strategy can beat the house. A sure-thing guess never lowers the
multiplier (each step is floored at 1.0x). The total is capped at
MAX_TOTAL_MULTIPLIER; reaching the cap cashes the hand out automatically.

Tie handling: equal-rank next cards are not dealt. If the remaining deck runs
out of playable cards, it is reshuffled before the next draw.

Probability: cards are drawn from a finite 52-card deck for each hand. The
next card is always drawn from the remaining deck excluding the current rank.
Suits are decorative.

Hi-Lo is in CARD_MATH_GAMES. Win probability is determined by deck math --
the rank distribution across the shoe. get_game_rng() must NOT be called for
this slug.

This module contains no Discord UI -- only cards, guess logic, and payouts.
"""

from __future__ import annotations

import random
from typing import NamedTuple

from ..common.constants import HILO_PRESTIGE_BY_ROUNDS

# ---------------------------------------------------------------------------
# Card definitions  (mirrors games/war.py for consistency)
# ---------------------------------------------------------------------------

SUITS: tuple[str, ...] = ("♠", "♥", "♦", "♣")

_RANK_LABELS: dict[int, str] = {
    2: "2",  3: "3",  4: "4",  5: "5",  6: "6",
    7: "7",  8: "8",  9: "9",  10: "10",
    11: "J", 12: "Q", 13: "K", 14: "A",
}

_ALL_RANKS: list[int] = list(_RANK_LABELS.keys())  # [2, 3, ..., 14]


class Card(NamedTuple):
    rank: int  # 2-14; 14 = Ace (highest)
    suit: str  # decorative only

    @property
    def label(self) -> str:
        """Short display string, e.g. 'A♠' or '10♦'."""
        return f"{_RANK_LABELS[self.rank]}{self.suit}"

    def __str__(self) -> str:
        return self.label


# ---------------------------------------------------------------------------
# Multipliers
# ---------------------------------------------------------------------------

HILO_RETURN: float = 0.97           # average return of every guess (3% house edge per guess)
MAX_TOTAL_MULTIPLIER: float = 50.0  # hand cashes out automatically at this multiplier


def guess_multiplier(chance: float) -> float:
    """Step multiplier for a correct guess whose chance of winning is ``chance``.

    HILO_RETURN / chance, rounded to 2 decimals and never below 1.0.
    Returns 0.0 for an impossible guess (chance 0).
    """
    if chance <= 0:
        return 0.0
    return max(1.0, round(HILO_RETURN / chance, 2))


# ---------------------------------------------------------------------------
# Deck / card drawing
# ---------------------------------------------------------------------------

class Deck:
    """Standard 52-card deck, shuffled on construction.

    Each call to draw() removes one card from the deck.
    """

    def __init__(self) -> None:
        self._cards: list[Card] = []
        self.reset()

    def reset(self) -> None:
        cards = [Card(rank=rank, suit=suit) for rank in _ALL_RANKS for suit in SUITS]
        random.shuffle(cards)
        self._cards = cards

    def draw(self) -> Card:
        return self._cards.pop()

    def remaining(self) -> list[Card]:
        return list(self._cards)


def draw_card(deck: Deck) -> Card:
    """Draw one card from the supplied finite deck."""
    return deck.draw()


def draw_non_matching_card(deck: Deck, current_rank: int) -> tuple[Card, bool]:
    """Draw the next playable card, reshuffling if needed.

    Returns a tuple of (card, reshuffled). A reshuffle occurs when the current
    deck has no remaining card with a rank different from `current_rank`.
    """
    if not any(card.rank != current_rank for card in deck.remaining()):
        deck.reset()
        reshuffled = True
    else:
        reshuffled = False

    buffer: list[Card] = []
    while True:
        candidate = deck.draw()
        if candidate.rank != current_rank:
            while buffer:
                deck._cards.append(buffer.pop())
            return candidate, reshuffled
        buffer.append(candidate)


# ---------------------------------------------------------------------------
# Guess evaluation
# ---------------------------------------------------------------------------

def evaluate_guess(current: Card, next_card: Card, guess: str) -> str:
    """Evaluate a player's guess against the next drawn card.

    Args:
        current   : The card currently showing face-up.
        next_card : The newly drawn card.
        guess     : "higher" or "lower" (case-insensitive).

    Returns:
        "win"  -- the guess matched the outcome (strictly higher or strictly lower).
        "loss" -- the guess was wrong.
    """
    g = guess.lower()
    if next_card.rank > current.rank:
        return "win" if g == "higher" else "loss"
    if next_card.rank < current.rank:
        return "win" if g == "lower" else "loss"
    raise ValueError("Hi-Lo next card draw produced an equal rank, which should be impossible")


# ---------------------------------------------------------------------------
# Payout calculation
# ---------------------------------------------------------------------------

def calculate_payout(bet: int, multiplier: float) -> int:
    """Return the gross chips awarded for cashing out at ``multiplier``.

    Gross = int(bet * multiplier). Net profit = gross - bet.
    """
    return int(bet * multiplier)


# ---------------------------------------------------------------------------
# Prestige
# ---------------------------------------------------------------------------

def prestige_scale(rounds: int) -> float:
    """Share of the normal win prestige earned by cashing out after ``rounds`` correct guesses.

    0.0 below the first round in HILO_PRESTIGE_BY_ROUNDS, so short, safe hands
    can't be repeated to climb ranks.
    """
    return max((scale for needed, scale in HILO_PRESTIGE_BY_ROUNDS.items() if rounds >= needed), default=0.0)


# ---------------------------------------------------------------------------
# Probability hint helpers  (displayed in the UI for informed decision-making)
# ---------------------------------------------------------------------------

def higher_chance(current_rank: int, remaining_cards: list[Card]) -> float:
    """Fraction of playable remaining cards that are strictly higher than current_rank."""
    playable = [card for card in remaining_cards if card.rank != current_rank]
    if not playable:
        return 0.0
    higher = sum(1 for card in playable if card.rank > current_rank)
    return higher / len(playable)


def lower_chance(current_rank: int, remaining_cards: list[Card]) -> float:
    """Fraction of playable remaining cards that are strictly lower than current_rank."""
    playable = [card for card in remaining_cards if card.rank != current_rank]
    if not playable:
        return 0.0
    lower = sum(1 for card in playable if card.rank < current_rank)
    return lower / len(playable)
