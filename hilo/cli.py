import argparse
import random
import secrets
import sys

from . import fair, odds
from .game import Round, verify_round


def cmd_odds(a):
    if a.csv:
        n = odds.write_csv(a.csv, round(a.edge * 100))
        print(f"wrote {n} rows to {a.csv}")
        return
    print("rank  bet              p        multiplier")
    for r in range(13):
        for b in odds.BETS:
            if odds.offered(r, b):
                c = odds.winning_count(r, b)
                m = odds.multiplier_units(r, b, round(a.edge * 100))
                print(f"{fair.RANKS[r]:<5} {b:<16} {c:>2}/13   {odds.fmt_units(m)}x")


def show(rnd, i=None):
    print("cards: " + " ".join(fair.label(c) for c in rnd.cards))


def cmd_verify(a):
    guesses = [g for g in a.guesses.split(",") if g]
    try:
        rnd = verify_round(a.server_seed, a.client_seed, a.nonce, guesses,
                           a.cashout, a.commitment, round(a.edge * 100), a.stake)
    except ValueError as e:
        print(f"FAIL: {e}")
        sys.exit(1)
    print(f"commitment {fair.commitment(a.server_seed)}")
    for i, (bet, won) in enumerate(rnd.history):
        prev, nxt = rnd.cards[i], rnd.cards[i + 1]
        print(f"step {i + 1}: {fair.label(prev)} -> {fair.label(nxt)}  {bet}  {'win' if won else 'loss'}")
    print(f"status {rnd.status}, multiplier {odds.fmt_units(rnd.cum)}x, payout {rnd.payout} on stake {a.stake}")


def cmd_simulate(a):
    server, client = "simulate-server", "simulate-client"
    bank = staked = 0
    for nonce in range(a.rounds):
        rnd = Round(server, client, nonce, 10000, round(a.edge * 100))
        for _ in range(a.steps):
            if not rnd.guess(odds.safest_bet(rnd.current_rank)):
                break
        if rnd.status == "open":
            rnd.cashout()
        staked += 10000
        bank += rnd.payout
    print(f"rounds {a.rounds}, steps {a.steps}, return {bank / staked:.4f} per unit staked")
    print(f"exact expectation {float(odds.exact_rtp(a.steps, round(a.edge * 100))):.4f}")


def cmd_play(a):
    server = a.server_seed or secrets.token_hex(16)
    client = a.client_seed or secrets.token_hex(4)
    credits, nonce = 1000, a.nonce
    print("Hi-lo, play credits only. No money, no prizes.")
    print(f"server seed commitment: {fair.commitment(server)}")
    print(f"client seed: {client}")
    log = []
    while credits > 0:
        raw = input(f"\nCredits {credits}. Stake (0 to stop): ").strip()
        if not raw.isdigit() or int(raw) > credits:
            print("Enter a whole number up to your credits.")
            continue
        stake = int(raw)
        if stake == 0:
            break
        credits -= stake
        rnd = Round(server, client, nonce, stake)
        guesses = []
        while rnd.status == "open":
            show(rnd)
            opts = rnd.options()
            print("  " + "   ".join(f"[{k}] {b} {odds.fmt_units(m)}x" for (b, m), k in zip(opts, _keys(opts))))
            print(f"  multiplier so far {odds.fmt_units(rnd.cum)}x" + ("   [c] cash out" if guesses else ""))
            pick = input("  > ").strip().lower()
            if pick == "c" and guesses:
                credits += rnd.cashout()
                break
            by_key = dict(zip(_keys(opts), (b for b, _ in opts)))
            if pick not in by_key:
                continue
            guesses.append(by_key[pick])
            won = rnd.guess(by_key[pick])
            print(f"  next card {fair.label(rnd.cards[-1])}: {'win' if won else 'loss'}")
        show(rnd)
        print(f"  round {rnd.status}, payout {rnd.payout}")
        log.append((nonce, guesses, rnd.status == "cashed"))
        nonce += 1
    print(f"\nServer seed revealed: {server}")
    for n, g, c in log:
        print(f"python -m hilo verify --server-seed {server} --client-seed {client} "
              f"--nonce {n} --guesses {','.join(g)}" + (" --cashout" if c else ""))


def _keys(opts):
    short = {"higher_or_same": "hs", "lower_or_same": "ls", "higher": "h", "lower": "l"}
    return [short[b] for b, _ in opts]


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m hilo")
    sub = p.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("odds", help="print the odds table or write the CSV")
    o.add_argument("--edge", type=float, default=1.0, help="house edge in percent")
    o.add_argument("--csv")
    o.set_defaults(fn=cmd_odds)
    v = sub.add_parser("verify", help="replay a settled round")
    v.add_argument("--server-seed", required=True)
    v.add_argument("--client-seed", required=True)
    v.add_argument("--nonce", type=int, required=True)
    v.add_argument("--guesses", default="", help="comma list: hs, ls, h, l")
    v.add_argument("--cashout", action="store_true")
    v.add_argument("--commitment")
    v.add_argument("--edge", type=float, default=1.0)
    v.add_argument("--stake", type=int, default=100)
    v.set_defaults(fn=cmd_verify)
    s = sub.add_parser("simulate", help="bet the likeliest option and cash out after N wins")
    s.add_argument("--rounds", type=int, default=50000)
    s.add_argument("--steps", type=int, default=1)
    s.add_argument("--edge", type=float, default=1.0)
    s.set_defaults(fn=cmd_simulate)
    g = sub.add_parser("play", help="terminal game with play credits")
    g.add_argument("--server-seed")
    g.add_argument("--client-seed")
    g.add_argument("--nonce", type=int, default=0)
    g.set_defaults(fn=cmd_play)
    a = p.parse_args(argv)
    a.fn(a)
