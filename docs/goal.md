# MGDoc Public Release Goal

## Objective

Prepare MGDoc for publication as a public GitHub repository.

## Required deliverables

1. Maintain a clear README that explains what MGDoc is, what phase 1 supports,
   how to run it locally, how to build the Debian package, and what validation
   commands were used.
2. Keep the project self-contained as a source repository: source, tests,
   packaging metadata, documentation, and release hygiene files must live in the
   repo and be enough for another developer to inspect, test, and build.
3. Ensure the repository contains no credentials, OAuth tokens, private keys,
   personal documents, generated caches, local virtual environments, package
   staging directories, or other private/local artifacts.
4. Publish the repository to GitHub as a public repository under the authenticated
   user account.
5. Finalize with evidence: repository URL, commit hash, files published,
   validation commands, secret-scan result, and remaining live-provider limits.

## Explicit non-goals

- Do not publish any OAuth credentials, tokens, local configs, logs, cloud
  account identifiers, personal files, or provider test accounts.
- Do not claim live Google or Microsoft upload validation unless real OAuth
  credentials and an interactive account authorization flow were actually used.
- Do not include build byproducts such as `.venv/`, `.pytest_cache/`,
  `__pycache__/`, `debian/mgdoc/`, or generated `.changes`/`.buildinfo` files in
  the repository.

## Completion checklist

- `README.md` is present and accurate.
- `.gitignore` excludes generated artifacts, local configs, credentials, logs,
  and Debian package byproducts.
- `LICENSE` is present.
- Source and tests are present under `src/` and `tests/`.
- Packaging assets are present under `packaging/` and `debian/`.
- Secret/PII scans report no committed credentials or private data.
- Validation commands pass or have explicit environment blockers.
- Git history is initialized with a clean public-release commit.
- GitHub repository is public and reachable.
