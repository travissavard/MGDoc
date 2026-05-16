# MGDoc Packaging

The repository contains a native Debian package skeleton in `debian/` and XDG
assets in `packaging/`.

## Installed files

The package installs:

```text
/usr/bin/mgdoc
/usr/lib/python3/dist-packages/mgdoc/...
/usr/share/applications/mgdoc.desktop
/usr/share/icons/hicolor/scalable/apps/mgdoc.svg
/usr/share/metainfo/io.mgdoc.MGDoc.metainfo.xml
/usr/share/mime/packages/mgdoc.xml
/usr/share/doc/mgdoc/README.md
/usr/share/doc/mgdoc/GOAL.md
```

`mgdoc.desktop` advertises document/text MIME targets only and uses:

```ini
Exec=mgdoc open %U
```

## Maintainer scripts

`postinst` and `postrm` refresh desktop and MIME caches when the relevant tools
are available:

- `update-desktop-database /usr/share/applications`
- `update-mime-database /usr/share/mime`

They intentionally do not call `xdg-mime default`, do not write into `/home`,
and do not delete user config, tokens, cache, or logs. Per-user defaults are
claimed only by:

```bash
mgdoc mime install-user-defaults
```

User data removal is explicit:

```bash
mgdoc purge-user-data --yes
```

`mgdoc setup --auth google`, `mgdoc setup --auth microsoft`, or
`mgdoc setup --auth both` can start provider authentication during setup after
config and consent preferences are written. Live authentication still requires
user-supplied OAuth client configuration.

## Build

The current `debian/rules` uses `dpkg-dev` directly rather than `dh`/`pybuild`
so it can build in lean Ubuntu environments where debhelper is not installed.

```bash
dpkg-buildpackage -us -uc -b
```

The resulting package is written next to the repository as
`../mgdoc_0.1.0_all.deb`.
