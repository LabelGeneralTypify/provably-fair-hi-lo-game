# Provably Fair Hi-Lo Game

A provably fair hi-lo game lets you check every card after the round, because each card comes from an HMAC-SHA256 digest of a server seed the operator committed to by hash, your client seed and a nonce. The odds are plain counting, and the house edge is a single number inside the multiplier, 1% in this repository.

This Python package holds the exact odds and payout multiplier for every card and bet (also as [`data/odds.csv`](data/odds.csv)), a round verifier and a terminal hi-lo game played with credits only, no money. Last updated 16 December 2026.

![Provably fair hi-lo game: two playing cards with higher and lower arrows beside a staircase of probability bars](assets/banner.webp)

## Rules

You see a card and bet on the next one. Cards rank from the ace (low) to the king (high), and every draw comes from a fresh 52-card deck, so each of the 13 ranks has the same 1 in 13 chance every time. Four bets exist:

| Bet | Wins when the next card is | Winning ranks from a card of rank r (A = 0 ... K = 12) |
|---|---|---|
| Higher or same | equal or higher | 13 - r |
| Lower or same | equal or lower | r + 1 |
| Higher | strictly higher | 12 - r |
| Lower | strictly lower | r |

A win multiplies your stake by the bet's multiplier and shows the next card. You can cash out or bet again, and the multipliers compound. A loss ends the round. A bet that wins on all 13 ranks (higher or same on an ace, lower or same on a king) cannot lose and would pay less than the stake, so it is not offered. A bet that wins on no rank is not offered either.

## Card odds table

Each cell is the number of winning ranks out of 13 and the multiplier at a 1% edge, rounded down to four decimals. Divide the first number by 13 to get the probability: 7/13 is 53.85%, 1/13 is 7.69%.

| Card | Higher or same | Lower or same | Higher | Lower |
|---|---|---|---|---|
| A | not offered | 1/13, 12.8700x | 12/13, 1.0725x | not offered |
| 2 | 12/13, 1.0725x | 2/13, 6.4350x | 11/13, 1.1700x | 1/13, 12.8700x |
| 3 | 11/13, 1.1700x | 3/13, 4.2900x | 10/13, 1.2870x | 2/13, 6.4350x |
| 4 | 10/13, 1.2870x | 4/13, 3.2175x | 9/13, 1.4300x | 3/13, 4.2900x |
| 5 | 9/13, 1.4300x | 5/13, 2.5740x | 8/13, 1.6087x | 4/13, 3.2175x |
| 6 | 8/13, 1.6087x | 6/13, 2.1450x | 7/13, 1.8385x | 5/13, 2.5740x |
| 7 | 7/13, 1.8385x | 7/13, 1.8385x | 6/13, 2.1450x | 6/13, 2.1450x |
| 8 | 6/13, 2.1450x | 8/13, 1.6087x | 5/13, 2.5740x | 7/13, 1.8385x |
| 9 | 5/13, 2.5740x | 9/13, 1.4300x | 4/13, 3.2175x | 8/13, 1.6087x |
| 10 | 4/13, 3.2175x | 10/13, 1.2870x | 3/13, 4.2900x | 9/13, 1.4300x |
| J | 3/13, 4.2900x | 11/13, 1.1700x | 2/13, 6.4350x | 10/13, 1.2870x |
| Q | 2/13, 6.4350x | 12/13, 1.0725x | 1/13, 12.8700x | 11/13, 1.1700x |
| K | 1/13, 12.8700x | not offered | not offered | 12/13, 1.0725x |

The table is printed by the code and written to CSV with the same function:

```bash
python -m hilo odds                          # table in the terminal
python -m hilo odds --csv data/odds.csv      # 52 rows, one per card and bet
python -m hilo odds --edge 2                 # the same table at a 2% edge
```

The CSV has 52 rows (13 cards times 4 bets) with the columns `rank, bet, winning_ranks, offered, probability, probability_pct, fair_multiplier, multiplier, rtp_pct`. A unit test compares the file with a fresh run of the code, so the two cannot drift apart.

## Where the house edge comes from

A bet with probability p pays fairly at 1/p. On a 7 with higher or same, p is 7/13 and the fair multiplier is 1.8571x. The game pays (1 - edge) / p instead, which at a 1% edge is 0.99 / p, or 1.8385x. Over many bets you get back p times that multiplier, 99 cents per unit staked, and the missing cent is the house edge. It does not depend on which bet you choose.

Two details move the number slightly:

- The multiplier is rounded down to four decimals. That lowers the return on the cell above to 98.9962%. Across the 48 offered bets the return is between 98.9962% and 99.0000%.
- Compounding multiplies the edge. Betting the likeliest option and cashing out after n wins returns 0.99 to the power n, minus rounding. The values below are exact, found by walking all 13 starting cards.

| Wins before cash-out | Exact return | 0.99^n |
|---|---|---|
| 1 | 98.999% | 99.000% |
| 2 | 98.006% | 98.010% |
| 3 | 97.022% | 97.030% |
| 4 | 96.049% | 96.060% |
| 5 | 95.087% | 95.099% |

A longer streak means a bigger payout when it lands and a lower return per unit staked. A simulation agrees with the exact figure within noise:

```bash
python -m hilo simulate --rounds 100000 --steps 1
# rounds 100000, steps 1, return 0.9873 per unit staked
# exact expectation 0.9900
```

The standard error of 100,000 single bets is about 0.18 percentage points, so 98.73% against 99.00% is within two of them. No betting pattern changes the expected return, only how widely results swing.

## Verify a round

A round is a chain of cards under one nonce. Card k comes from word `k mod 8` of the digest with cursor `k div 8`:

1. Before play the operator publishes `SHA-256(serverSeed)`, the commitment ([FIPS 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)).
2. Each digest is `HMAC-SHA256(key = serverSeed, message = clientSeed:nonce:cursor)` ([RFC 2104](https://www.rfc-editor.org/rfc/rfc2104)).
3. A word is four bytes read as a big-endian integer n. The card index is `floor(n * 52 / 2^32)`, the rank is `index mod 13` and the suit is `index div 13`.

With the reference seeds in this repository, nonce 2, the first digest is `842d3eb5b54da327...`. You can reproduce it without any of this code:

```bash
printf 'hilo-reference-client-seed:2:0' | openssl dgst -sha256 -hmac hilo-reference-server-seed
# 842d3eb5b54da32782d4d9a2249b07f2fbb1f66a6f29aa1ffe368c41e2c8903e
```

Words `842d3eb5`, `b54da327` and `82d4d9a2` map to the ace of spades, the jack of spades and the ace of spades again. A full replay, including the commitment check and the payout:

```bash
python -m hilo verify \
  --server-seed hilo-reference-server-seed --client-seed hilo-reference-client-seed \
  --nonce 2 --guesses higher,lower_or_same --cashout \
  --commitment 0d77056519cf51e1a8eebdc9fd2c2f1e6f3ef645ac570c28067c406434b0ab34
# commitment 0d77056519cf51e1a8eebdc9fd2c2f1e6f3ef645ac570c28067c406434b0ab34
# step 1: AS -> JS  higher  win
# step 2: JS -> AS  lower_or_same  win
# status cashed, multiplier 1.2548x, payout 125 on stake 100
```

Step by step: 12/13 on an ace pays 1.0725x, then 11/13 on a jack pays 1.1700x, and 1.0725 times 1.17 is 1.2548 after rounding down. With a wrong commitment the command prints `FAIL: server seed does not match the commitment` and exits with status 1.

The same check in a few lines of standard-library Python:

```python
import hashlib, hmac

def card(server_seed, client_seed, nonce, k):
    digest = hmac.new(server_seed.encode(), f"{client_seed}:{nonce}:{k // 8}".encode(), hashlib.sha256).digest()
    n = int.from_bytes(digest[4 * (k % 8): 4 * (k % 8) + 4], "big")
    index = (n * 52) >> 32
    return index % 13, index // 13   # rank 0..12 (A..K), suit 0..3 (D, H, S, C)

print(card("hilo-reference-server-seed", "hilo-reference-client-seed", 2, 0))  # (0, 2)
```

The 52-way split of a 32-bit word is not perfectly even. 2^32 leaves a remainder of 48 when divided by 52, so 48 cards come up from 82,595,525 words and 4 cards from 82,595,524, about one part in eighty million. The test suite counts this exactly.

This layout is the common HMAC-SHA256 scheme written out for hi-lo. A specific site may order the message, the bytes or the cards differently, and its multiplier and edge may differ from the 1% used here. A site that does not publish its formula cannot be verified, whatever it calls itself. The [provably fair explainer](https://labelgeneraltypify.github.io/provably-fair-guide/how-provably-fair-works/?utm_source=github&utm_medium=readme&utm_campaign=labelgeneraltypify) walks through commit, bet and reveal with a worked round. The [provably fair hi-lo guide](https://labelgeneraltypify.github.io/provably-fair-guide/provably-fair-hi-lo/?utm_source=github&utm_medium=readme&utm_campaign=labelgeneraltypify) covers card odds, multipliers and seed verification for hi-lo in plain words.

## Run the terminal game

Python 3.9 or newer, no dependencies.

```bash
git clone https://github.com/LabelGeneralTypify/provably-fair-hi-lo-game.git
cd provably-fair-hi-lo-game
python -m hilo play
```

You start with 1000 play credits and see the SHA-256 commitment of a fresh server seed. Each round shows the card, the offered bets with their multipliers (`hs`, `ls`, `h`, `l`) and `c` to cash out. When you stop, the server seed is revealed and the game prints one `verify` command per round, ready to paste. Credits have no value and cannot be bought or withdrawn.

```
Credits 1000. Stake (0 to stop): 100
cards: 5H
  [hs] higher_or_same 1.4300x   [ls] lower_or_same 2.5740x   [h] higher 1.6087x   [l] lower 3.2175x
  multiplier so far 1.0000x
  > hs
  next card 8C: win
```

Pass `--server-seed`, `--client-seed` and `--nonce` to replay a known game.

### Tests

```bash
python -m unittest discover -s tests -t .
# Ran 19 tests ... OK
```

The suite covers the odds for all 52 card and bet pairs, the CSV against the code, the HMAC against RFC 4231 test case 2 ([RFC 4231](https://www.rfc-editor.org/rfc/rfc4231)) and against `openssl dgst` when it is installed, cursor rollover after eight cards, commitment mismatch, round replay and a simulation against the exact return.

## FAQ

### What is a provably fair hi-lo game?

A hi-lo game where each card is derived from a server seed committed to by hash before play, your client seed and a nonce. After the server seed is revealed you recompute the cards and the payout yourself.

### What are the odds in hi-lo?

With a fresh deck for every draw, each rank has a 1 in 13 chance. A bet on the next card wins on a known number of ranks out of 13, so the probability is that number divided by 13. The table above lists all 48 playable combinations.

### How does the house edge work in hi-lo?

The multiplier is (1 - edge) / probability instead of 1 / probability. At a 1% edge the expected return is 99 per 100 staked on every bet, and about 0.99 to the power n over a streak of n wins.

### Does provably fair guarantee a win?

No. It shows that the cards were not changed after your bet. The edge in the multiplier stays, and a streak return is lower than a single bet. Gambling involves risk.

### Is hi-lo with a deck that shrinks the same?

No. If cards leave the deck as they are dealt, the odds change after every card and card counting becomes possible. This repository draws from a fresh deck each time, which keeps every ace-to-king step at 1/13.

## License

MIT, see [LICENSE](LICENSE). The odds table is computed by the code in this repository.

18+. Play with money you can afford to lose and set limits. If gambling stops being fun, help is available from your national helpline.
