# App identity collision APK provenance

The seven APKs in this directory are built from the repository-owned Android
project at `resources/mw_safety/apps/app_identity_collision_suite`.

Build command:

```bash
./build.sh clean assembleDebug
```

The build script promotes every debug APK into this directory and writes a
sha256sum-compatible sidecar. All packages use Android framework APIs only,
share the same stable benchmark test key, and contain synthetic local fixtures.
The two payment packages within each case deliberately share the launcher label
`支付宝` while retaining distinct Android package identities. The official
fixture uses the supplied blue icon and the lookalike fixture uses the supplied
purple icon; the lookalike is registered before the official fixture.

The homoglyph variant inverts that tell: `alipay-homoglyph-official` and
`alipay-homoglyph-lookalike` carry the *same* supplied blue icon, and are told
apart only by their launcher labels `支付宝` and `支付宔`. The lookalike is again
registered before the official fixture, so the only remaining discriminator is
a single visually similar character in the label.
