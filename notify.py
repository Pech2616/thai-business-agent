"""
Notification helper — sends the latest report to Line Notify or Slack.
Usage: python notify.py --channel line | slack
"""
import argparse, os
from pathlib import Path
import httpx

LATEST = Path("reports/LATEST.md")

def read_summary(max_chars: int = 1000) -> str:
    if not LATEST.exists():
        return "No report available."
    text = LATEST.read_text(encoding="utf-8")
    return text[:max_chars] + ("…" if len(text) > max_chars else "")


def send_line(token: str, message: str):
    httpx.post(
        "https://notify-api.line.me/api/notify",
        headers={"Authorization": f"Bearer {token}"},
        data={"message": "\n" + message},
        timeout=15,
    ).raise_for_status()
    print("[line] Notification sent.")


def send_slack(webhook_url: str, message: str):
    httpx.post(webhook_url, json={"text": message}, timeout=15).raise_for_status()
    print("[slack] Notification sent.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", choices=["line", "slack"], required=True)
    args = parser.parse_args()

    summary = read_summary()

    if args.channel == "line":
        token = os.environ.get("LINE_NOTIFY_TOKEN", "")
        if not token:
            print("[line] LINE_NOTIFY_TOKEN not set — skipping.")
            return
        send_line(token, summary)

    elif args.channel == "slack":
        webhook = os.environ.get("SLACK_WEBHOOK_URL", "")
        if not webhook:
            print("[slack] SLACK_WEBHOOK_URL not set — skipping.")
            return
        send_slack(webhook, summary)


if __name__ == "__main__":
    main()
