"""Builds small Shopify-like exports for the tests."""
import csv
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "roast-my-business"
sys.path.insert(0, str(SKILL / "scripts"))

COLUMNS = ["Name", "Email", "Financial Status", "Accepts Marketing", "Currency", "Subtotal", "Shipping", "Taxes", "Total",
           "Discount Code", "Discount Amount", "Created at", "Lineitem quantity", "Lineitem name", "Lineitem price",
           "Lineitem sku", "Lineitem requires shipping", "Lineitem taxable", "Cancelled at", "Payment Method",
           "Refunded Amount", "Id", "Tags", "Lineitem discount"]
FOLDER = Path(tempfile.mkdtemp(prefix="roast-test-"))


def order(name, lines, total, **more):
    """lines: [(product name, quantity, price)]. Returns the rows of one order."""
    head = {"Name": name, "Email": f"{name.strip('#')}@example.com", "Financial Status": "paid", "Currency": "USD",
            "Subtotal": "" if "Subtotal" in more else sum(q * float(str(p).replace(",", "")) for _, q, p in lines if p != "ten"), "Shipping": 0, "Taxes": 0, "Total": total,
            "Created at": "2026-10-05 10:00:00 -0400", "Payment Method": "Shopify Payments", "Refunded Amount": 0,
            "Id": "9" + name.strip("#")}
    head.update({key.replace("_", " "): value for key, value in more.items()})
    rows = []
    for i, (product, quantity, price) in enumerate(lines):
        row = dict(head) if i == 0 else {"Name": name, "Email": head["Email"]}
        row.update({"Lineitem name": product, "Lineitem quantity": quantity, "Lineitem price": price, "Lineitem sku": product})
        rows.append(row)
    return rows


def orders_file(*blocks, name="orders.csv", delimiter=","):
    path = FOLDER / name
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS, restval="", delimiter=delimiter)
        writer.writeheader()
        for block in blocks:
            writer.writerows(block)
    return path


def text_file(name, text, encoding="utf-8"):
    path = FOLDER / name
    path.write_bytes(text.encode(encoding))
    return path


def costs_file(name="costs.csv", **costs):
    return text_file(name, "SKU,Title,Cost\n" + "".join(f"{sku},{sku},{cost}\n" for sku, cost in costs.items()))
