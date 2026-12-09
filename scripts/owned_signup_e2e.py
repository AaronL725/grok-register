"""Explicit, single-session acceptance for the self-owned signup sandbox.

Examples:
  python -m scripts.owned_signup_e2e --backend chromium --confirm
  python -m scripts.owned_signup_e2e --backend adspower --profile-id SAVED_ID --confirm
"""
import argparse
import json

from owned_signup_e2e import run_owned_signup


def main(argv=None):
    parser = argparse.ArgumentParser(description="Self-owned signup sandbox acceptance")
    parser.add_argument("--backend", choices=("chromium", "adspower"), required=True)
    parser.add_argument("--profile-id", default="")
    parser.add_argument("--confirm", action="store_true",
                        help="Explicitly authorize launching one test browser")
    args = parser.parse_args(argv)
    if not args.confirm:
        parser.error("--confirm is required for browser startup")
    if args.backend == "adspower":
        if not args.profile_id:
            parser.error("Select one existing AdsPower profile using --profile-id")
        from app_config import load_config
        cfg = load_config()
        if not cfg["adspower_enabled"] or not cfg["adspower_managed_cli_owned_page"]:
            parser.error("Enable the existing owned-page AdsPower switches first")
        result = run_owned_signup("adspower", profile_id=args.profile_id, config=cfg)
    else:
        if args.profile_id:
            parser.error("--profile-id is only available for adspower")
        result = run_owned_signup("chromium")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
