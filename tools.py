"""The 10 agent tools. Each wraps one backend endpoint over HTTP.

Docstrings and type hints are used by the google-genai SDK to build the
function-calling schema automatically, so keep them accurate.
All tools return JSON-serialisable data; failures return {"error": "..."}.
"""
import os
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv()
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 10


def _call(method: str, path: str, **kwargs):
    """Perform an HTTP call and normalise errors into {"error": ...}."""
    try:
        resp = requests.request(method, f"{BACKEND_URL}{path}", timeout=TIMEOUT, **kwargs)
    except requests.RequestException as exc:
        return {"error": f"Backend unreachable: {exc}"}
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except ValueError:
            detail = resp.text
        return {"error": str(detail), "status_code": resp.status_code}
    return resp.json()


def list_categories() -> list:
    """List all store categories (id, name, description)."""
    return _call("GET", "/categories")


def search_products(
    keyword: str = "", category_id: Optional[int] = None, in_stock_only: bool = False
) -> list:
    """Search products by keyword (English product name words) and/or category.

    Matching is word-based and order-independent, so "Mouse Gaming" finds
    "Wireless Gaming Mouse". Always use this before quoting a price or stock.

    Args:
        keyword: Words to look for in the product name/description, in English,
            e.g. "Mechanical Keyboard". Empty string lists everything.
        category_id: Restrict results to this category id.
        in_stock_only: If true, return only products with stock > 0.

    Returns:
        A list of products with id, name, price, stock and in_stock flag.
    """
    params = {"in_stock_only": in_stock_only, "limit": 100}
    if category_id is not None:
        params["category_id"] = category_id
    products = _call("GET", "/products", params=params)
    if isinstance(products, dict):  # error
        return products
    tokens = keyword.lower().split()
    if tokens:
        hay = lambda p: f"{p['name']} {p.get('description') or ''}".lower()
        strict = [p for p in products if all(t in hay(p) for t in tokens)]
        products = strict or [p for p in products if any(t in hay(p) for t in tokens)]
    for p in products:
        p["in_stock"] = p["stock"] > 0
    return products


def get_product_details(product_id: int) -> dict:
    """Get full details (price, description, remaining stock) of one product.

    Args:
        product_id: The product's numeric id.
    """
    return _call("GET", f"/products/{product_id}")


def get_customer_cart(customer_name: str) -> dict:
    """Show the customer's shopping cart lines and total.

    Args:
        customer_name: The customer's WhatsApp ID given in the system prompt.
    """
    cart = _call("GET", f"/cart/{customer_name}")
    if "error" not in cart:
        cart["is_empty"] = not cart["items"]
    return cart


def add_item_to_cart(customer_name: str, product_id: int, quantity: int = 1) -> dict:
    """Add a product to the customer's cart (stock is verified by the backend).

    Args:
        customer_name: The customer's WhatsApp ID given in the system prompt.
        product_id: Numeric id of the product to add.
        quantity: Units to add (default 1).
    """
    return _call("POST", "/cart/items", json={
        "customer_name": customer_name, "product_id": product_id, "quantity": quantity})


def remove_cart_item(item_id: int) -> dict:
    """Remove one line from the cart by its cart item id (the `id` of a line from get_customer_cart).

    Args:
        item_id: The cart line id, NOT the product id.
    """
    return _call("DELETE", f"/cart/items/{item_id}")


def clear_customer_cart(customer_name: str) -> dict:
    """Empty the customer's whole cart.

    Args:
        customer_name: The customer's WhatsApp ID given in the system prompt.
    """
    return _call("DELETE", f"/cart/{customer_name}")


def checkout_cart(customer_name: str, shipping_address: str) -> dict:
    """Place the order for everything in the cart, deducting real stock.

    Args:
        customer_name: The customer's WhatsApp ID given in the system prompt.
        shipping_address: Delivery address supplied by the customer.

    Returns:
        The created order including its id and total_price.
    """
    return _call("POST", "/orders/checkout", json={
        "customer_name": customer_name, "customer_phone": customer_name,
        "shipping_address": shipping_address})


def track_order(order_id: int) -> dict:
    """Get the current status, items and total of an order.

    Args:
        order_id: The numeric order number (e.g. 104 for "#104").
    """
    return _call("GET", f"/orders/{order_id}")


def cancel_order(order_id: int) -> dict:
    """Cancel an active order and return its reserved stock to inventory.

    Only orders that are still pending/processing can be cancelled.

    Args:
        order_id: The numeric order number to cancel.
    """
    order = _call("GET", f"/orders/{order_id}")
    if "error" in order:
        return order
    if order["status"] not in ("pending", "processing"):
        return {"error": f"Order #{order_id} is '{order['status']}' and cannot be cancelled."}
    return _call("PUT", f"/orders/{order_id}/cancel")


ALL_TOOLS = [
    list_categories, search_products, get_product_details, get_customer_cart,
    add_item_to_cart, remove_cart_item, clear_customer_cart, checkout_cart,
    track_order, cancel_order,
]
