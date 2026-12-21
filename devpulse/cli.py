"""Command-line chat interface for DevPulse."""

from __future__ import annotations

import argparse
import json
import sys

from dotenv import load_dotenv

CHALLENGE_PROMPT = (
    "Search for the latest news in my field, explain the main concept using Wikipedia, "
    "calculate how many days are left until the end of this month, and save a summary "
    "to my notes."
)

BANNER = r"""
  ____             ____        _
 |  _ \  _____   _|  _ \ _   _| |___  ___
 | | | |/ _ \ \ / / |_) | | | | / __|/ _ \
 | |_| |  __/\ V /|  __/| |_| | \__ \  __/
 |____/ \___| \_/ |_|    \__,_|_|___/\___|

 Your multi-tool AI agent for developers.
 Commands: /demo (challenge scenario)  /reset  /quit
"""


def _print_tool_call(name: str, args: dict, result: dict) -> None:
    status = "error" if isinstance(result, dict) and "error" in result else "ok"
    print(f"  -> {name}({json.dumps(args, ensure_ascii=False)})  [{status}]")


def main(argv: list[str] | None = None) -> None:
    # Windows consoles default to a legacy code page; make output UTF-8.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    load_dotenv()

    parser = argparse.ArgumentParser(prog="devpulse", description="DevPulse AI agent")
    parser.add_argument("message", nargs="*", help="Ask one question and exit")
    parser.add_argument("--demo", action="store_true", help="Run the challenge scenario")
    parser.add_argument("--quiet", action="store_true", help="Hide tool-call trace")
    args = parser.parse_args(argv)

    from .agent import AgentConfig, DevPulseAgent  # imported after .env is loaded

    try:
        config = AgentConfig.from_env()
    except RuntimeError as exc:
        sys.exit(f"Setup error: {exc}")

    agent = DevPulseAgent(config, on_tool_call=None if args.quiet else _print_tool_call)

    def run(prompt: str) -> None:
        print(f"\nYou: {prompt}\n")
        try:
            answer = agent.ask(prompt)
        except Exception as exc:  # network / auth errors from the LLM API
            print(f"DevPulse error: {exc}\n")
            return
        print(f"\nDevPulse:\n{answer}\n")

    if args.demo:
        run(CHALLENGE_PROMPT)
        return
    if args.message:
        run(" ".join(args.message))
        return

    print(BANNER)
    while True:
        try:
            prompt = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break
        if not prompt:
            continue
        if prompt in ("/quit", "/exit"):
            break
        if prompt == "/reset":
            agent.reset()
            print("Conversation cleared.\n")
            continue
        if prompt == "/demo":
            prompt = CHALLENGE_PROMPT
        try:
            answer = agent.ask(prompt)
        except Exception as exc:
            print(f"DevPulse error: {exc}\n")
            continue
        print(f"\nDevPulse:\n{answer}\n")


if __name__ == "__main__":
    main()
