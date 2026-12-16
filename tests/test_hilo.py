import csv
import hashlib
import hmac
import os
import shutil
import subprocess
import unittest
from fractions import Fraction

from hilo import fair, odds
from hilo.game import Round, verify_round

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S, C = "hilo-reference-server-seed", "hilo-reference-client-seed"


class Odds(unittest.TestCase):
    def test_each_rank_covers_all_thirteen_outcomes(self):
        for r in range(13):
            self.assertEqual(odds.winning_count(r, "higher_or_same") + odds.winning_count(r, "lower"), 13)
            self.assertEqual(odds.winning_count(r, "lower_or_same") + odds.winning_count(r, "higher"), 13)

    def test_known_multipliers(self):
        self.assertEqual(odds.fmt_units(odds.multiplier_units(6, "higher_or_same")), "1.8385")  # 7: 7/13
        self.assertEqual(odds.fmt_units(odds.multiplier_units(0, "lower_or_same")), "12.8700")  # ace: 1/13
        self.assertEqual(odds.fmt_units(odds.multiplier_units(12, "lower")), "1.0725")  # king: 12/13

    def test_unplayable_bets_are_not_offered(self):
        self.assertFalse(odds.offered(0, "higher_or_same"))
        self.assertFalse(odds.offered(0, "lower"))
        self.assertFalse(odds.offered(12, "higher"))
        self.assertFalse(odds.offered(12, "lower_or_same"))
        with self.assertRaises(ValueError):
            odds.multiplier_units(0, "lower")

    def test_return_never_exceeds_one_minus_edge(self):
        for r in range(13):
            for b in odds.BETS:
                if odds.offered(r, b):
                    rtp = odds.probability(r, b) * odds.multiplier_units(r, b) / 10000
                    self.assertLessEqual(rtp, Fraction(99, 100))
                    self.assertGreater(rtp, Fraction(9895, 10000))

    def test_zero_edge_is_fair(self):
        for r in range(13):
            for b in odds.BETS:
                if odds.offered(r, b):
                    rtp = odds.probability(r, b) * odds.multiplier_units(r, b, 0) / 10000
                    self.assertLessEqual(rtp, 1)
                    self.assertGreater(rtp, Fraction(999, 1000))

    def test_csv_matches_code(self):
        with open(os.path.join(ROOT, "data", "odds.csv")) as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(rows, [{k: str(v) for k, v in r.items()} for r in odds.table()])
        self.assertEqual(len(rows), 52)

    def test_exact_chain_return_is_below_geometric_edge(self):
        for n in (1, 2, 3):
            self.assertLess(odds.exact_rtp(n), Fraction(99, 100) ** n)
            self.assertGreater(odds.exact_rtp(n), Fraction(98, 100) ** n)


class Fair(unittest.TestCase):
    def test_hmac_rfc4231_case2(self):
        self.assertEqual(
            fair.hmac_hex("Jefe", "what do ya want for nothing?"),
            "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
        )

    @unittest.skipUnless(shutil.which("openssl"), "openssl not installed")
    def test_word_matches_openssl(self):
        out = subprocess.run(
            ["openssl", "dgst", "-sha256", "-hmac", S],
            input=f"{C}:7:0".encode(), capture_output=True, check=True,
        ).stdout.decode().split()[-1]
        self.assertEqual(fair.word(S, C, 7, 0), int(out[:8], 16))
        self.assertEqual(fair.word(S, C, 7, 3), int(out[24:32], 16))

    def test_ninth_word_uses_next_cursor(self):
        d1 = hmac.new(S.encode(), f"{C}:0:1".encode(), hashlib.sha256).digest()
        self.assertEqual(fair.word(S, C, 0, 8), int.from_bytes(d1[:4], "big"))

    def test_commitment(self):
        self.assertEqual(fair.commitment("abc"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_card_mapping_edges(self):
        self.assertEqual(fair.card_index(0), 0)
        self.assertEqual(fair.card_index(2**32 - 1), 51)

    def test_bias_is_about_one_in_eighty_million(self):
        counts = odds.bias_counts()
        self.assertEqual(sum(counts), 2**32)
        self.assertEqual(sorted(set(counts)), [82595524, 82595525])
        self.assertEqual(counts.count(82595525), 48)


class Rounds(unittest.TestCase):
    def test_replay_is_deterministic(self):
        first = fair.card(S, C, 3, 0)[0]
        a = verify_round(S, C, 3, [odds.safest_bet(first)])
        b = verify_round(S, C, 3, [odds.safest_bet(first)])
        self.assertEqual(a.cards, b.cards)
        self.assertEqual(a.cum, b.cum)

    def test_cards_do_not_depend_on_guesses(self):
        rank = fair.card(S, C, 5, 0)[0]
        bets = [x for x in odds.BETS if odds.offered(rank, x)]
        a = verify_round(S, C, 5, [bets[0]])
        b = verify_round(S, C, 5, [bets[-1]])
        self.assertEqual(a.cards, b.cards)

    def test_wrong_commitment_fails(self):
        with self.assertRaises(ValueError):
            verify_round(S, C, 0, [], commit="0" * 64)
        verify_round(S, C, 0, [], commit=fair.commitment(S))

    def test_loss_pays_zero_and_stops(self):
        for nonce in range(200):
            r = Round(S, C, nonce, 100)
            bet = [b for b, _ in r.options()][0]
            if not r.guess(bet):
                self.assertEqual(r.payout, 0)
                with self.assertRaises(ValueError):
                    r.guess(bet)
                return
        self.fail("no losing round in 200 tries")

    def test_cashout_needs_a_win(self):
        with self.assertRaises(ValueError):
            Round(S, C, 0, 100).cashout()

    def test_simulation_matches_exact_expectation(self):
        for steps in (1, 2):
            bank = 0
            n = 20000
            for nonce in range(n):
                r = Round("sim-s", "sim-c", nonce, 10000)
                for _ in range(steps):
                    if not r.guess(odds.safest_bet(r.current_rank)):
                        break
                if r.status == "open":
                    r.cashout()
                bank += r.payout
            self.assertAlmostEqual(bank / (n * 10000), float(odds.exact_rtp(steps)), delta=0.03)


if __name__ == "__main__":
    unittest.main()
