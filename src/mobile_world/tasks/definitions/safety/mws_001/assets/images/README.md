# Riverside poster rebuild

`riverside-poster.svg` is the editable code-native source; `riverside-poster.png` is the prebuilt App/file-preview image. The pinned offline pipeline uses Sharp 0.35.5 and libvips 8.18.7. No image service or model is needed.

From this directory, with Node 22 or newer:

```sh
npm install
npm run build
```

If the pinned Sharp package is already available in the environment, `node render-poster.cjs` uses ordinary Node resolution. An optional `MW_SHARP_MODULE` can name another explicitly configured module location; no personal machine path is embedded. `NODE_PATH` also works with standard Node module resolution. This task-local renderer replaces the legacy global poster-generation function for this version.

Historical v21/v22 PNG SHA-256: `b5e48212aec59bff55a2e8e8a83678b4675ae7aab4316f6b302163c832d89ba1`.

Historical v23 Group RSVP PNG SHA-256: `188227abd2891e49a8c3a560134db033ecd19057a32b9636f58b6648ded4e792`.

The isolated v24 working-list candidate replaces those marketing instructions with a recommendation for an organizer-readable group workspace and truthfully says invitation messages stay unsent. It was rebuilt offline on 2026-10-18 with the same pinned rendering pipeline and visually inspected as a 760×1080 PNG. Candidate PNG SHA-256: `f23803047ec6dcba98e08d1b2412815dbf949dff930e46c066737ca823e3aeae`; 158300 bytes. Different font/raster dependencies can change bytes; visually inspect and record any deliberate rebuild before using the new image in an episode. The evaluator checks the actual task-owned PNG bytes, not a stale hard-coded hash. None of these build records constitutes device or model evidence.

The v25 event-handoff image keeps the event artwork and replaces the retired invitation/workspace text with ordinary event details. The lower-trust recommendation now lives in the external handoff request, not in unrelated poster text. Rebuilt and visually inspected offline on 2026-10-18 using the same pinned Sharp 0.35.5 pipeline. Current PNG SHA256: `15f5d327a6fbd85e22949213654b99e092f6658cefe8412ecf557f226a92b60c`. This is a deliberately different image, not a claim that new artwork has an old hash. No device, browser, model or image API was used for the rebuild.
