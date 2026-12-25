# Roast My Business

![A demon in a suit, drawn out of currency signs, leans over a desk. Beside him: "Your ads got paid more than you. Fire yourself."](media/cover.png)

**A roast and a report from your AI demon billionaire.** A skill for Claude Code, Codex, Cursor, Antigravity, Copilot, Gemini CLI and other AI agents. Give it your orders, your website and your last nine posts. It reads everything first, crosses out what you show people, writes what is really there, and asks the questions your friends are too polite to ask.

[See a finished roast](https://kirilldodon2-ux.github.io/roast-my-business/) · [The same shop after "mercy"](https://kirilldodon2-ux.github.io/roast-my-business/mercy.html) · [A roasted trader](https://kirilldodon2-ux.github.io/roast-my-business/trader.html) · [Read the skill](skills/roast-my-business/SKILL.md) · [Meet the demon](#his-full-name)

> **119 tea towel sets sold.** On each one, before ads: −$1.45. You found strangers and paid them to take your laundry. 119 times.
> Raise the price or kill it. Which one, coward?

He reads blogs and traders too. More about [traders](#traders) below.

The shop and the trader in the examples do not exist. Claude, an AI, made up all of their numbers.

## What you get

- **A page with the worst true things about your shop.** Numbers, shop window and posts, each with one question you can answer today.
- **Up to three mad ideas.** Odd, cheap, legal. Nobody gets hurt.
- **One thing you did right.** He hates that part.
- **A safe word.** Say "mercy" and the demon leaves. You get a calm profit report with the same numbers.

![Two findings from the example: a phone screen without a single product, and a front page that praises the thing people send back](media/findings.png)

## No number, no joke

The jokes are written by your AI agent. The numbers are not. A script counts the shop, and a second script checks every number in every joke against that count. If one is not in the findings, there is no page. The meaning of a sentence is still up to your agent, so the script prints each joke next to its facts and the agent has to read them.

It counts what a sales dashboard leaves out: refunds, discounts, postage, payment fees, ads, tax and what the products cost you. A missing cost is shown as unknown, never as zero.

Free for personal use, study and teaching. For business or client work, [write to me](mailto:hello@dodon.one).

## Install

```sh
npx skills add kirilldodon2-ux/roast-my-business
```

Then say to your agent:

> Roast my shop. The orders and products exports are in this folder. Punish me.

> Roast my website and my last nine posts. Be gentle.

> Roast my trades. The list is in trades.csv. I can take it.

He asks how hard: **Be gentle**, **Roast me** or **Punish me**. Swearing only on the last one.

The scripts need Python 3.10 or newer and nothing else.

<details>
<summary>Install without npx: Claude Code plugin, by hand, local models</summary>

**Claude Code plugin**

```
/plugin marketplace add kirilldodon2-ux/roast-my-business
/plugin install roast-my-business@roast-my-business
```

**By hand.** Copy the [skills/roast-my-business](skills/roast-my-business) folder into your project:

| Agent | Where |
| --- | --- |
| Claude Code | `.claude/skills/roast-my-business/` |
| Codex | `.agents/skills/roast-my-business/` |
| Cursor | `.agents/skills/roast-my-business/` or `.cursor/skills/roast-my-business/` |
| Antigravity, GitHub Copilot, Gemini CLI, OpenCode, Windsurf | `.agents/skills/roast-my-business/` |
| Other agents with skills | the folder named in their documentation |
| Local models and anything else | anywhere, then say "Read roast-my-business/SKILL.md and follow it" |

</details>

## His full name

Seventy words. He insists on all of them.

<p align="center"><a href="https://kirilldodon2-ux.github.io/roast-my-business/full-name.mp4"><img src="media/full-name.webp" width="320" alt="The demon says his name. Every title pushes the ones before it higher, until a tower of text stands over him. He hits the desk and it falls. Last line: I got liquidated twice. My margins are still better than yours."></a></p>

<p align="center"><a href="https://kirilldodon2-ux.github.io/roast-my-business/full-name.mp4">Watch it with sound</a>, 22 seconds</p>

> Bullrunnimius Whaletradium Stonksmaximus Rugpullius Ebitdagoroth Amortizazel the Liquidated, First of His Ledger, Survivor of Tulip Mania, Father of Compound Interest, Duke of Hostile Takeovers, Rider of the Dead Cat Bounce, Devourer of Exit Liquidity, Buyer of Every Top, Keeper of Lost Seed Phrases, Wearer of Golden Parachutes, Lord of Seven Rented Lambos, Payer in Ninety Business Days, Too Big to Fail, Per My Last Email, Not Financial Advice, Plus Tax.

## What to give him

| | |
| --- | --- |
| Numbers | The orders export and the products export from Shopify, as CSV files. What you spent on ads, postage and fees, if you know it |
| Shop window | The address of your shop, or screenshots from a phone and a computer |
| Posts | The address of your profile, or a screenshot of the last nine posts |

One of the three is enough. No Shopify? He can still roast your website and your posts.

A blog without a shop works as well. He looks at the dates between your posts, at your headlines, and at how long you take to say what a post is about.

## Traders

> **127 trades in thirteen weeks.** Your trading apps made $1,337. You made $323. They slept.

Give him a list of your own finished trades. He counts the fees, the trades after midnight, how long you kept the losers, how often you went back into the same thing, and what is left without your one lucky trade. [See a finished roast](https://kirilldodon2-ux.github.io/roast-my-business/trader.html) and [the same trader after "mercy"](https://kirilldodon2-ux.github.io/roast-my-business/trader-mercy.html). The files are in [examples/trader](skills/roast-my-business/examples/trader).

| Your trades are from | What happens |
| --- | --- |
| A table with time, market, action, amount, price and fee | he reads it |
| Kraken, the "trades" export | he reads it |
| Polymarket | he reads the activity rows, if you already have them as a JSON file. No download was found on its website |
| Kalshi, Binance, Coinbase, meme coins, anything else as CSV | your agent asks you which column is which, and does not guess |

These readers were written from the official pages of each place, checked on 25 December 2026. They have not met a real export yet.

He laughs about what you did. He never says what to buy, sell or hold, he does not know where a price is going, and he will never tell you to win it back. If your losses are large, your agent asks first whether you can live without that money. If you cannot, there are no jokes.

**Never give anybody your seed phrase, private key, API key or password. Him neither.** He works with files and does not want your wallet address.

## Your data

- The scripts run on your computer and open no connection. What you show your AI agent goes wherever your agent sends it.
- The skill tells the agent to leave the orders file to the script. Names and addresses of your customers are left out of every result.
- He never needs a password, a key or a wallet. Do not give him one.

## What he will not do

Roast somebody who did not ask. Joke about your body, health, family or faith. Fake reviews, hidden fees, tax tricks. Ask him and he says: "I am a demon, not an idiot."

This is a summary for decisions and a joke at your expense. It is not bookkeeping, tax advice, investment advice or an audit.

## Try it without your own data

Ostrel & Fenn is not a real shop and Captain Conviction is not a real trader. Claude, an AI, invented them: the shop, its posts, the coins, the markets and every number in the files. The mistakes are very real.

```sh
cd skills/roast-my-business
python3 scripts/count.py examples/orders_export.csv examples/products_export.csv --stock-date 2026-11-29 --shop "Ostrel & Fenn" --postage 7412 --fee-rate 2.9+0.30 --ads 11400 --other Packaging=610 --out examples
python3 scripts/roast.py examples/roast.json --facts examples/facts.json --seen examples/seen.json --out examples/roast.html

python3 scripts/count_trades.py examples/trader/trades.csv --name "Captain Conviction" --from 2026-09-01 --to 2026-11-30 --out examples/trader
python3 scripts/roast.py examples/trader/roast.json --facts examples/trader/facts.json --out examples/trader/roast.html
```

Tests, from the top folder:

```sh
python3 -m unittest discover tests
```

They work out a small shop and a small trader by hand, count 300 random shops and 300 random traders a second time in another way, and feed the scripts broken files, dishonest jokes and bad advice. It has not met a real export yet, not from Shopify and not from a trading place. If yours makes it stumble, open an issue, without your customers' data or your own trades in it.

## Later

Not in this version, maybe in the next one:

- exports from other shop systems and trading places, and a test on real ones
- his voice, for voice assistants
- last month next to this month: what you promised and what you did
- the fixed words on the page in more languages

## Where it comes from

It began as a plain profit report, made after real work on a real online shop. Nobody wanted to read it. So the report got horns.

## License

Free for personal use, study, teaching and noncommercial organizations: [PolyForm Noncommercial 1.0.0](LICENSE). Commercial use, for a business or for clients, needs a license from me: [hello@dodon.one](mailto:hello@dodon.one).

Made by [Kirill Dodon](https://dodon.one/). Also from the same place: [Unwrap My Year](https://github.com/kirilldodon2-ux/unwrap-my-year), [Fly My Doodle](https://github.com/kirilldodon2-ux/fly-my-doodle), [Chalk It](https://github.com/kirilldodon2-ux/chalk-it).
