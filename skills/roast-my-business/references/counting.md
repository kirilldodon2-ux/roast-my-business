# How the shop is counted

`scripts/count.py` does the counting. Python 3.10 or newer, standard library only. It works on this computer, opens no connection and never writes into the owner's files.

## The files

**Orders** (needed): Shopify admin, Orders, Export, as a CSV file. Used columns: Name, Email, Financial Status, Currency, Subtotal, Shipping, Taxes, Total, Discount Code, Discount Amount, Created at, Accepts Marketing, Lineitem quantity, Lineitem name, Lineitem price, Lineitem sku, Lineitem requires shipping, Cancelled at, Payment Method, Refunded Amount, Id, Tags. An email only tells whether two orders came from the same person. It is never kept or printed.

**Products** (better with it): Shopify admin, Products, Export. Used: Title, options, SKU, Cost per item, Inventory quantity, Gift card. A small CSV with the columns `SKU` and `Cost` works too.

Files from another shop system work only when their columns are renamed to the ones above. Show the owner which column became which before you count.

## The options

| Option | What it is |
| --- | --- |
| `--shop "Name"` | name printed on the pages |
| `--out roast` | folder for the results |
| `--from 2026-09-01 --to 2026-11-30` | only these days |
| `--stock-date 2026-11-29` | the day the products file was exported. Needed for every date on which something runs out |
| `--currency EUR` | count orders in this currency. Others are left out and named |
| `--ads 11400` | ads for the period |
| `--postage 7412` or `--postage-per-order 5.90` | what posting cost the shop |
| `--fees 1856` or `--fee-rate 2.9+0.30` | payment fees, as a sum or as a rate |
| `--other "Packaging=610"` | any other cost, can be repeated |
| `--refunded-goods-resold` | refunded goods went back on the shelf in good condition |

The bills must cover the same days as the orders. Ask, if you are not sure.

## The rules

- **Counted:** paid, partly refunded and refunded orders. **Left out:** test orders, unpaid orders, and cancelled orders, except for the fee their payment cost.
- **Tax** belongs to the tax office. It is in no figure. The script finds out for each order whether the prices include tax.
- **Gift cards** are money owed in goods, not income.
- **A refund** is taken off its order, on the day of the order. When the sum matches one product, it is taken off that product. When not, it is spread over the order.
- **Refunded goods** count as lost, unless the owner says otherwise.
- **Product costs** are today's costs from the products file. A product without a cost, or with two different costs for one SKU, is **unknown, never zero**.
- **Postage** is the same for every posted order, then split by the number of items. Without a postage bill the delivery money customers paid is kept apart from the products, so that it does not make a product look good.
- **Fees** are not returned on refunds or cancellations. Cash, bank transfer and gift cards cost none.
- **Ads and other costs** belong to the whole period and are not split by product, week or code. That is why those findings say "before ads".
- **How long the stock lasts** follows the pace of the last 28 days, or of the whole file when it is shorter. It starts on the day the products file was exported, `--stock-date`. Without that day there is a number of days and no date.

`how_sure` in `facts.json` says how far to trust the profit: `known`, `at most` (postage or fees are missing, or a twentieth or more of the sales has no cost behind it) or `nothing` (no cost at all). Never let the demon claim more than that.

## The findings

The script reports a finding only when the numbers carry it: `ads`, `came_back`, `busiest_week`, `code_…`, `refunds_…`, `loss_…`, `delivery`, `no_postage`, `no_cost`, `stock_…`, `asleep`, `unpaid`, `not_returned`, `right` and `loyal`. The last two are good news. They come sorted by the money at stake, which is an estimate used only for sorting. Do not quote it.

It says what happened, not why. "People sent it back" is in the file. "It leaks" is not: ask. `asleep` may be new stock: ask when it came.

This is a summary for decisions. It is not bookkeeping, tax advice or an audit.
