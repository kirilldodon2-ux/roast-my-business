"""Small helpers that turn numbers and dates into plain English."""
import re
from decimal import Decimal, ROUND_HALF_UP

from read_export import DECIMALS

SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "CA$", "AUD": "A$", "NZD": "NZ$", "JPY": "¥", "INR": "₹"}
CENTS = {"USD": ("cents", "dollar"), "CAD": ("cents", "dollar"), "AUD": ("cents", "dollar"), "NZD": ("cents", "dollar"),
         "EUR": ("cents", "euro"), "GBP": ("pence", "pound")}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


class Money:
    """Writes amounts in one currency. A loss gets a real minus sign."""

    def __init__(self, currency):
        self.currency = currency
        self.decimals = DECIMALS.get(currency, 2)
        self.symbol = SYMBOLS.get(currency, currency + "\u00a0")

    def _write(self, amount, places):
        value = Decimal(abs(amount)).scaleb(-self.decimals)
        value = value.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
        sign = "\u2212" if amount < 0 and value else ""
        return f"{sign}{self.symbol}{value:,}"

    def full(self, amount):
        """With cents, for the statement."""
        return self._write(amount, self.decimals)

    def round(self, amount):
        """Without cents, for reading. Small amounts keep them."""
        return self._write(amount, 0 if abs(amount) >= 20 * 10 ** self.decimals else self.decimals)

    def short(self, amount):
        """For the axis of a chart: $4,000 or $20K."""
        units = abs(amount) // 10 ** self.decimals
        text = f"{units:,}" if units < 10000 else f"{units / 1000:g}K" if units < 10 ** 6 else f"{units / 10 ** 6:g}M"
        symbol = self.symbol if len(self.symbol) <= 2 else ""
        return ("\u2212" if amount < 0 else "") + symbol + text

    def out_of_each(self, part, whole):
        """'12 cents of every dollar', or '12 of every 100 PLN'."""
        hundredths = int((Decimal(part) * 100 / whole).quantize(Decimal(1), ROUND_HALF_UP))
        small, big = CENTS.get(self.currency, (None, None))
        if not small:
            return f"{hundredths} of every 100 {self.currency}"
        if hundredths == 1:
            small = {"cents": "cent", "pence": "penny"}[small]
        return f"{hundredths} {small} of every {big}"


def count(number, word, plural=None):
    return f"{number:,} {word if number == 1 else plural or word + 's'}"


def day(date, year=False):
    return f"{date.day} {MONTHS[date.month - 1]}" + (f" {date.year}" if year else "")


def period(start, end):
    if start == end:
        return day(end, year=True)
    return f"{day(start, year=start.year != end.year)} to {day(end, year=True)}"


def listing(parts):
    """'a, b and c'"""
    parts = list(parts)
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def variant(name):
    """'Walnut Board - Large' reads better as 'Walnut Board, Large'.
    A size such as '28 cm' is kept on one line."""
    return re.sub(r"(\d) (?=[a-zA-Z]{1,3}\b)", "\\1\u00a0", name.replace(" - ", ", ", 1))
