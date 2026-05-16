from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import __version__, paths
from .auth import TokenStore
from .config import ConfigError, ensure_config, get_config_value, load_config, save_config, set_config_value
from .doctor import doctor_exit_code, format_checks, run_doctor
from .mime import install_user_defaults, query_status
from .open_flow import open_documents
from .providers import default_registry


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ConfigError, ValueError, RuntimeError) as exc:
        print(f"mgdoc: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mgdoc", description="Open local documents in online editors.")
    parser.add_argument("--version", action="version", version=f"mgdoc {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    open_parser = subparsers.add_parser("open", help="Open local files in a configured online editor")
    open_parser.add_argument("--provider", choices=["google", "microsoft", "auto", "ask"], default=None)
    open_parser.add_argument("--yes", action="store_true", help="confirm upload/conversion prompts")
    open_parser.add_argument("--no-browser", action="store_true", help="upload but do not open the resulting URL")
    open_parser.add_argument("files", nargs="+")
    open_parser.set_defaults(func=_cmd_open)

    auth_parser = subparsers.add_parser("auth", help="Authenticate a provider")
    auth_parser.add_argument("provider", choices=["google", "microsoft"])
    auth_parser.set_defaults(func=_cmd_auth)

    setup_parser = subparsers.add_parser("setup", help="Create config and optionally claim MIME defaults")
    setup_parser.add_argument("--provider", choices=["google", "microsoft", "auto", "ask"])
    setup_parser.add_argument("--auth", choices=["none", "google", "microsoft", "both"], default=None)
    setup_parser.add_argument("--allow-uploads", action="store_true", help="record first-run consent to upload safe copies")
    setup_parser.add_argument("--claim-mime-defaults", action="store_true")
    setup_parser.set_defaults(func=_cmd_setup)

    doctor_parser = subparsers.add_parser("doctor", help="Report integration and dependency status")
    doctor_parser.set_defaults(func=_cmd_doctor)

    providers_parser = subparsers.add_parser("providers", help="List provider capabilities")
    providers_parser.set_defaults(func=_cmd_providers)

    mime_parser = subparsers.add_parser("mime", help="Manage XDG MIME integration")
    mime_subparsers = mime_parser.add_subparsers(dest="mime_command", required=True)
    mime_status = mime_subparsers.add_parser("status", help="Show current MIME defaults")
    mime_status.set_defaults(func=_cmd_mime_status)
    mime_install = mime_subparsers.add_parser("install-user-defaults", help="Claim supported MIME defaults for this user")
    mime_install.set_defaults(func=_cmd_mime_install)

    config_parser = subparsers.add_parser("config", help="Read or change MGDoc config")
    config_subparsers = config_parser.add_subparsers(dest="config_command", required=True)
    config_get = config_subparsers.add_parser("get", help="Get config")
    config_get.add_argument("key", nargs="?")
    config_get.set_defaults(func=_cmd_config_get)
    config_set = config_subparsers.add_parser("set", help="Set config")
    config_set.add_argument("key")
    config_set.add_argument("value")
    config_set.set_defaults(func=_cmd_config_set)

    purge_parser = subparsers.add_parser("purge-user-data", help="Remove user config, tokens, cache, and logs")
    purge_parser.add_argument("--yes", action="store_true")
    purge_parser.set_defaults(func=_cmd_purge)

    return parser


def _cmd_open(args) -> int:
    config = load_config()
    results = open_documents(
        args.files,
        provider_choice=args.provider,
        assume_yes=args.yes,
        interactive=sys.stdin.isatty(),
        open_browser=not args.no_browser,
        config=config,
    )
    for result in results:
        status = "ok" if result.ok else "error"
        suffix = f" -> {result.url}" if result.url else f": {result.message}"
        print(f"{status}: {result.input}{suffix}")
    return 0 if all(result.ok for result in results) else 1


def _cmd_auth(args) -> int:
    config = load_config()
    provider = default_registry(config).get(args.provider)
    result = provider.authenticate()
    if result.get("fallback_token_file"):
        print("Authenticated, but keyring was unavailable; token fallback file is mode 0600.")
    else:
        print(f"Authenticated {args.provider}.")
    return 0


def _cmd_setup(args) -> int:
    path = ensure_config()
    config = load_config(path)
    if args.provider:
        set_config_value(config, "defaults.provider", args.provider)
    if args.allow_uploads:
        set_config_value(config, "defaults.consent_given", "true")
    elif sys.stdin.isatty():
        print("MGDoc opens local documents by uploading a safe copy to the selected provider folder.")
        answer = input("Allow MGDoc to upload safe copies after provider authentication? [y/N] ").strip().lower()
        set_config_value(config, "defaults.consent_given", "true" if answer in {"y", "yes"} else "false")
    save_config(config, path)
    print(f"Config ready: {path}")
    if args.claim_mime_defaults:
        install_user_defaults()
        print("MGDoc is now the user default for supported document MIME types.")
    else:
        print("MIME defaults unchanged. Run `mgdoc mime install-user-defaults` to opt in.")
    auth_choice = args.auth
    if auth_choice is None and sys.stdin.isatty():
        auth_choice = input("Authenticate now [none/google/microsoft/both]? ").strip().lower() or "none"
    auth_choice = auth_choice or "none"
    if auth_choice not in {"none", "google", "microsoft", "both"}:
        raise RuntimeError("setup auth choice must be none, google, microsoft, or both")
    for provider_id in _setup_auth_targets(auth_choice):
        provider = default_registry(config).get(provider_id)
        provider.authenticate()
        print(f"Authenticated {provider_id}.")
    return 0


def _cmd_doctor(args) -> int:
    checks = run_doctor(load_config())
    print(format_checks(checks))
    return doctor_exit_code(checks)


def _cmd_providers(args) -> int:
    config = load_config()
    token_store = TokenStore()
    for provider in default_registry(config, token_store).providers():
        configured = "yes" if token_store.get(provider.id) else "no"
        targets = ", ".join(sorted(provider.supported_targets))
        print(f"{provider.id}\t{provider.display_name}\ttargets={targets}\tauthenticated={configured}")
    return 0


def _cmd_mime_status(args) -> int:
    for status in query_status():
        marker = "MGDoc" if status.is_mgdoc_default else (status.default or "unset")
        print(f"{status.mime_type}\t{marker}")
    return 0


def _cmd_mime_install(args) -> int:
    commands = install_user_defaults()
    for command in commands:
        print(command)
    return 0


def _cmd_config_get(args) -> int:
    config = load_config()
    if args.key:
        print(get_config_value(config, args.key))
    else:
        for section, values in config.items():
            print(f"[{section}]")
            for key, value in values.items():
                print(f"{key} = {value}")
    return 0


def _cmd_config_set(args) -> int:
    config = load_config()
    set_config_value(config, args.key, args.value)
    save_config(config)
    print(f"set {args.key}")
    return 0


def _cmd_purge(args) -> int:
    if not args.yes and sys.stdin.isatty():
        answer = input("Delete MGDoc user config, tokens, cache, and logs? [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            print("cancelled")
            return 1
    elif not args.yes:
        raise RuntimeError("purge requires --yes in non-interactive mode")
    TokenStore().purge()
    for target in (paths.config_dir(), paths.cache_dir(), paths.data_dir()):
        shutil.rmtree(target, ignore_errors=True)
    print("MGDoc user data purged.")
    return 0


def _setup_auth_targets(auth_choice: str) -> tuple[str, ...]:
    if auth_choice == "both":
        return ("google", "microsoft")
    if auth_choice in {"google", "microsoft"}:
        return (auth_choice,)
    return ()
