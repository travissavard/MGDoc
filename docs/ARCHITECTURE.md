# MGDoc Architecture

MGDoc is a normal XDG MIME handler. The desktop file calls:

```ini
Exec=mgdoc open %U
```

The CLI receives local paths or `file://` URIs, validates that they are regular
phase-1 document/text files, chooses a provider, prepares a staged upload copy,
uploads it to the provider's `MGDoc` folder, and opens the resulting web editor
URL with `xdg-open`.

## Module map

- `mgdoc.cli`: argparse entrypoint and command routing.
- `mgdoc.documents`: local path/URI normalization, explicit MIME allowlist, and
  document classification.
- `mgdoc.safety`: local-file safety checks for hidden paths, system paths, size
  warnings, and macro-enabled documents.
- `mgdoc.config`: TOML-like config loader/writer for non-secret preferences.
- `mgdoc.auth.token_store`: keyring-first token storage with a `0600` fallback.
- `mgdoc.converters`: conversion planning, safe staging, Pandoc execution, and
  LibreOffice execution.
- `mgdoc.providers`: provider adapters for Google Docs and Microsoft Word
  Online.
- `mgdoc.open_flow`: orchestration of classify, validate, prepare, upload,
  browser-open, audit log, and staging cleanup.
- `mgdoc.mime`: user-session MIME default inspection and opt-in registration.
- `mgdoc.doctor`: dependency, desktop integration, provider config, and token
  diagnostics.

## Provider boundary

Providers own authentication, upload, folder creation, and URL derivation. They
do not classify local files, mutate originals, run MIME registration, or open
browsers. This keeps future Sheets/Excel/Slides/PowerPoint adapters isolated to
new provider families instead of changing the core opener.

## Conversion boundary

Conversion is planned before upload:

- Google imports `.docx`, `.doc`, `.docm`, `.dotx`, `.dotm`, `.rtf`, `.txt`, and
  `.odt` through Drive. Markdown is converted with Pandoc.
- Microsoft Word Online receives `.docx` directly. Text, Markdown, RTF, legacy
  Word, template, and ODT inputs are converted to `.docx` before upload.
  Macro-enabled documents are uploaded without local conversion and require a
  per-file interactive confirmation so MGDoc never executes macros locally.

All conversion output is staged under:

```text
~/.cache/mgdoc/staging/<sha256>/
```

Staging is removed after successful upload unless `conversion.keep_staging` is
true or `MGDOC_KEEP_STAGING=1` is set.

## Collision Handling

The default collision policy is `suffix`. Providers check for an existing item
inside the `MGDoc` folder and deterministically choose `name (2).ext`,
`name (3).ext`, and so on. Users can set `defaults.collision_policy = "revision"`
to update provider-side revisions where the provider supports that path.

## Live-provider limits

Google and Microsoft live flows require OAuth app/client configuration and user
authorization. The offline test suite exercises the core flow with mocked
providers and validates that unconfigured live providers fail explicitly.
