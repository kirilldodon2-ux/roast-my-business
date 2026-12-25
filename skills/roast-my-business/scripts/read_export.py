"""Reads the shop's CSV files and turns them into plain Python objects.

Nothing here does any accounting. The job is to read odd files correctly
and to stop with a clear sentence when a file cannot be trusted.

Customer names, phones and addresses are never looked at. An email is used
only to tell whether two orders came from the same person: it becomes a plain
number right away and is not kept.
"""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

# Currencies that do not have two decimals.
DECIMALS = {"JPY": 0, "KRW": 0, "VND": 0, "CLP": 0, "ISK": 0, "PYG": 0, "UGX": 0, "XAF": 0, "XOF": 0,
            "KWD": 3, "BHD": 3, "OMR": 3, "JOD": 3, "TND": 3,
            "SOL": 3, "BNB": 4, "ETH": 5, "BTC": 6, "XBT": 6}  # trades can be paid in coins


class ReportError(Exception):
    """A problem the shop owner can fix. The message is shown as it is."""


@dataclass
class Line:
    name: str
    sku: str
    quantity: int
    price: int               # one unit, full price, in minor units (cents)
    own_discount: int
    taxable: bool
    needs_shipping: bool


@dataclass
class Order:
    name: str
    currency: str
    status: str
    created: datetime | None
    cancelled: bool
    test: bool
    subtotal: int
    shipping: int
    tax: int
    total: int
    discount: int
    refunded: int
    codes: str
    method: str
    key: str = ""             # name and Shopify Id, because two orders can share a name
    buyer: int | None = None  # 1, 2, 3...: the same number means the same person
    may_email: bool | None = None  # None when the file does not say
    lines: list = field(default_factory=list)


@dataclass
class Item:
    """One variant from the products export or from a small costs file."""
    product: str
    name: str
    sku: str
    cost: int | None = None
    stock: int | None = None
    gift_card: bool = False


# ------------------------------------------------------------------ files

def read_table(path, spelling=None):
    """Returns a list of (row number, {column in lower case: text}).
    spelling, if given, is filled with {column in lower case: as the file writes it}."""
    path = Path(path)
    if not path.is_file():
        raise ReportError(f"File not found: {path}")
    raw = path.read_bytes()
    if raw[:4] == b"PK\x03\x04":
        raise ReportError(f"{path.name} is a spreadsheet or a ZIP, not a CSV. Export it as CSV and try again.")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
    if not text.strip():
        raise ReportError(f"{path.name} is empty.")
    text, skipped = text.lstrip("\r\n"), 0
    if re.match(r"(?i)sep=.\r?\n", text):  # Excel's own first line
        text, skipped = text.split("\n", 1)[1], 1
    first = text.splitlines()[0] if text else ""
    delimiter = max(",;\t", key=first.count)
    try:
        table = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as problem:
        raise ReportError(f"{path.name} cannot be read as a CSV ({problem}). Export it again.") from None
    if not table:
        raise ReportError(f"{path.name} is empty.")
    header = [cell.strip().lower() for cell in table[0]]
    if spelling is not None:
        spelling.update({cell.strip().lower(): cell.strip() for cell in reversed(table[0])})
    rows = []
    for number, cells in enumerate(table[1:], start=2 + skipped):
        if not any(cell.strip() for cell in cells):
            continue
        if any(cell.strip() for cell in cells[len(header):]):
            raise ReportError(f"{path.name}, row {number}: more cells than column names. The file looks damaged.")
        row = {}
        cells = cells + [""] * (len(header) - len(cells))  # some programs cut empty cells at the end
        for column, cell in zip(header, cells):
            if column and column not in row:  # "Phone" is there twice; the first one wins
                row[column] = cell.strip()
        rows.append((number, row))
    if not rows:
        raise ReportError(f"{path.name} has column names but no rows.")
    return rows


def money(text, decimals, where):
    """'1,234.50' -> 123450. Refuses amounts that could be read two ways."""
    clean = re.sub(r"[^\d.,()\-]", "", text or "")
    if not re.search(r"\d", clean):
        if (text or "").strip():
            raise ReportError(f"{where}: '{text}' is not an amount.")
        return 0
    negative = clean.startswith("(") or "-" in clean
    clean = clean.strip("()").replace("-", "")
    if "," in clean and "." in clean:
        thousands = "," if clean.rfind(".") > clean.rfind(",") else "."
        clean = clean.replace(thousands, "").replace(",", ".")
    elif clean.count(".") > 1:
        clean = clean.replace(".", "")
    elif decimals != 3 and re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", clean):
        raise ReportError(f"{where}: '{text}' can be read two ways. Write it like 1234.50.")
    elif "," in clean:
        if re.fullmatch(r"\d+,\d{1,2}", clean):
            clean = clean.replace(",", ".")
        elif re.fullmatch(r"\d{1,3}(,\d{3}){2,}", clean):
            clean = clean.replace(",", "")
        else:
            raise ReportError(f"{where}: '{text}' can be read two ways. Write it like 1234.50.")
    try:
        value = Decimal(clean).scaleb(decimals).quantize(Decimal(1), ROUND_HALF_UP)
    except InvalidOperation:
        raise ReportError(f"{where}: '{text}' is not an amount.") from None
    return -int(value) if negative else int(value)


def whole(text, where):
    try:
        value = Decimal((text or "0").replace(",", "") or "0")
    except InvalidOperation:
        raise ReportError(f"{where}: '{text}' is not a number of items.") from None
    if value != int(value):
        raise ReportError(f"{where}: '{text}' is not a whole number.")
    if value < 0 and "stock" not in where:
        raise ReportError(f"{where}: '{text}' is below zero.")
    return int(value)


def moment(text):
    """Shopify writes '2026-11-27 09:14:03 -0500'. The shop's own clock is kept."""
    text = (text or "").strip()
    for pattern in ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).replace(tzinfo=None)
        except ValueError:
            continue
    return None


# ----------------------------------------------------------------- orders

NEEDED = ["name", "financial status", "currency", "subtotal", "shipping", "taxes", "total", "created at",
          "lineitem quantity", "lineitem name", "lineitem price"]


def read_orders(path):
    """Returns (orders, notes). Notes are sentences about odd things found."""
    rows = read_table(path)
    missing = [column for column in NEEDED if column not in rows[0][1]]
    if missing:
        raise ReportError(f"{Path(path).name} does not look like a Shopify orders export. "
                          f"Missing columns: {', '.join(missing)}.")

    # An order starts at the row that carries its total. The rows under it,
    # with the same name and a blank total, are more products of that order.
    # Two different orders can share a name, so Shopify's Id is part of the key.
    blocks, by_name, current = {}, {}, None
    for number, row in rows:
        name = row["name"] or (current and current[0][1]["name"])
        if not name:
            raise ReportError(f"Row {number}: a product without an order name.")
        if row["total"]:
            current = [(number, row)]
            blocks.setdefault((name, row.get("id", "")), []).append(current)
            by_name[name] = current
        elif name in by_name:
            current = by_name[name]
            current.append((number, row))
        else:
            raise ReportError(f"Row {number}: order {name} has no total. The first row of the order is missing.")

    notes, orders, repeated, people = [], [], [], {}
    for (name, shopify_id), versions in blocks.items():
        if len(versions) > 1:
            repeated.append(name)
        order = build_order(name, versions[-1])
        order.key = f"{name}/{shopify_id}"
        email = versions[-1][0][1].get("email", "").lower()
        order.buyer = people.setdefault(email, len(people) + 1) if email else None
        orders.append(order)
    if repeated:
        notes.append(f"{len(repeated)} orders were in the file more than once. Each was counted once, "
                     f"using its last copy in the file.")
    blank = [order for order in orders if order.status == "refunded" and not order.refunded and order.total]
    for order in blank:
        order.refunded = order.total
    if blank:
        notes.append(f"{len(blank)} refunded orders had no refunded amount. They were counted as refunded in full.")
    unclear = sum(order.status == "partially_refunded" and not order.refunded for order in orders)
    if unclear:
        notes.append(f"{unclear} partly refunded orders do not say how much went back. No refund was taken off them.")
    bare = [order for order in orders if not order.lines]
    for order in bare:
        order.lines.append(Line("Orders without a product name", "", 1, order.subtotal, 0, True, order.shipping > 0))
    if bare:
        notes.append(f"{len(bare)} orders list no products. Their sales are counted, their product cost is unknown.")
    return orders, notes


def build_order(name, rows):
    number, head = rows[0]
    currency = head["currency"].upper()
    if not currency:
        raise ReportError(f"Row {number}: order {name} has no currency.")
    decimals = DECIMALS.get(currency, 2)

    def amount(column):
        return money(head.get(column, ""), decimals, f"Row {number}, {column}")

    method = head.get("payment method", "")
    tags = [tag.strip().lower() for tag in head.get("tags", "").split(",")]
    order = Order(
        name=name, currency=currency, status=head["financial status"].lower().replace(" ", "_"),
        created=moment(head["created at"]), cancelled=bool(head.get("cancelled at")),
        test="bogus" in method.lower() or "test" in tags,
        subtotal=amount("subtotal"), shipping=amount("shipping"), tax=amount("taxes"), total=amount("total"),
        discount=amount("discount amount"), refunded=amount("refunded amount"),
        codes=head.get("discount code", ""), method=method,
        may_email={"yes": True, "true": True, "no": False, "false": False}.get(head.get("accepts marketing", "").lower()))
    for number, row in rows:
        if not row["lineitem name"] and not row["lineitem quantity"]:
            continue
        order.lines.append(Line(
            name=row["lineitem name"], sku=row.get("lineitem sku", ""),
            quantity=whole(row["lineitem quantity"], f"Row {number}, lineitem quantity"),
            price=money(row["lineitem price"], decimals, f"Row {number}, lineitem price"),
            own_discount=money(row.get("lineitem discount", ""), decimals, f"Row {number}, lineitem discount"),
            taxable=row.get("lineitem taxable", "").lower() != "false",
            needs_shipping=row.get("lineitem requires shipping", "").lower() != "false"))
    return order


# ------------------------------------------------------- products and costs

# Current Shopify names first, then the names used by older exports and by
# simple costs files that people write by hand.
COLUMNS = {
    "handle": ["url handle", "handle"],
    "title": ["title", "product", "name"],
    "sku": ["sku", "variant sku"],
    "option1": ["option1 value"], "option2": ["option2 value"], "option3": ["option3 value"],
    "cost": ["cost per item", "cost"],
    "stock": ["inventory quantity", "variant inventory qty", "stock"],
    "tracker": ["inventory tracker", "variant inventory tracker"],
    "gift": ["gift card"],
}


def read_products(path, currency):
    """Reads a Shopify products export or a costs file with SKU and Cost."""
    rows = read_table(path)
    decimals = DECIMALS.get(currency, 2)
    present = rows[0][1]
    column = {key: next((name for name in names if name in present), None) for key, names in COLUMNS.items()}
    if not column["cost"] or not (column["sku"] or column["title"]):
        raise ReportError(f"{Path(path).name} needs a 'Cost per item' column and a 'SKU' or 'Title' column.")

    def cell(row, key):
        return row.get(column[key], "") if column[key] else ""

    items, titles, gifts = [], {}, {}
    for number, row in rows:
        handle = cell(row, "handle")
        title = cell(row, "title") or titles.get(handle, "")
        if handle:  # only the first row of a product carries its title
            titles.setdefault(handle, title)
            gifts.setdefault(handle, cell(row, "gift").lower() == "true")
        options = [cell(row, key) for key in ("option1", "option2", "option3")]
        options = [value for value in options if value and value != "Default Title"]
        sku, cost, stock = cell(row, "sku"), cell(row, "cost"), cell(row, "stock")
        if not (sku or title) or not (sku or cost or stock or options):
            continue  # a row that only holds one more picture
        tracked = not column["tracker"] or bool(cell(row, "tracker"))
        items.append(Item(
            product=title, sku=sku, name=f"{title} - {' / '.join(options)}" if options else title,
            cost=money(cost, decimals, f"{Path(path).name}, row {number}, cost") if cost else None,
            stock=whole(stock, f"{Path(path).name}, row {number}, stock") if stock and tracked else None,
            gift_card=gifts.get(handle, False)))
    return items
