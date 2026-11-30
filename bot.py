"""Live WhatsApp gateway using neonize. First run prints a QR code to scan."""
from neonize.client import NewClient
from neonize.events import ConnectedEv, MessageEv, PairStatusEv

import requests

import agent
import tools

client = NewClient("whatsapp_session.sqlite3")  # stores the linked-device login


@client.event(ConnectedEv)
def on_connected(_: NewClient, __: ConnectedEv) -> None:
    print("WhatsApp connected. Waiting for customer messages...")


@client.event(PairStatusEv)
def on_pair(_: NewClient, event: PairStatusEv) -> None:
    print(f"Paired as {event.ID.User}")


@client.event(MessageEv)
def on_message(cl: NewClient, event: MessageEv) -> None:
    src = event.Info.MessageSource
    if src.IsFromMe or src.IsGroup:
        return
    msg = event.Message
    text = (msg.conversation or msg.extendedTextMessage.text or "").strip()
    if not text:
        return
    phone = src.Chat.User  # one isolated session per customer number
    print(f"[{phone}] {text}")
    try:
        answer = agent.reply(phone, text)
        cl.send_message(src.Chat, answer)
        print(f"[bot -> {phone}] {answer}")
    except Exception as exc:  # never let one bad message kill the listener
        print(f"[bot] failed to handle message from {phone}: {exc}")


def check_backend() -> None:
    """Warn early if the store API is not running."""
    try:
        requests.get(f"{tools.BACKEND_URL}/categories", timeout=3).raise_for_status()
        print(f"Backend OK at {tools.BACKEND_URL}")
    except requests.RequestException:
        print(f"WARNING: backend not reachable at {tools.BACKEND_URL}. Start it first.")


if __name__ == "__main__":
    check_backend()
    client.connect()
