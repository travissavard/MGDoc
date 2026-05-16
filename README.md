# MGDoc

MGDoc is a local Ubuntu desktop integration for opening document-like local
files in browser-based editors. It installs as an XDG MIME handler and exposes
`mgdoc open %U` for desktop/file-manager launches.

Phase 1 supports the document/text family only:

- Google Docs through Google Drive upload/import.
- Microsoft Word Online through Microsoft Graph and OneDrive upload.
- `.docx`, `.doc`, `.docm`, `.dotx`, `.dotm`, `.txt`, `.md`, `.rtf`, and
  `.odt` MIME targets.

Spreadsheet, presentation, PDF, browser-extension, and sync-back workflows are
intentionally out of scope for this phase.

## Current implementation

This repository now contains:

- Python CLI package under `src/mgdoc/`.
- Provider adapters for Google Docs and Microsoft Word Online.
- Conversion planning and staging for Pandoc/LibreOffice based conversions.
- XDG desktop/MIME metadata under `packaging/`.
- Debian package skeleton under `debian/`.
- Offline pytest coverage under `tests/`.
- Public-release hygiene files: `.gitignore`, `LICENSE`, and `docs/goal.md`.

Live provider uploads require user-supplied OAuth app credentials and account
authorization. Without those credentials, `mgdoc doctor` reports the provider as
not configured instead of pretending an upload can succeed.

## CLI

```bash
mgdoc open [--provider google|microsoft|auto|ask] [--yes] FILE...
mgdoc auth google
mgdoc auth microsoft
mgdoc setup [--provider google|microsoft|auto|ask] [--allow-uploads] [--auth none|google|microsoft|both]
mgdoc doctor
mgdoc providers
mgdoc mime install-user-defaults
mgdoc mime status
mgdoc config get [SECTION.KEY]
mgdoc config set SECTION.KEY VALUE
mgdoc purge-user-data --yes
```

`mgdoc setup` creates `~/.config/mgdoc/config.toml`. It does not claim user MIME
defaults unless `--claim-mime-defaults` is supplied or the user later runs
`mgdoc mime install-user-defaults`. Setup can also start provider authentication
with `--auth google`, `--auth microsoft`, or `--auth both`.

## Safety model

- Original local files are not modified.
- Uploads target a provider folder named `MGDoc` by default.
- Hidden/system paths are blocked by default.
- Large files and macro-enabled Word files emit warnings.
- Macro-enabled files require per-file interactive confirmation and are not
  converted through LibreOffice locally.
- Upload filename collisions are resolved deterministically with suffixes by
  default, or provider revisions when `defaults.collision_policy = "revision"`.
- Tokens are stored through Secret Service/keyring when available. The fallback
  token file is mode `0600`.
- Logs redact tokens, secrets, auth headers, passwords, and file content fields.
- Conversion subprocesses use argv arrays with `shell=False`.

## Local validation

```bash
python3 -m compileall src
python3 -m pytest
desktop-file-validate packaging/mgdoc.desktop
PYTHONPATH=src python3 -m mgdoc doctor
dpkg-buildpackage -us -uc -b
```

On Debian systems that do not have `pytest` installed and block user-site pip
installs through PEP 668, create a virtual environment and run:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
```

## Packaging

Build the local Debian package with:

```bash
dpkg-buildpackage -us -uc -b
```

The maintainer scripts refresh desktop and MIME caches only. They do not call
`xdg-mime default`, do not alter per-user defaults, and do not delete user
config/tokens/logs on package removal.

## Public Repository Safety

The repository is designed to be published without secrets:

- OAuth client IDs/secrets are user configuration values and are not included.
- Access and refresh tokens are stored outside the repository through keyring or
  a user-local `0600` fallback file.
- Runtime config, logs, staging files, virtual environments, Python caches, and
  Debian build byproducts are ignored by `.gitignore`.
- Tests use explicit fake token strings and `example.invalid` domains only.

## Design documents

- [Public release goal](docs/goal.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Packaging notes](docs/PACKAGING.md)
