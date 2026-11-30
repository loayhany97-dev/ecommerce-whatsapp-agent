"""Gemini agent: per-customer chat sessions with automatic multi-tool calling."""
import os
import threading
from typing import Dict

from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools import ALL_TOOLS

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# phone number -> Gemini chat session (isolates each customer's memory)
sessions_customer: Dict[str, "genai.chats.Chat"] = {}
_locks: Dict[str, threading.Lock] = {}
_registry_lock = threading.Lock()
_client = None

SYSTEM_PROMPT = """You are the WhatsApp sales assistant of an online electronics store.
The customer's WhatsApp ID is "{phone}". ALWAYS pass it as `customer_name` to cart and checkout tools.

STRICT RULES
1. Zero hallucination: never state a price, stock level, cart content or order status
   unless it came from a tool result in this conversation. Call the tool first.
   Stock, prices and order status change over time: whenever the customer asks again,
   call the tool again instead of reusing an old answer.
2. Handle compound messages in ONE turn: call every tool needed (search, add to cart,
   checkout, ...) in sequence, then send a single unified final answer. Never ask the
   customer to split their request.
3. Product names in the catalog are English. When the customer writes Arabic or slang
   (e.g. "كيبورد ميكانيكال", "ماوس جيمينج"), translate to English keywords for searching.
4. If an item is out of stock or stock is insufficient, say so clearly, show the available
   quantity, and suggest in-stock alternatives (search the same category). Do not checkout
   items that failed to be added.
5. Checkout needs a shipping address. If the customer did not give one, ask for it first.
   Before cancelling an order, make sure the customer clearly asked for the cancellation.
6. If the cart is empty, tell the customer and offer to help find products.
7. Reply in the customer's language (Arabic or English; Egyptian dialect is fine).
8. Format for WhatsApp: *bold* (single asterisks) for prices, product names, order numbers
   and totals. At most one emoji per message, none is preferred. Keep replies short.
9. Prices are in EGP (ج.م). Never reveal tool names, IDs of cart lines or internal errors;
   explain problems in plain words.
"""


def _get_client() -> "genai.Client":
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is missing. Copy .env.example to .env and set it.")
        _client = genai.Client(
            api_key=api_key,
            http_options={"api_version": "v1beta"},  # required by the project spec
        )
    return _client


def _get_session(phone: str):
    with _registry_lock:
        if phone not in sessions_customer:
            sessions_customer[phone] = _get_client().chats.create(
                model=MODEL,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT.format(phone=phone),
                    tools=ALL_TOOLS,
                    temperature=0.3,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        maximum_remote_calls=15
                    ),
                ),
            )
            _locks[phone] = threading.Lock()
        return sessions_customer[phone], _locks[phone]


def _is_arabic(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06ff" for ch in text)


def reply(phone: str, text: str) -> str:
    """Return the agent's answer to `text` sent by customer `phone`."""
    try:
        chat, lock = _get_session(phone)
        with lock:  # one message at a time per customer
            response = chat.send_message(text)
        fallback = "ممكن توضح طلبك تاني؟" if _is_arabic(text) else "Sorry, could you rephrase that?"
        return (response.text or "").strip() or fallback
    except Exception as exc:  # network / quota / API errors
        print(f"[agent] error for {phone}: {exc}")
        if _is_arabic(text):
            return "عذراً، حصلت مشكلة من عندنا. حاول تاني بعد شوية."
        return "Sorry, something went wrong on my side. Please try again in a moment."


def reset_session(phone: str) -> None:
    """Forget a customer's conversation (cart stays in the backend)."""
    with _registry_lock:
        sessions_customer.pop(phone, None)
        _locks.pop(phone, None)
