"""Terminal chat simulator: test the agent and tools without a phone.

Usage: python chat_simulate.py [--phone 201000000001]
Commands: /reset clears the conversation, /quit exits.
"""
import argparse

import agent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phone", default="201000000001", help="simulated customer number")
    phone = parser.parse_args().phone
    print(f"Simulating WhatsApp customer {phone}. Type /quit to exit.\n")
    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text in ("/quit", "/exit"):
            break
        if text == "/reset":
            agent.reset_session(phone)
            print("(session reset)\n")
            continue
        if text:
            print(f"\nAgent: {agent.reply(phone, text)}\n")


if __name__ == "__main__":
    main()
