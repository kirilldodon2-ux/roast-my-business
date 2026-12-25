# The two files you write

Both go into the results folder, next to `facts.json`. Complete examples: `examples/seen.json` and `examples/roast.json`.

## seen.json: what you saw

```json
{
  "seen": [
    {
      "id": "first_screen",
      "part": "window",
      "source": "pictures/shop-phone.jpg",
      "saw": "First screen on a phone: a box asking for an email covers it. 0 products and 0 prices are visible."
    }
  ]
}
```

- `id`: a short name of your own. It must differ from the ids in `facts.json`.
- `part`: `window` or `posts`.
- `source`: the picture you looked at, as a path from the results folder (`../posts.png` is fine), or the full address of the public page. It may be the whole screenshot. Only pictures named in `roast.json` get onto the page.
- `saw`: what is there, with every number you want to use later. No jokes and no opinions here.

## roast.json: what the demon says

| Field | What | Longest |
| --- | --- | --- |
| `level` | 1 Be gentle, 2 Roast me, 3 Punish me | |
| `from` | ids of the findings behind the headline and the first lines | |
| `headline` | the worst true thing about the shop | 70 characters |
| `lede` | two to five short sentences under it | 260 |
| `bars` | two or three amounts drawn as bars, or `[]` | |
| `items` | 3 to 9 questions, see below | |
| `ideas` | up to three: `from`, `name` (20), `text` (330) | |
| `right` | the one thing done right: `from`, `text` (330) | |
| `can_afford` | only for a trader with large losses: `true` after the owner clearly said that this is money they can live without. See [trades.md](trades.md) | |
| `note` | an extra line at the very end, optional. Its numbers may only come from `basics` | 200 |

`bars` takes names from `amounts` in `facts.json`: `money_in`, `products`, `postage`, `fees`, `ads`, `refunds`, `discounts`, `before_ads`, `earned`. For a trader: `traded`, `fees` ("Your apps"), `won`, `lost`, `earned`. An amount below zero cannot be a bar.

Each question:

| Field | What | Longest |
| --- | --- | --- |
| `from` | ids of the findings it stands on | |
| `shown` | what the shop is proud of. It gets crossed out | 34 characters |
| `true` | what is really there. It gets the red pen | 16 |
| `fact` | the finding and the joke | 330 |
| `ask` | one question with a question mark, then a sting if you have one | 130 |
| `picture` | optional, see below | |

The questions come out in your order, sorted into three parts: numbers, shop window, posts. One id from the window or the posts in `from` moves a question into that part.

`picture` is `{"file", "alt", "crop", "mark"}`. `alt` describes it for people who cannot see it. `crop` is the piece to show and `mark` is where the pen goes, both as `[left, top, width, height]`, parts of the whole picture from 0 to 1. For a question, crop to a piece about as wide as it is high, so that its words stay readable. `crop` only hides the rest, the whole picture stays inside the page.

## What the script checks

- Every number in the text is in the findings named in `from`, or in `basics`. Figures and words from eleven up both count. Small words like "three" do not, so check those yourself.
- `basics` may be named in `from` too.
- `$1,661` and `1661` are the same number. `$1,661` and `$1,660.59` are not: use the way it is written in the findings.
- Every id exists, every picture is there, no email addresses, nothing too long, strong words only on level 3.
- For a trader: nothing that sounds like advice, a forecast or a call to win it back, and no wallet address.
- It cannot check meaning. "You lost" in front of a number that was earned goes through. That is why it prints every joke next to its facts at the end: read them.
