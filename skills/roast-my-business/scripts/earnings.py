"""Works out what the shop earned. Every amount is a whole number of cents.

The rules, in the order they are applied to one order:
  1. Goods, delivery and tax are separated. Tax is never income.
  2. The discount is what is missing between full prices and the subtotal.
  3. The refund is taken off the product it belongs to, if that is clear,
     and spread over the whole order if it is not.
  4. The order carries the cost of its goods, its postage and its payment fee.
Ads and other shared costs are taken off at the end, once, for the whole shop.
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from read_export import ReportError

PAID = {"paid", "partially_refunded", "refunded"}
NOT_PAID = {"pending", "authorized", "partially_paid", "voided", "expired", "unpaid"}
# Ways to pay that cost no card fee. "Cash App" is a card-like payment and does cost one.
NO_FEE = re.compile(r"\b(cash(?! ?app)|bank|money order|manual|gift[_ ]card|cheque|check)\b", re.I)


@dataclass
class Costs:
    """What the owner told us beyond the exports. None means 'not given'."""
    postage_total: int | None = None
    postage_per_order: int | None = None
    fees_total: int | None = None
    fee_percent: Decimal | None = None
    fee_fixed: int = 0
    ads: int | None = None
    other: list = field(default_factory=list)      # [(label, amount)]
    refunded_goods_resold: bool = False


@dataclass
class Product:
    name: str
    units: int = 0
    full_price: int = 0
    discounts: int = 0
    tax_inside: int = 0
    refunds: int = 0
    delivery_paid: int = 0
    extra: int = 0
    cost: int = 0
    cost_known: bool = True
    postage: int = 0
    fees: int = 0

    @property
    def sales(self):
        return self.full_price - self.discounts - self.tax_inside - self.refunds

    @property
    def earned(self):
        return self.sales + self.delivery_paid + self.extra - self.cost - self.postage - self.fees


def share(total, weights):
    """Splits an amount by weights so that the parts add up to it exactly."""
    if not weights:
        return []
    if sum(weights) <= 0:
        weights = [1] * len(weights)
    whole, size = sum(weights), abs(total)
    parts = [size * weight // whole for weight in weights]
    by_remainder = sorted(range(len(weights)), key=lambda i: (-(size * weights[i] % whole), i))
    for i in by_remainder[:size - sum(parts)]:
        parts[i] += 1
    return parts if total >= 0 else [-part for part in parts]


# -------------------------------------------------------------- one order

@dataclass
class Settled:
    """One order after tax, discount and refund are put in their places."""
    order: object
    full: list            # per line, full price
    goods: list           # per line, after discount, without tax
    tax_inside: list      # per line, tax that was hidden in the price
    delivery: int
    tax: int
    extra: int            # tips, duties, rounding: in the total, not in the other columns
    back_goods: list
    back_delivery: int
    back_tax: int
    back_extra: int
    units_back: list      # per line; units known to have been refunded in full
    adds_up: bool
    tax_included: bool


def settle(order, usually_included=False):
    full = [line.price * line.quantity for line in order.lines]
    goods_total, tax_included, adds_up = read_totals(order, sum(full), usually_included)
    extra = order.total - goods_total - order.shipping - (0 if tax_included else order.tax)

    # Discounts written on a line stay on that line, the rest is spread by value.
    discount = sum(full) - goods_total
    own = [line.own_discount for line in order.lines]
    if not 0 <= sum(own) <= discount:
        own = [0] * len(own)
    left = [price - mine for price, mine in zip(full, own)]
    goods = [value - part for value, part in zip(left, share(discount - sum(own), left))]

    tax_inside, delivery = [0] * len(goods), order.shipping
    if tax_included and order.tax:
        *tax_lines, tax_delivery = share(order.tax, [
            value if line.taxable else 0 for value, line in zip(goods, order.lines)] + [order.shipping])
        tax_inside, delivery = tax_lines, order.shipping - tax_delivery
        goods = [value - tax for value, tax in zip(goods, tax_inside)]

    settled = Settled(order, full, goods, tax_inside, delivery, order.tax, extra,
                      [0] * len(goods), 0, 0, 0, [0] * len(goods), adds_up, tax_included)
    take_refund(settled)
    return settled


def read_totals(order, full, usually_included):
    """Shops with tax inside the price and shops with tax on top export the
    same columns. The sum tells them apart, order by order. An order that does
    not add up is read the way most orders of this shop are."""
    after, before = order.subtotal, order.subtotal - order.discount
    for goods, tax_included in ((after, False), (after, True), (before, False), (before, True)):
        if goods == before != after and order.subtotal != full:
            continue
        if abs(goods + order.shipping + (0 if tax_included else order.tax) - order.total) <= 1:
            return goods, tax_included, True
    return after, usually_included and order.tax > 0, False


def take_refund(settled):
    order, goods = settled.order, settled.goods
    refund = min(order.refunded, order.total)
    if refund <= 0:
        return
    if refund == order.total:
        settled.back_goods, settled.back_delivery = list(goods), settled.delivery
        settled.back_tax, settled.back_extra = order.tax, settled.extra
        settled.units_back = [line.quantity for line in order.lines]
        return

    # Is the refund exactly the price of one product in this order?
    tax_on_goods = share(order.tax, [value if line.taxable else 0 for value, line in zip(goods, order.lines)])
    matches = {}
    for i, line in enumerate(order.lines):
        for units in range(1, line.quantity + 1):
            net = round_part(goods[i], units, line.quantity)
            tax = round_part(settled.tax_inside[i] if settled.tax_included else tax_on_goods[i], units, line.quantity)
            for with_tax in ((tax,) if settled.tax_included else (tax, 0)):
                if net and abs(net + with_tax - refund) <= 1:
                    matches.setdefault(i, (units, refund - with_tax, with_tax))
    if len(matches) == 1:
        (i, (units, net, tax)), = matches.items()
        settled.back_goods[i], settled.back_tax, settled.units_back[i] = net, tax, units
        return

    parts = share(refund, goods + [settled.delivery, order.tax, max(settled.extra, 0)])
    settled.back_goods = parts[:-3]
    settled.back_delivery, settled.back_tax, settled.back_extra = parts[-3:]


def round_part(amount, units, quantity):
    return int((Decimal(amount) * units / quantity).quantize(Decimal(1), ROUND_HALF_UP))


# --------------------------------------------------------------- the shop

def work_out(orders, items, costs, currency=None, start=None, end=None, stock_date=None):
    """Returns a dictionary with everything the page shows."""
    tests = [o for o in orders if o.test]
    real = [o for o in orders if not o.test]
    if start or end:
        if any(o.created is None for o in real):
            raise ReportError("Some orders have no readable date, so a period cannot be cut out.")
        real = [o for o in real if (not start or o.created.date() >= start) and (not end or o.created.date() <= end)]
    if not real:
        raise ReportError("There are no real orders in this file for this period.")
    currency = currency or Counter(o.currency for o in real).most_common(1)[0][0]
    foreign = [o for o in real if o.currency != currency]
    own = [o for o in real if o.currency == currency]
    strange = sorted({o.status for o in own} - PAID - NOT_PAID)
    cancelled = [o for o in own if o.cancelled]
    waiting = [o for o in own if not o.cancelled and o.status not in PAID]
    counted = [settle(o) for o in own if not o.cancelled and o.status in PAID]
    votes = Counter(s.tax_included for s in counted if s.adds_up and s.order.tax)
    if votes[True] > votes[False]:
        counted = [s if s.adds_up else settle(s.order, True) for s in counted]
    if not counted:
        raise ReportError(f"There are no paid orders in {currency} in this file.")

    finder = Finder(items)
    fees = payment_fees(costs, [s.order for s in counted], [o for o in cancelled if o.status in PAID])
    shipped = [any(line.needs_shipping for line in s.order.lines) for s in counted]
    postage = postage_by_order(costs, shipped)

    # Without a postage bill, delivery money must not make a product look good. It stays apart from the products.
    postage_known = costs.postage_total is not None or costs.postage_per_order is not None

    products, gift_cards, loose_fees = {}, 0, sum(fees[o.key] for o in cancelled if o.key in fees)
    loose = Counter()  # delivery, tips and postage on orders that hold nothing but gift cards
    stock_units, sold_units, days, codes = Counter(), Counter(), defaultdict(lambda: [0, 0, 0]), defaultdict(lambda: [0, 0, 0, 0])
    tax_collected = resold_value = 0
    dates = [s.order.created.date() for s in counted if s.order.created]
    last_day = end or max(dates, default=None)
    first_day = start or min(dates, default=None)
    window = min(28, (last_day - first_day).days + 1) if dates else 0  # days used for "how long will it last"

    for s, order_postage in zip(counted, postage):
        order = s.order
        found = [finder.find(line) for line in order.lines]
        is_gift = [bool(item and item.gift_card) for item in found]
        ships = [line.quantity if line.needs_shipping and not gift else 0 for line, gift in zip(order.lines, is_gift)]
        plain = [line.quantity if not gift else 0 for line, gift in zip(order.lines, is_gift)]
        by_units = ships if sum(ships) else plain
        by_value = [value if not gift else 0 for value, gift in zip(s.goods, is_gift)] if not all(is_gift) else s.goods
        delivery_here = s.delivery - s.back_delivery
        apart = not postage_known and not all(is_gift)
        if apart:
            loose["delivery"] += delivery_here
        if all(is_gift):
            loose.update(delivery=s.delivery - s.back_delivery, extra=s.extra - s.back_extra, postage=order_postage)
        parts = zip(order.lines, found, is_gift, s.full, s.goods, s.tax_inside, s.back_goods, s.units_back,
                    share(0 if apart else delivery_here, by_units), share(s.extra - s.back_extra, by_value),
                    share(order_postage, by_units), share(fees.get(order.key, 0), s.goods))
        income = result = delivery_here if apart else 0
        if all(is_gift):
            income = s.delivery - s.back_delivery + s.extra - s.back_extra
            result = income - order_postage
        for line, item, gift, full, goods, tax, back, units_back, delivery, extra, post, fee in parts:
            if gift:  # money held for the customer, not a sale yet
                gift_cards += goods - back
                loose_fees += fee
                result -= fee
                continue
            name = item.product if item and item.product else line.name
            product = products.setdefault(name, Product(name))
            unit_cost = item.cost if item else None
            kept_units = line.quantity - (units_back if costs.refunded_goods_resold else 0)
            cost = (unit_cost or 0) * kept_units
            if unit_cost is None and line.quantity:
                product.cost_known = False
            resold_value += (unit_cost or 0) * units_back
            product.units += line.quantity
            product.full_price += full
            product.discounts += full - goods - tax
            product.tax_inside += tax
            product.refunds += back
            product.delivery_paid += delivery
            product.extra += extra
            product.cost += cost
            product.postage += post
            product.fees += fee
            income += goods - back + delivery + extra
            result += goods - back + delivery + extra - cost - post - fee
            if item and last_day and order.created and order.created.date() > last_day - timedelta(days=window):
                stock_units[id(item)] += line.quantity
            if item:
                sold_units[id(item)] += line.quantity
        tax_collected += order.tax - s.back_tax
        if order.created:
            days[order.created.date()][0] += income
            days[order.created.date()][1] += result
            days[order.created.date()][2] += 1
        for code in {c.strip().upper() for c in order.codes.split(",") if c.strip()} or {""}:
            entry = codes[code]
            entry[0] += 1
            entry[1] += income
            entry[2] += result
            entry[3] += sum(s.full) - sum(s.goods) - sum(s.tax_inside)
    for order in cancelled:
        if order.key in fees and order.created:
            days[order.created.date()][1] -= fees[order.key]

    every = list(products.values())

    def total(name):
        return sum(getattr(product, name) for product in every)

    money_in = total("sales") + total("delivery_paid") + total("extra") + loose["delivery"] + loose["extra"]
    loose_fees += fees.get(None, 0)  # fees that belong to no order
    before_shared = total("earned") - loose_fees + loose["delivery"] + loose["extra"] - loose["postage"]
    shared = (costs.ads or 0) + sum(amount for _, amount in costs.other)
    return {
        "currency": currency, "start": first_day,
        "end": last_day, "costs": costs,
        "full_price": total("full_price"), "discounts": total("discounts"), "tax_inside": total("tax_inside"),
        "refunds": total("refunds"), "delivery_paid": total("delivery_paid") + loose["delivery"],
        "extra": total("extra") + loose["extra"],
        "money_in": money_in, "goods_cost": total("cost"),
        "postage": sum(postage) if postage_known else None,
        "fees": sum(fees.values()) if costs.fees_total is not None or costs.fee_percent is not None else None,
        "ads": costs.ads, "other": costs.other,
        "before_shared": before_shared, "earned": before_shared - shared,
        "products": sorted(every, key=lambda p: (-p.earned, p.name)),
        "no_cost": sorted((p for p in every if not p.cost_known), key=lambda p: -p.sales),
        "days": dict(days), "codes": {code: tuple(entry) for code, entry in codes.items()},
        "stock": running_out(items, stock_units, last_day, window, stock_date), "stock_date": stock_date,
        "has_stock": any(item.stock is not None for item in items),
        "asleep": [(item.name, item.stock, item.cost) for item in items
                   if (item.stock or 0) > 0 and not sold_units[id(item)] and not item.gift_card],
        "people": people(counted), "stock_days": window,
        "orders": len(counted), "units": total("units"), "shipped_orders": sum(shipped),
        "free_delivery": sum(ships and s.order.shipping == 0 for ships, s in zip(shipped, counted)),
        "tax_collected": tax_collected, "gift_cards": gift_cards, "loose_fees": loose_fees, "resold_value": resold_value,
        "tests": len(tests), "cancelled": len(cancelled),
        "cancelled_kept": sum(max(o.total - o.refunded, 0) for o in cancelled if o.status in PAID),
        "waiting": len(waiting), "waiting_total": sum(o.total for o in waiting if o.status not in ("voided", "expired")),
        "strange": strange, "foreign": dict(Counter(o.currency for o in foreign)),
        "tax_included": sum(s.tax_included and s.order.tax > 0 for s in counted),
        "not_adding_up": [s.order.name for s in counted if not s.adds_up],
        "over_refunded": [s.order.name for s in counted if s.order.refunded > s.order.total],
        "no_date": sum(s.order.created is None for s in counted),
    }


class Finder:
    """Finds the product of an order line: by SKU first, then by its name."""

    def __init__(self, items):
        self.by_sku, self.by_name = {}, {}
        for item in items:
            for table, key in ((self.by_sku, item.sku.lower()), (self.by_name, item.name.lower())):
                if key:
                    known = table.setdefault(key, item)
                    if known is not item and known.cost != item.cost:
                        table[key] = Conflict(known)

    def find(self, line):
        return self.by_sku.get(line.sku.lower()) or self.by_name.get(line.name.lower())


class Conflict:
    """The same SKU has two different costs, so its cost is not known."""

    def __init__(self, item):
        self.product, self.name, self.sku = item.product, item.name, item.sku
        self.cost, self.stock, self.gift_card = None, None, item.gift_card


def payment_fees(costs, counted, cancelled):
    """Card fees are kept by the payment company even when an order is
    refunded or cancelled, so cancelled orders that were paid carry them too."""
    charged = [o for o in counted + cancelled
               if o.total > 0 and not all(NO_FEE.search(part) for part in re.split(r"[+,]", o.method))]
    if costs.fees_total is not None:
        if not charged:
            return {None: costs.fees_total}
        return dict(zip([o.key for o in charged], share(costs.fees_total, [o.total for o in charged])))
    if costs.fee_percent is None:
        return {}
    return {o.key: int((o.total * costs.fee_percent / 100).quantize(Decimal(1), ROUND_HALF_UP)) + costs.fee_fixed
            for o in charged}


def postage_by_order(costs, shipped):
    if costs.postage_per_order is not None:
        return [costs.postage_per_order if ships else 0 for ships in shipped]
    if costs.postage_total is not None:
        return share(costs.postage_total, [int(ships) for ships in shipped])
    return [0] * len(shipped)


def running_out(items, units, last_day, window, stock_date):
    """How long each variant lasts at the pace of the last 28 days, or of the whole file if it is shorter.
    The days start when the products file was exported. Without that day there is no date, only a number of days."""
    rows, on_shelf = [], Counter()
    for item in items:
        on_shelf[item.product] += max(item.stock or 0, 0)
    for item in items:
        sold = units[id(item)]
        if item.stock is None or not sold or not last_day:
            continue
        days = max(item.stock, 0) * window // sold
        rows.append({"name": item.name, "product": item.product, "stock": item.stock, "per_week": sold * 7 / window,
                     "days": days, "date": stock_date + timedelta(days=days) if stock_date else None,
                     "others": on_shelf[item.product] - max(item.stock, 0)})
    return sorted(rows, key=lambda row: (row["days"], -row["per_week"]))


def people(counted):
    """How many different buyers there were and how many of them bought again."""
    times = Counter(s.order.buyer for s in counted if s.order.buyer is not None)
    may_email = {s.order.buyer for s in counted if s.order.buyer is not None and s.order.may_email}
    return {"known": len(times), "back": sum(n > 1 for n in times.values()), "may_email": len(may_email) if any(s.order.may_email is not None for s in counted) else None,
            "unknown_orders": sum(s.order.buyer is None for s in counted)}
