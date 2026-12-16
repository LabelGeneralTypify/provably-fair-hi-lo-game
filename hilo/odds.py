"""Exact odds and multipliers for a one-card hi-lo bet.

A fresh card is a uniform draw from 13 ranks (a new 52-card deck every time,
so cards are drawn with replacement). Ranks run from the ace (0, low) to the
king (12, high). Four bets exist for a card of rank r:

    higher_or_same  wins on 13 - r ranks
    lower_or_same   wins on r + 1 ranks
    higher          wins on 12 - r ranks
    lower           wins on r ranks

A bet that always wins or never wins is not offered. The multiplier is
(1 - edge) / p, rounded down to four decimals; integers in units of 1/10000
are used throughout so no float enters the maths.
"""

import csv
from fractions import Fraction

from .fair import RANKS

BETS = ("higher_or_same", "lower_or_same", "higher", "lower")
ALIASES = {"hs": "higher_or_same", "ls": "lower_or_same", "h": "higher", "l": "lower"}
DEFAULT_EDGE_BP = 100  # 1.00% in basis points


def winning_count(rank: int, bet: str) -> int:
    return {
        "higher_or_same": 13 - rank,
        "lower_or_same": rank + 1,
        "higher": 12 - rank,
        "lower": rank,
    }[bet]


def wins(bet: str, current: int, nxt: int) -> bool:
    return {
        "higher_or_same": nxt >= current,
        "lower_or_same": nxt <= current,
        "higher": nxt > current,
        "lower": nxt < current,
    }[bet]


def offered(rank: int, bet: str) -> bool:
    return 0 < winning_count(rank, bet) < 13


def probability(rank: int, bet: str) -> Fraction:
    return Fraction(winning_count(rank, bet), 13)


def multiplier_units(rank: int, bet: str, edge_bp: int = DEFAULT_EDGE_BP) -> int:
    """Multiplier in 1/10000 units: floor((10000 - edge_bp) * 13 / count)."""
    if not offered(rank, bet):
        raise ValueError(f"{bet} is not offered on {RANKS[rank]}")
    return (10000 - edge_bp) * 13 // winning_count(rank, bet)


def fmt_units(units: int) -> str:
    return f"{units // 10000}.{units % 10000:04d}"


def table(edge_bp: int = DEFAULT_EDGE_BP):
    """One row per (rank, bet): 13 ranks x 4 bets = 52 rows."""
    rows = []
    for rank in range(13):
        for bet in BETS:
            count = winning_count(rank, bet)
            row = {
                "rank": RANKS[rank],
                "bet": bet,
                "winning_ranks": count,
                "offered": "yes" if offered(rank, bet) else "no",
                "probability": "",
                "probability_pct": "",
                "fair_multiplier": "",
                "multiplier": "",
                "rtp_pct": "",
            }
            if offered(rank, bet):
                p = probability(rank, bet)
                m = multiplier_units(rank, bet, edge_bp)
                row.update(
                    probability=f"{count}/13",
                    probability_pct=f"{float(p) * 100:.4f}",
                    fair_multiplier=f"{13 / count:.4f}",
                    multiplier=fmt_units(m),
                    rtp_pct=f"{float(p * m / 10000) * 100:.4f}",
                )
            rows.append(row)
    return rows


FIELDS = [
    "rank", "bet", "winning_ranks", "offered", "probability",
    "probability_pct", "fair_multiplier", "multiplier", "rtp_pct",
]


def write_csv(path: str, edge_bp: int = DEFAULT_EDGE_BP) -> int:
    rows = table(edge_bp)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def safest_bet(rank: int) -> str:
    """The offered bet with the most winning ranks (first listed wins a tie)."""
    options = [b for b in BETS if offered(rank, b)]
    return max(options, key=lambda b: winning_count(rank, b))


def exact_rtp(steps: int, edge_bp: int = DEFAULT_EDGE_BP) -> Fraction:
    """Exact expected return per unit staked for: start card, bet the likeliest
    option, repeat, cash out after `steps` wins. Floors included."""

    def walk(rank: int, cum: int, left: int) -> Fraction:
        if left == 0:
            return Fraction(cum, 10000)
        bet = safest_bet(rank)
        m = multiplier_units(rank, bet, edge_bp)
        total = Fraction(0)
        for nxt in range(13):
            if wins(bet, rank, nxt):
                total += walk(nxt, cum * m // 10000, left - 1)
        return total / 13

    return sum((walk(r, 10000, steps) for r in range(13)), Fraction(0)) / 13


def bias_counts():
    """How many of the 2**32 words land on each of the 52 cards."""
    total = 2**32
    ceil = lambda a, b: -(-a // b)
    return [ceil((i + 1) * total, 52) - ceil(i * total, 52) for i in range(52)]
