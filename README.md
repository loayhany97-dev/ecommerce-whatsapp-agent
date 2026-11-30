# Autonomous WhatsApp AI Agent for E-Commerce (CodeMZ Capstone)

A Gemini-powered agent that serves customers on WhatsApp: it searches products, manages
carts, checks out, tracks and cancels orders, and can chain several tools in a single turn.

```
WhatsApp (neonize) -> agent.py (Gemini 2.5) -> tools.py (10 functions) -> FastAPI + SQLite
```

## Structure
```
backend/            Official FastAPI store (main.py, models.py, database.py, schemas.py, seed_data.py)
tools.py            10 typed, documented tools (HTTP calls to the backend)
agent.py            Gemini chat sessions per phone number (sessions_customer)
bot.py              Live WhatsApp bot (QR login via neonize)
chat_simulate.py    Terminal simulator (simulate_chat.py is an alias)
```

## Setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then put your GEMINI_API_KEY in .env
```
Get a key at https://aistudio.google.com/apikey.

## Run (3 terminals)
1. **Backend** (seed once, then serve):
   ```bash
   cd backend && python seed_data.py && uvicorn main:app --reload --port 8000
   ```
   API docs: http://127.0.0.1:8000/docs
2. **Terminal simulator** (no phone needed), from the project root:
   ```bash
   python chat_simulate.py --phone 201000000001
   ```
   Try: `Is the Mechanical Keyboard and the Gaming Mouse available? Add one of each to my cart and checkout to Cairo - Maadi.`
3. **WhatsApp bot**, from the project root:
   ```bash
   python bot.py
   ```
   Scan the QR code from WhatsApp > Linked devices. Message the linked number from another phone.

## Tests
```bash
python tests/smoke_test.py          # 10 tools vs. a running backend (fresh DB)
python tests/test_agent_offline.py  # agent loop with a fake Gemini server, no API key needed
```
Delete `backend/ecommerce.db` and re-seed between runs to reset stock.

## Demo video checklist (3-5 min)
1. Start the backend and show `http://127.0.0.1:8000/docs`.
2. Run `python bot.py`, scan the QR code from WhatsApp > Linked devices.
3. From another phone send the compound message (search two products, add both, checkout).
4. Show the reply with the order number, then refresh `/orders` and `/products` in the docs to
   prove the order exists and stock dropped.
5. Show an edge case: ask for the out-of-stock speaker, then cancel the order and show stock restored.

## Rubric mapping
| Pillar | Where |
|---|---|
| Multi-tool calling (25) | `agent.py` automatic function calling, `tests/test_agent_offline.py` |
| Backend integrity (20) | `backend/main.py` stock deduct on checkout, restore on cancel |
| Live WhatsApp (20) | `bot.py` (neonize QR login, per-number sessions) |
| Governance (15) | `SYSTEM_PROMPT` in `agent.py` + guards in `tools.py` |
| Code quality (10) | typed/documented `tools.py`, dotenv, modular layout |
| Docs + simulator (10) | this README, `chat_simulate.py`, `tests/` |

## Design rules implemented
- Gemini client uses `http_options={"api_version": "v1beta"}`.
- Zero hallucination: the system prompt forbids prices/stock not returned by a tool.
- Session isolation: `sessions_customer[phone]` holds a separate chat (and cart id) per number.
- Replies in the customer's language, *bold* WhatsApp formatting, no emoji spam.
- Edge cases: out-of-stock (with alternatives), empty cart, missing address, cancelled-order restock.

## Endpoints used by the tools
`GET /categories`, `GET /products`, `GET /products/{id}`, `GET /cart/{name}`,
`POST /cart/items`, `DELETE /cart/items/{id}`, `DELETE /cart/{name}`,
`POST /orders/checkout`, `GET /orders/{id}`, `PUT /orders/{id}/cancel`

## Changes made to the starter backend
Only one additive change: orders now store `shipping_address` (new column on `Order`,
optional field in `CheckoutRequest` and `OrderResponse`). If you had an old `ecommerce.db`,
delete it and re-run `python seed_data.py`. Cancel-only-if-pending is enforced in `tools.py`.

## Notes
- Never commit `.env`, `*.db` or `*.sqlite3` (covered by `.gitignore`).
- Delete `whatsapp_session.sqlite3` to log in with a different WhatsApp number.
