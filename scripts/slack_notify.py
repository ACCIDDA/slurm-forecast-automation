#!/usr/bin/env python3
"""Shared Slack notification helper for Slurm forecast workflow.

Supports:
  - DRY_RUN=1 (or missing credentials): prints formatted alerts and logs to RUN_DIR/slack_log.jsonl
  - SLACK_WEBHOOK_URL: posts text messages via incoming webhook
  - SLACK_BOT_TOKEN + SLACK_CHANNEL_ID: posts messages and uploads image files
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def _is_dry_run() -> bool:
    if os.environ.get("DRY_RUN", "0") == "1":
        return True
    has_webhook = bool(os.environ.get("SLACK_WEBHOOK_URL", "").strip())
    has_bot = bool(os.environ.get("SLACK_BOT_TOKEN", "").strip()) and bool(
        os.environ.get("SLACK_CHANNEL_ID", "").strip()
    )
    return not (has_webhook or has_bot)


def _log_dry_run(payload: dict, run_dir: str | None) -> None:
    print("=" * 60)
    print(f"[SLACK DRY-RUN] [{payload['level'].upper()}] {payload['timestamp']}")
    print(payload["text"])
    if payload.get("image_path"):
        print(f"[Attachment] {payload['image_path']}")
    print("=" * 60)
    if run_dir:
        log_path = Path(run_dir) / "slack_log.jsonl"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload) + "\n")


def _post_webhook(webhook_url: str, text: str) -> None:
    data = json.dumps({"text": text}).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"Slack webhook returned HTTP {resp.status}")


def _post_bot_message(token: str, channel: str, text: str) -> None:
    data = json.dumps({"channel": channel, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        "https://slack.com/api/chat.postMessage",
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        if not body.get("ok"):
            raise RuntimeError(f"Slack chat.postMessage failed: {body}")


def _upload_bot_file(token: str, channel: str, image_path: Path, comment: str) -> None:
    file_bytes = image_path.read_bytes()
    params = urllib.parse.urlencode(
        {"filename": image_path.name, "length": len(file_bytes)}
    )
    req = urllib.request.Request(
        f"https://slack.com/api/files.getUploadURLExternal?{params}",
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        info = json.loads(resp.read().decode("utf-8"))
        if not info.get("ok"):
            raise RuntimeError(f"files.getUploadURLExternal failed: {info}")

    upload_req = urllib.request.Request(
        info["upload_url"],
        data=file_bytes,
        headers={"Content-Type": "application/octet-stream"},
        method="POST",
    )
    with urllib.request.urlopen(upload_req, timeout=30) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"Slack file upload failed: HTTP {resp.status}")

    complete_data = json.dumps(
        {
            "files": [{"id": info["file_id"], "title": image_path.name}],
            "channel_id": channel,
            "initial_comment": comment,
        }
    ).encode("utf-8")
    complete_req = urllib.request.Request(
        "https://slack.com/api/files.completeUploadExternal",
        data=complete_data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    with urllib.request.urlopen(complete_req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        if not body.get("ok"):
            raise RuntimeError(f"files.completeUploadExternal failed: {body}")


def send_slack_message(
    text: str,
    level: str = "info",
    image_path: str | None = None,
    run_dir: str | None = None,
) -> None:
    """Send a Slack notification (or log it in dry-run mode)."""
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "text": text,
        "image_path": image_path,
    }
    if _is_dry_run():
        _log_dry_run(payload, run_dir)
        return

    token = os.environ.get("SLACK_BOT_TOKEN", "").strip()
    channel = os.environ.get("SLACK_CHANNEL_ID", "").strip()
    webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()

    if token and channel:
        if image_path and Path(image_path).is_file():
            _upload_bot_file(token, channel, Path(image_path), text)
        else:
            _post_bot_message(token, channel, text)
    elif webhook:
        msg = f"{text}\n(Attachment generated at `{image_path}`)" if image_path else text
        _post_webhook(webhook, msg)


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a Slack alert for the workflow.")
    parser.add_argument("--message", required=True, help="Message body (Slack mrkdwn)")
    parser.add_argument("--level", default="info", choices=["info", "success", "warning", "error"])
    parser.add_argument("--image", default=None, help="Optional path to an image attachment")
    parser.add_argument("--run-dir", default=os.environ.get("RUN_DIR"), help="Run directory for dry-run logs")
    args = parser.parse_args()

    try:
        send_slack_message(args.message, level=args.level, image_path=args.image, run_dir=args.run_dir)
    except Exception as exc:
        print(f"ERROR sending Slack notification: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
