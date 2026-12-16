"""Provably fair card draws: HMAC-SHA256 keyed by the server seed.

Message layout is ``clientSeed:nonce:cursor``. One digest holds eight 32-bit
words. Card number k of a round reads word ``k % 8`` of the digest with cursor
``k // 8``. A word n becomes a card index ``floor(n * 52 / 2**32)``; the rank
is ``index % 13`` (0 is the ace, 12 the king) and the suit is ``index // 13``.
"""

import hashlib
import hmac

RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["D", "H", "S", "C"]


def commitment(server_seed: str) -> str:
    """SHA-256 of the server seed, published before the first bet."""
    return hashlib.sha256(server_seed.encode()).hexdigest()


def hmac_hex(key: str, message: str) -> str:
    return hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()


def word(server_seed: str, client_seed: str, nonce: int, k: int) -> int:
    """The k-th 32-bit word of the round (big-endian, four bytes each)."""
    cursor, slot = divmod(k, 8)
    digest = hmac.new(
        server_seed.encode(),
        f"{client_seed}:{nonce}:{cursor}".encode(),
        hashlib.sha256,
    ).digest()
    return int.from_bytes(digest[4 * slot : 4 * slot + 4], "big")


def card_index(n: int) -> int:
    return (n * 52) >> 32


def card(server_seed: str, client_seed: str, nonce: int, k: int):
    """Return (rank, suit) of card k, rank 0..12 and suit 0..3."""
    idx = card_index(word(server_seed, client_seed, nonce, k))
    return idx % 13, idx // 13


def label(c) -> str:
    return RANKS[c[0]] + SUITS[c[1]]
