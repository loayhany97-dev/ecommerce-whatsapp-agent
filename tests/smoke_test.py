"""Smoke test of the 10 tools against a RUNNING backend (python tests/smoke_test.py).

Run on a freshly seeded database: it creates and cancels one order.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tools as t  # noqa: E402

ME = "smoke-test-customer"


def check(label: str, condition: bool) -> None:
    print(("PASS " if condition else "FAIL ") + label)
    if not condition:
        sys.exit(1)


t.clear_customer_cart(ME)
check("list_categories", len(t.list_categories()) >= 1)
kb = t.search_products("Mechanical Keyboard")[0]
mouse = t.search_products("Mouse Gaming")[0]  # word order must not matter
check("search_products (word-based)", "Mouse" in mouse["name"])
check("in_stock_only filter", all(p["stock"] > 0 for p in t.search_products("", in_stock_only=True)))
check("get_product_details", t.get_product_details(kb["id"])["price"] == kb["price"])
check("empty cart", t.get_customer_cart(ME)["is_empty"])
check("checkout empty cart rejected", "error" in t.checkout_cart(ME, "Cairo"))
start_stock = kb["stock"]
t.add_item_to_cart(ME, kb["id"], 1)
t.add_item_to_cart(ME, mouse["id"], 1)
cart = t.get_customer_cart(ME)
check("cart total", cart["total_price"] == round(kb["price"] + mouse["price"], 2))
check("oversell rejected", "error" in t.add_item_to_cart(ME, kb["id"], 10_000))
check("remove_cart_item", "error" not in t.remove_cart_item(cart["items"][1]["id"]))
t.add_item_to_cart(ME, mouse["id"], 1)
order = t.checkout_cart(ME, "Cairo - Maadi")
check("checkout creates order", "id" in order and order["shipping_address"] == "Cairo - Maadi")
check("stock deducted", t.get_product_details(kb["id"])["stock"] == start_stock - 1)
check("cart emptied after checkout", t.get_customer_cart(ME)["is_empty"])
check("track_order", t.track_order(order["id"])["status"] == "pending")
check("cancel_order", t.cancel_order(order["id"])["status"] == "cancelled")
check("stock restored", t.get_product_details(kb["id"])["stock"] == start_stock)
check("double cancel rejected", "error" in t.cancel_order(order["id"]))
check("unknown order", "error" in t.track_order(999_999))
t.add_item_to_cart(ME, kb["id"], 1)
t.clear_customer_cart(ME)
check("clear_customer_cart", t.get_customer_cart(ME)["is_empty"])
print("\nAll tool checks passed.")
