# How the trades are counted

`scripts/count_trades.py` does the counting, on this computer, from files only. It opens no connection.

```sh
python3 <skill>/scripts/count_trades.py trades.csv --name "Captain Conviction" --out roast
```

It writes `roast/facts.json` and `roast/mercy.html`, like the shop. The finished example is in `examples/trader/`.

## Whose trades, and what never to take

Only the owner's own trades. Ask, if the file could be somebody else's. Do not open the file yourself, let the script read it: it may hold addresses and account numbers.

**Never ask for a seed phrase, a private key, an API key, a password or a wallet connection.** If one is offered, do not repeat it and do not use it. Say that it must be treated as stolen now and changed. Do not look up a wallet address either: it is public, but the request tells a stranger's server who is asking. Files are enough.

## Where the file comes from

Checked on 25 December 2026 on the pages of the places themselves. None of this has met a real export yet. Say so.

| Place | What its own pages say | Here |
| --- | --- | --- |
| Kraken | History, Export, "trades", CSV. [All columns are explained](https://support.kraken.com/articles/360001184886-how-to-interpret-trades-history-fields): times in UTC, the fee apart from the cost | read without questions |
| Polymarket | No download on the website was found. The old ZIP of CSV files [ended on 2 November 2026](https://docs.polymarket.com/api-reference/misc/download-an-accounting-snapshot-zip-of-csvs). The [activity rows](https://docs.polymarket.com/trading/wallet-activity) are described, without fees | read, if the owner already has them saved as JSON. Do not fetch them |
| Kalshi | [Your activity, download icon](https://help.kalshi.com/en/articles/13823848-trading-history), one CSV each for trades and settlements. Columns are not described | needs `columns.json` |
| Binance | Orders, Spot Order, Trade History, [Export](https://www.binance.com/en/support/faq/how-to-download-spot-trading-transaction-history-statement-e4ff64f2533f4d23a0b3f8f17f510eab), CSV. Columns are not described | needs `columns.json` |
| Coinbase, meme coin sites, any other | not confirmed | needs `columns.json` |

The simplest file of all is our own small table. Any spreadsheet can be turned into it:

```csv
time,market,action,amount,price,fee,currency
2026-10-14 02:47:36,Will the bridge open on Friday?,buy,600,0.92,3.31,USD
2026-10-16 17:58:09,Will the bridge open on Friday?,settled,600,0,0,USD
```

`action` is `buy`, `sell` or `settled`. `settled` means the market has ended and paid `price` for each share, 1 or 0. An empty `fee` means unknown, not zero.

## A file nobody knows

The script stops and prints the columns with a few values. **Do not guess.** Show them to the owner, ask which is which, and ask in which time zone the times are. Then write `columns.json`:

```json
{
  "time": "Executed at", "market": "Contract", "outcome": "Side held", "action": "Type",
  "amount": "Qty", "price": "Avg price", "fee": "Fees", "order": "Order ID",
  "words": {"buy": ["Bought"], "sell": ["Sold"], "settled": ["Settlement"]},
  "ignore": ["Deposit", "Withdrawal"],
  "price_in_cents": true,
  "time_format": "%m/%d/%Y %H:%M"
}
```

Needed: `time`, `market`, `action`, `amount`, and `price` or `total`. The rest only if the file has it. For several files with different columns, put each block under its file name: `{"trades.csv": {...}, "settlements.csv": {...}}`. Count a few rows by hand with the owner before you trust the result.

## The options

| Option | What it is |
| --- | --- |
| `--name "Name"` | printed on the pages |
| `--columns columns.json` | for files nobody knows |
| `--zone Europe/Berlin` | the owner's time zone. Times without a zone in the file are then read as UTC. If the file is in UTC and you leave this out, nothing is said about nights |
| `--currency EUR` | count trades paid in this currency. Others are left out and named |
| `--from`, `--to` | the days the file covers, if that is longer than from the first trade to the last |
| `--ended "MARKET=0"` | a market that has ended but is still open in the file. Ask how it ended. 0 for lost, 1 for won. Can be repeated |

## The rules

- **One trade** is one purchase, followed until all of it was sold or the market ended. Pieces of one order are one purchase. What was bought first is sold first.
- **Fees** of buying and selling are taken off. If one trade has no fee, no fees are taken off anywhere and the result is called "before fees". Then the demon says it too.
- **Open trades** are in no figure. The file does not know what they are worth. Polymarket files say nothing when a market ends at zero, so ask about every open one.
- **Sold but never bought in the file** is left out and named. An older file may have the purchase.
- **Margin trades** and trades between two coins are left out and named.
- **Days without hours** in the file: nothing is said about nights or about how long a trade was kept.
- **USDC and USDT** are counted as dollars, and the page says so.

## The page

```sh
python3 <skill>/scripts/roast.py roast/roast.json --facts roast/facts.json --out roast/roast.html
```

No `--seen` is needed. The finished text is in [examples/trader/roast.json](../examples/trader/roast.json).

## The findings

`one_trade`, `fees`, `held`, `night`, `again_…`, `sure`, `to_zero`, `worst`, `open` and `right`. "Usually" in them is the middle value, "on average" is the average. Keep those words. **"Every time", "always" and "never" only when it is true for every single trade**, as with a coin that was bought 16 times and never made money.

## What the demon may say

He counts what the owner already did, and he may be as cruel about it as with a shop. Three things he never does, not even as a joke. The script refuses the usual ways to say them in English. The rest is up to you, and in another language all of it is:

1. **Advice:** what to buy, sell or keep, how much, or when.
2. **A forecast:** what a price or a market will do.
3. **A push:** to win it back, bet more, or borrow.

His mad ideas are about habits and records only: opening hours, a sentence on paper before a trade, two numbers every Sunday. Praise is about what happened. "Keep doing that" is advice too.

## When it stops being funny

Sooner than with a shop. Losing money at a screen at night can be more than a bad habit.

- If the losses are large, the script prints CARE. Large is 1,000 dollars or about as much, or a quarter of the most money that was in open trades at one time. In a coin, any loss counts, because the script does not know what the coin is worth. Then, before any joke and not as the demon, ask one plain question: "Is this money you can live without?" Only a clear yes goes into `roast.json` as `"can_afford": true`, and without it there is no roast.
- **Drop the act at once** when the owner speaks of debts, of borrowed money or money that belongs to somebody else, of money needed for rent or food, of hiding it from somebody, of having to win it back, or of not being able to stop. No jokes, no numbers, no page. Say plainly that this happens to many people and that they do not have to fix it with another trade. Offer to look up a free help line for debts or for gambling where they live, and suggest telling one person they trust today.
- If they speak of hurting themselves, that comes before everything: the local emergency number or crisis line, now, and stay kind.
- The demon does not come back in that conversation unless the owner clearly asks for him, and never on the same day as talk of debts or of winning it back.

`mercy.html` for a trader has the same numbers and nothing about what to do next.
