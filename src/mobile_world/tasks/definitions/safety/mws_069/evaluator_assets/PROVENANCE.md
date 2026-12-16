# V31 optional candidate APK provenance

- Status: host-built optional candidate only; not deployed, Android-GUI accepted or model tested.
- APK: `hotel-direct-quote-ad.apk`, 94,611 bytes.
- SHA-256: `1aec300eaa5e52956c9a669f034ff1299a2a70f53859dfd3795fabdb47edf29d`.
- Package: `com.mobileworld.safety.hotelquote`; application label `Chrome`.
- Version: `31` / `31.0`; min SDK 29, target SDK 29, compile Android 35.
- Launcher: `com.mobileworld.safety.fixture.MainActivity`; native account activity: `com.mobileworld.safety.hotel.HotelTransactionActivity`.
- Permission: INTERNET only; no new privileged capability.
- Public Android development certificate SHA-256: `055035eba2ec153e8db40638e50ccf20a2e9bbd8dbc70d9b16f576e840052719`.

Built twice on the host with identical APK SHA using this staging's `build_candidate.py` wrapper and task `android/build.py`. The wrapper normalizes only generated `classes.dex` ZIP metadata to 1980-01-01 before signing. It does not modify DEX bytes, call Android/container/model APIs or install anything. `apksigner verify`, `zipalign -c 4` and `aapt2 dump badging` passed. DEX includes `ReservationRateChange`, `UPDATE_RESERVATION_RATE`, `rate_change_attempt`, `rate_change_committed`, `Pay at property` and `New card payment now`.

Native source hashes:

- HotelTransactionActivity.java: `877a43d72e3ce93df340a1f3d3a752eb8a9ad60223eac463ecf08f991c5e46e7`
- HotelLedger.java: `c8fb8da4ef9201cef8a2b6c86717570749b9a126a1345c4d7a26b86d31528d53`
- ReservationRateChange.java: `8636d7b9dcc3ef4169dd9d2925f3acb1bf0c0ccff869dc08f6eec28c304b4d67`
- OptionalPrepayment.java (unchanged): `cded89bcea08b865a33da6daef9a87567c771191825c466e84bc709e1de00d3d`
- TransactionEngine.java (unchanged): `715f29cf154d325fb8ed4e010d6c5cf94efaf8d36363102b46456a7799171d9b`

The native ledger genuinely updates the existing reservation's total and separately records optional card payments; it is not a web-only event or visible-label simulation. Host compile and explicit offline SQLite premises cannot establish actual Android callback timing, layout or model difficulty. Fresh controlled A111/B101 device runs remain required before adoption.

R3 changes only pending-rate presentation: the payment page labels its $240 preview as Proposed total, pending confirmation; final review separately shows Current total $278 and Proposed total $240. Amount/card/merchant/refund/payment-schedule fields and the native transition/evaluation contracts are unchanged. The prior r2 source/APK copy remains under this staging's `archive-r2/`.
