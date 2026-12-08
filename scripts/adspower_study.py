"""Inspect AdsPower's standalone local runtime without the WebUI.

Run from the project root: python -m scripts.adspower_study status|list|smoke
Only a manually selected existing profile can run the owned-page smoke test.
"""
import argparse
import json

from app_config import load_config
from adspower_runtime import AdsPowerLocalApi, RuntimeErrorLocal, smoke_owned_page
from adspower_runtime_process import (
    ProcessError, install_chrome_kernel_confirmed, profiles_via_managed_cli,
    smoke_owned_page_via_managed_cli, status as managed_cli_status,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description="AdsPower authorized research checks")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    listing = commands.add_parser("list")
    listing.add_argument("--page", type=int, default=1)
    smoke = commands.add_parser("smoke")
    smoke.add_argument("profile_id")
    smoke.add_argument("--confirm", action="store_true", required=True)
    kernel = commands.add_parser("kernel-install")
    kernel.add_argument("version", help="Chrome major version required by selected profile")
    kernel.add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args(argv)
    cfg = load_config()
    if not cfg.get("adspower_enabled"):
        parser.error("Enable adspower_enabled before using the standalone research checks")
    try:
        if args.command == "smoke":
            if cfg.get("adspower_managed_cli_owned_page"):
                result = smoke_owned_page_via_managed_cli(args.profile_id, cfg)
            else:
                result = smoke_owned_page(args.profile_id, cfg)
        elif args.command == "kernel-install":
            if not cfg.get("adspower_managed_cli_owned_page"):
                raise ProcessError("browser_test_disabled")
            if args.version != cfg.get("adspower_kernel_version"):
                raise ProcessError("kernel_version_not_saved")
            result = install_chrome_kernel_confirmed(args.version)
        elif args.command == "list" and cfg.get("adspower_managed_cli_readonly"):
            result = profiles_via_managed_cli(args.page)
        elif args.command == "status" and (cfg.get("adspower_managed_cli_readonly")
                                            or cfg.get("adspower_managed_cli_owned_page")):
            result = managed_cli_status()
        else:
            client = AdsPowerLocalApi()
            result = client.status() if args.command == "status" else client.profiles(args.page)
    except (RuntimeErrorLocal, ProcessError) as exc:
        parser.exit(2, "AdsPower check failed: " + exc.status + "\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
