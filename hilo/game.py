"""One hi-lo round: a chain of cards under a single nonce. Play credits only."""

from . import fair, odds


class Round:
    def __init__(self, server_seed, client_seed, nonce, stake=1, edge_bp=odds.DEFAULT_EDGE_BP):
        self.seeds = (server_seed, client_seed, nonce)
        self.stake = stake
        self.edge_bp = edge_bp
        self.cards = [fair.card(server_seed, client_seed, nonce, 0)]
        self.history = []  # (bet, won)
        self.cum = 10000
        self.status = "open"  # open, lost, cashed

    @property
    def current_rank(self) -> int:
        return self.cards[-1][0]

    def options(self):
        r = self.current_rank
        return [(b, odds.multiplier_units(r, b, self.edge_bp)) for b in odds.BETS if odds.offered(r, b)]

    def guess(self, bet: str) -> bool:
        if self.status != "open":
            raise ValueError("round is over")
        bet = odds.ALIASES.get(bet, bet)
        if bet not in odds.BETS:
            raise ValueError(f"unknown bet {bet}")
        step = odds.multiplier_units(self.current_rank, bet, self.edge_bp)
        nxt = fair.card(*self.seeds, len(self.cards))
        won = odds.wins(bet, self.current_rank, nxt[0])
        self.cards.append(nxt)
        self.history.append((bet, won))
        if won:
            self.cum = self.cum * step // 10000
        else:
            self.status = "lost"
        return won

    def cashout(self) -> int:
        if self.status != "open" or not self.history:
            raise ValueError("nothing to cash out")
        self.status = "cashed"
        return self.payout

    @property
    def payout(self) -> int:
        """Credits returned (whole credits, rounded down)."""
        if self.status == "lost":
            return 0
        return self.stake * self.cum // 10000


def verify_round(server_seed, client_seed, nonce, guesses, cashed_out=False,
                 commit=None, edge_bp=odds.DEFAULT_EDGE_BP, stake=1):
    """Replay a settled round. Raises ValueError if the commitment is wrong."""
    if commit is not None and fair.commitment(server_seed) != commit.lower():
        raise ValueError("server seed does not match the commitment")
    rnd = Round(server_seed, client_seed, nonce, stake, edge_bp)
    for g in guesses:
        rnd.guess(g)
    if cashed_out:
        rnd.cashout()
    return rnd
