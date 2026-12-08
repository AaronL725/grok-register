"""Inspect AdsPower's standalone local runtime without the WebUI.

Run from the project root: python -m scripts.adspower_study status|list|smoke
Only a manually selected existing profile can run the owned-page smoke test.
"""
import argparse
import json

from app_config import load_config
from adspower_runtime import AdsPowerLocalApi, RuntimeErrorLocal, smoke_owned_page


def main(argv=None):
    parser = argparse.ArgumentParser(description="AdsPower authorized research checks")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    listing = commands.add_parser("list")
    listing.add_argument("--page", type=int, default=1)
    smoke = commands.add_parser("smoke")
    smoke.add_argument("profile_id")
    smoke.add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args(argv)
    cfg = load_config()
    if not cfg.get("adspower_enabled"):
        parser.error("Enable adspower_enabled before using the standalone research checks")
    try:
        if args.command == "smoke":
            result = smoke_owned_page(args.profile_id, cfg)
        else:
            client = AdsPowerLocalApi()
            result = client.status() if args.command == "status" else client.profiles(args.page)
    except RuntimeErrorLocal as exc:
        parser.exit(2, "AdsPower check failed: " + exc.status + "\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
