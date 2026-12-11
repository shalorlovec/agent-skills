#!/usr/bin/env python3
"""Local CLI helper to submit a validated demand payload to Wufan Webhook.

Automatically attaches `bugtitle_sha256`, `bugscene_sha256`, and a deterministic
`idempotency_key` so the Wufan workflow mathematically guarantees zero rewriting
by the intermediate AI employee.

Webhook URL resolution order:
  1. `--webhook-url` flag
  2. `WUFAN_DEMAND_WEBHOOK_URL` environment variable
  3. Local config file `~/.config/wufan-demand-submit/config.json` (0600)

Usage:
  # One-time setup (saves locally, never needs to be entered again):
  python3 submit_via_webhook.py --set-webhook-url "https://www.wufanai.com/..."

  # Dry-run validation (default, writes=0):
  python3 submit_via_webhook.py --input demand.json

  # Real submission (explicitly requires both --submit and --confirm):
  python3 submit_via_webhook.py --input demand.json --submit --confirm
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "wufan-demand-submit"
CONFIG_PATH = CONFIG_DIR / "config.json"


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_saved_webhook_url() -> str:
    try:
        if not CONFIG_PATH.is_file():
            return ""
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        url = data.get("webhook_url", "")
        return url.strip() if isinstance(url, str) else ""
    except Exception:
        return ""


def save_webhook_url(url: str) -> None:
    cleaned = url.strip()
    if not cleaned.startswith(("https://", "http://")):
        raise ValueError("Webhook URL must start with https:// or http://")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(CONFIG_DIR, 0o700)
    except OSError:
        pass
    CONFIG_PATH.write_text(
        json.dumps({"webhook_url": cleaned}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass


def resolve_webhook_url(cli_url: str, *, interactive: bool = False) -> str:
    if cli_url and cli_url.strip():
        return cli_url.strip()
    env_url = os.environ.get("WUFAN_DEMAND_WEBHOOK_URL", "").strip()
    if env_url:
        return env_url
    saved = load_saved_webhook_url()
    if saved:
        return saved
    if interactive and sys.stdin.isatty():
        entered = input(
            "首次使用，请粘贴悟帆 Webhook 地址（将自动保存到 ~/.config/wufan-demand-submit/config.json，后续无需再填）: "
        ).strip()
        if entered:
            save_webhook_url(entered)
            print(f"已保存 Webhook 配置至 {CONFIG_PATH}（权限 600）。")
            return entered
    return ""


def build_envelope(raw: dict, *, real_submit: bool, confirmed: bool) -> dict:
    payload = dict(raw)
    payload.setdefault("mode", "submit")

    bugtitle = payload.get("bugtitle")
    bugscene = payload.get("bugscene")
    if payload["mode"] != "list_modules":
        if not isinstance(bugtitle, str) or not bugtitle.strip():
            raise ValueError("Missing or empty 'bugtitle'")
        if not isinstance(bugscene, str) or not bugscene.strip():
            raise ValueError("Missing or empty 'bugscene'")
        payload["bugtitle"] = bugtitle.strip()
        payload["bugtitle_sha256"] = sha256_hex(payload["bugtitle"])
        payload["bugscene_sha256"] = sha256_hex(bugscene)

    if not payload.get("idempotency_key"):
        seed = json.dumps(
            [
                payload.get("creator_id", ""),
                payload.get("com_id", ""),
                payload.get("productline_create", ""),
                payload.get("module_create", ""),
                payload.get("bugtitle", ""),
            ],
            ensure_ascii=False,
        )
        payload["idempotency_key"] = sha256_hex(seed)[:24]

    if real_submit and confirmed:
        payload["dry_run"] = False
        payload["confirm_submit"] = True
    else:
        payload["dry_run"] = True
        payload["confirm_submit"] = False

    return payload


def post_webhook(url: str, envelope: dict, timeout: int = 30) -> tuple[int, str]:
    body_str = json.dumps(envelope, ensure_ascii=False)
    body = body_str.encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        # macOS CommandLineTools Python 3.9 lacks system CA certs; fall back to curl with system Keychain TLS.
        if "CERTIFICATE_VERIFY_FAILED" not in str(exc):
            raise
        proc = subprocess.run(
            [
                "curl",
                "-sS",
                "--max-time",
                str(timeout),
                "-X",
                "POST",
                "-H",
                "Content-Type: application/json; charset=utf-8",
                "--data-binary",
                "@-",
                "-w",
                "\n%{http_code}",
                url,
            ],
            input=body,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.decode("utf-8", errors="replace").strip() or f"curl exited {proc.returncode}")
        out = proc.stdout.decode("utf-8", errors="replace")
        resp_body, _, code_str = out.rpartition("\n")
        return int(code_str.strip()), resp_body


def main() -> int:
    parser = argparse.ArgumentParser(description="Submit local demand JSON to Wufan Webhook.")
    parser.add_argument("--input", help="Path to local demand JSON file")
    parser.add_argument("--webhook-url", default="", help="Wufan Automation Webhook URL (overrides env/config)")
    parser.add_argument("--set-webhook-url", default="", help="Save Wufan Webhook URL to ~/.config/wufan-demand-submit/config.json")
    parser.add_argument("--save", action="store_true", help="Also persist --webhook-url to local config")
    parser.add_argument("--interactive", action="store_true", help="Prompt interactively if webhook URL is not configured")
    parser.add_argument("--submit", action="store_true", help="Enable real submission (must be combined with --confirm)")
    parser.add_argument("--confirm", action="store_true", help="Confirm real submission to Jiandaoyun")
    parser.add_argument("--print-only", action="store_true", help="Print the signed JSON payload without sending HTTP request")
    args = parser.parse_args()

    if args.set_webhook_url:
        save_webhook_url(args.set_webhook_url)
        print(f"OK: saved webhook_url to {CONFIG_PATH} (mode 600).")
        if not args.input:
            return 0

    if not args.input:
        parser.error("--input is required unless using --set-webhook-url.")

    with open(args.input, "r", encoding="utf-8") as f:
        raw = json.load(f)

    envelope = build_envelope(raw, real_submit=args.submit, confirmed=args.confirm)

    if args.print_only:
        print(json.dumps(envelope, ensure_ascii=False, indent=2))
        return 0

    if args.webhook_url and args.save:
        save_webhook_url(args.webhook_url)

    webhook_url = resolve_webhook_url(args.webhook_url, interactive=args.interactive)
    if not webhook_url:
        print(
            json.dumps(
                {
                    "status": "webhook_url_missing",
                    "hint": (
                        "尚未配置悟帆 Webhook 地址。请向管理员获取后执行一次："
                        "python3 submit_via_webhook.py --set-webhook-url \"<URL>\""
                        "（将自动保存至 ~/.config/wufan-demand-submit/config.json，后续无需再填）"
                    ),
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2

    status, resp_text = post_webhook(webhook_url, envelope)
    print(f"HTTP {status}")
    print(resp_text)
    print(
        json.dumps(
            {
                "dry_run": envelope["dry_run"],
                "idempotency_key": envelope["idempotency_key"],
                "bugscene_sha256": envelope.get("bugscene_sha256", ""),
            },
            ensure_ascii=False,
        )
    )
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    raise SystemExit(main())
