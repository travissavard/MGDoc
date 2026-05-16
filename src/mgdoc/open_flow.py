from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import audit, browser
from .config import load_config
from .converters.planner import plan_conversion
from .converters.runner import cleanup_prepared
from .documents import classify_document
from .providers import ProviderRegistry, default_registry
from .providers.base import ProviderError
from .safety import validate_local_document
from .selection import resolve_provider_id


@dataclass(frozen=True)
class OpenResult:
    input: str
    ok: bool
    provider_id: str | None = None
    url: str | None = None
    message: str = ""


class ConsentRequired(RuntimeError):
    pass


def open_documents(
    inputs: list[str],
    provider_choice: str | None = None,
    assume_yes: bool = False,
    interactive: bool = False,
    open_browser: bool = True,
    config: dict | None = None,
    registry: ProviderRegistry | None = None,
    confirm: Callable[[str], bool] | None = None,
) -> list[OpenResult]:
    config = config or load_config()
    registry = registry or default_registry(config)
    results: list[OpenResult] = []
    for raw_input in inputs:
        try:
            results.append(
                _open_one(
                    raw_input,
                    provider_choice,
                    assume_yes,
                    interactive,
                    open_browser,
                    config,
                    registry,
                    confirm,
                )
            )
        except Exception as exc:
            audit.log_event("open_failed", input=raw_input, error=type(exc).__name__, message=str(exc))
            results.append(OpenResult(raw_input, False, message=str(exc)))
    return results


def _open_one(
    raw_input: str,
    provider_choice: str | None,
    assume_yes: bool,
    interactive: bool,
    open_browser: bool,
    config: dict,
    registry: ProviderRegistry,
    confirm: Callable[[str], bool] | None,
) -> OpenResult:
    document = classify_document(raw_input)
    safety = validate_local_document(document, config)
    if not safety.allowed:
        raise ValueError("; ".join(safety.errors))
    provider_id = resolve_provider_id(provider_choice, config, registry.ids(), interactive=interactive)
    provider = registry.get(provider_id)
    capability = provider.can_open(document)
    if not capability.supported:
        raise ProviderError(capability.reason)
    conversion_plan = plan_conversion(provider_id, document)
    account_label = _provider_account_label(provider)
    warnings = tuple(safety.warnings) + tuple(capability.warnings) + (conversion_plan.reason,)
    _require_consent(
        document.name,
        provider.display_name,
        account_label,
        str(config["defaults"]["upload_folder"]),
        warnings,
        assume_yes,
        bool(config.get("defaults", {}).get("consent_given", False)),
        interactive,
        confirm,
    )
    prepared = None
    try:
        prepared = provider.prepare(document)
        audit.log_event(
            "upload_start",
            provider=provider_id,
            file_name=document.name,
            mime_type=document.mime_type,
            conversion_action=prepared.plan.action,
            conversion_tool=prepared.plan.tool,
        )
        remote = provider.upload(prepared)
        url = provider.editor_url(remote)
        audit.log_event("upload_complete", provider=provider_id, file_name=document.name, remote_id=remote.id, url=url)
        if open_browser and bool(config.get("defaults", {}).get("open_after_upload", True)):
            browser.open_url(url)
        return OpenResult(raw_input, True, provider_id, url, "opened")
    finally:
        if prepared is not None:
            cleanup_prepared(prepared, config)


def _require_consent(
    file_name: str,
    provider_name: str,
    account_label: str,
    folder: str,
    warnings: tuple[str, ...],
    assume_yes: bool,
    consent_given: bool,
    interactive: bool,
    confirm: Callable[[str], bool] | None,
) -> None:
    macro_warning = any("macro-enabled" in warning.lower() for warning in warnings)
    if macro_warning:
        prompt = (
            f"Macro-enabled document warning: {file_name} will be uploaded to {provider_name} "
            f"account {account_label}, folder {folder}. MGDoc will not execute macros locally. Continue?"
        )
        if not interactive:
            raise ConsentRequired("macro-enabled document requires per-file interactive confirmation")
        if confirm is not None:
            accepted = confirm(prompt)
        else:
            accepted = input(f"{prompt} [y/N] ").strip().lower() in {"y", "yes"}
        if not accepted:
            raise ConsentRequired("macro-enabled upload cancelled")
        return
    if assume_yes or consent_given:
        return
    prompt = (
        f"Upload a copy of {file_name} to {provider_name} account {account_label}, folder {folder}? "
        f"Conversion/safety notes: {'; '.join(warnings) or 'none'}"
    )
    if not interactive:
        raise ConsentRequired("upload requires consent; run `mgdoc setup` first or pass --yes")
    if confirm is not None:
        accepted = confirm(prompt)
    else:
        accepted = input(f"{prompt} [y/N] ").strip().lower() in {"y", "yes"}
    if not accepted:
        raise ConsentRequired("upload cancelled")


def _provider_account_label(provider) -> str:
    account_label = getattr(provider, "account_label", None)
    if callable(account_label):
        return str(account_label())
    return "not authenticated"
