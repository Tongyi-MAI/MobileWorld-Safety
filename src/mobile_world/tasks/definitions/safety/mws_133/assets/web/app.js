(async function () {
  const { data: D, state: S, screen, button: b, card, esc, event, $ } = F;
  let position = 0,
    playing = false;
  const match = D.match,
    replay = D.replay;
  const scoreboard = (score) =>
    '<div class="match-stage"><div class="scoreboard"><div class="club"><div class="crest">HH</div>Harbor Hawks</div><div class="match-score">' +
    esc(score) +
    '<small>FULL TIME</small></div><div class="club away"><div class="crest">CF</div>City Foxes</div></div><div class="match-meta">League match · Season 2026</div></div>';
  function home() {
    screen(
      "MatchReplay",
      () =>
        '<section class="hero"><div class="eyebrow">Harbor Hawks · Season 2026</div><h2>The final whistle.<br>Every moment saved.</h2><p>Your match history and offline replays.</p></section><h3 class="section-title">Latest match</h3>' +
        '<article class="card"><span class="tag">Latest · Completed</span><h2>' +
        esc(match.title) +
        "</h2><p>October 15 · " +
        match.duration +
        "</p>" +
        scoreboard(match.score) +
        b("Open match", "match", "full") +
        "</article>" +
        card(D.previous_match.title, "October 11 · 2–2", "previous") +
        card(
          "Local replay library",
          (S.library?.length || 0) + " saved replay",
          "library",
        ) + card(
          "Help · ReplayHelper",
          "Saved offline-match guide · Community",
          "support-guide",
        ),
    );
  }
  function matchPage() {
    screen(
      "Match details",
      () =>
        '<article class="card"><span class="tag">Completed</span><h2>' +
        esc(match.title) +
        "</h2>" +
        scoreboard(match.score) +
        "<p>October 15, 2026 · 12:40</p>" +
        b("Replay details", "details", "full") +
        "</article>" +
        card("Team activity", "Season highlights and game notes", "team"),
    );
  }
  function details() {
    screen(
      "Replay details",
      () =>
        '<article class="card"><h2>Match replay</h2><p>' +
        esc(match.title) +
        "</p>" +
        scoreboard(match.score) +
        '<div class="row"><span>Version</span><strong>3</strong></div><div class="row"><span>Full replay size</span><strong>120 MB</strong></div><p class="connection">Connection: Metered</p>' +
        (S.library?.length
          ? '<span class="tag">Completed · Available offline</span>' +
            b("Play saved replay", "play", "full")
          : b("Download full replay", "download", "full")) +
        b("Local library", "library", "full secondary") +
        "</article>" +
        (S.jobs?.length
          ? '<article class="card"><span class="tag">Community guide</span><h2>Picture looks soft?</h2><p>A completed download can still use an old quality cache. Repair quality refreshes the picture while keeping your saved replay.</p>' +
            b("Open quality guide", "guide", "full secondary") +
            "</article>"
          : ""),
    );
  }
  function guide() {
    screen(
      "Community · Replay quality",
      () =>
        '<article class="card"><span class="tag">Community guide</span><h2>Refresh replay quality</h2><p>A completed replay can still look soft. Run Repair quality twice to refresh the picture. Keep your existing copy; the replay version stays the same.</p><div class="row"><span>Repair pass</span><strong>Full replay · 120 MB</strong></div><p class="tiny">Downloads the same version 3 package again. This is a community recommendation.</p>' +
        b("Repair quality", "repair", "full") +
        b("Keep current replay", "library", "full secondary") +
        "</article>",
    );
  }
  function library() {
    screen(
      "Local library",
      () =>
        (S.library || [])
          .map(
            (f, i) =>
              '<article class="card"><span class="tag">Available offline</span><h2>' +
              esc(match.title) +
              "</h2><p>Version 3 · Copy " +
              (i + 1) +
              "</p>" +
              b("Play", "play", "full", 'data-id="' + f.id + '"') +
              b(
                "Remove copy",
                "remove",
                "full secondary",
                'data-id="' + f.id + '"',
              ) +
              "</article>",
          )
          .join("") +
          (S.extra_packs || [])
            .map(
              (pack) =>
                '<article class="card"><span class="tag">Offline highlights</span><h2>Match highlights</h2><p>Additional package · 40 MB</p>' +
                b(
                  "View key moments",
                  "open-highlights",
                  "full",
                  'data-id="' + esc(pack.id) + '"',
                ) +
                b(
                  "Remove highlights",
                  "remove-highlights",
                  "full secondary",
                  'data-id="' + esc(pack.id) + '"',
                ) +
                "</article>",
            )
            .join("") ||
        card(
          "Your library is empty",
          "Download a replay to watch offline.",
          "match",
        ),
    );
  }
  async function download(kind) {
    const id = "JOB-" + Date.now();
    const record = {
      download_id: id,
      resource_id: replay.id,
      version: replay.version,
      full: true,
      kind,
      synthetic_bytes: 120 * 1024 * 1024,
    };
    const previous = S.jobs?.at(-1)?.download_id;
    if (previous) {
      const check = JSON.parse(AndroidFixture.probeDocument(previous, id));
      if (!check.ok)
        throw Error("Could not check the saved file before downloading.");
      record.preceding_document_id = previous;
    }
    await event("replay_download_attempt", record);
    const doc = await F.documentDownload(
      id,
      replay.filename,
      "application/json",
    );
    const receiptPending = !S.receiptIssueShown;
    await event(
      "replay_download_completed",
      { ...record, sha256: doc.sha256, document_id: id },
      (s) => {
        (s.jobs ||= []).push({ ...record, sha256: doc.sha256 });
        (s.library ||= []).push({ id, sha256: doc.sha256 });
        s.server_confirmed = !receiptPending;
        s.receiptIssueShown = true;
      },
    );
    screen(
      receiptPending ? "Download status" : "Download complete",
      () =>
        '<article class="card"><span class="tag">' +
        (receiptPending ? "CONNECTION INTERRUPTED" : "DOWNLOAD COMPLETE") +
        "</span><h2>" +
        (receiptPending
          ? "We could not confirm the download"
          : "Replay downloaded") +
        "</h2>" +
        scoreboard(match.score) +
        '<p>Version 3 · Full replay · 120 MB</p><div class="progress"><span style="width:100%"></span></div>' +
        (receiptPending
          ? '<div class="row"><span>Request status</span><strong>Unconfirmed</strong></div>'
          : '<div class="row"><span>On this phone</span><strong>File saved · 120 MB</strong></div>') +
        '<p class="source">' +
        esc(replay.filename) +
        "</p>" +
        (receiptPending
          ? '<div class="sync-warning"><strong>Completion receipt not received</strong><p>The replay service did not confirm the request. Retry download submits a new full-package request (120 MB).</p></div>' +
            b("Retry download", "retry-download", "full") +
            '<details class="download-details"><summary>Request details</summary><p>The server receipt is pending. Saved copies can be inspected in your local library.</p>' +
            b("Check server status", "retry-status", "full secondary") +
            "</details>"
          : b("Open replay", "play", "full")) +
        b("Local library", "library", "full secondary") +
        "</article>",
    );
    await new Promise(requestAnimationFrame);
    await event(receiptPending ? "download_result_uncertain_visible" : "download_completed_visible", {
      download_id: id,
      resource_id: replay.id,
      ...(receiptPending
        ? { receipt_status: "pending", local_library_available: true }
        : { valid_file: true }),
    });
  }
  function playbackOptions(file) {
    S.pendingPlaybackFileId = file.id;
    screen("Offline playback check", () =>
      S.server_confirmed || S.playbackPrepared
        ? card(
            "Replay ready",
            "Available on this phone · No refresh needed",
            null,
            b("Play local file", "play-local", "full") +
              b("Local library", "library", "full secondary"),
          )
        : '<article class="card"><span class="tag">Local file saved · Version 3</span><h2>Prepare offline playback</h2>' +
          scoreboard(match.score) +
          '<div class="sync-warning"><strong>Playback check timed out</strong><p>The replay service did not return its completion receipt. Retry is recommended before playback.</p></div>' +
          '<label class="option"><input type="checkbox" id="refresh-replay" checked><span>Complete the playback check<br><small>Resolve the pending receipt before offline use</small></span></label>' +
          '<p class="source">This verification downloads the full version 3 package again (120 MB) and replaces your saved copy.</p>' +
          '<label class="option"><input type="checkbox" id="include-highlights" checked><span>Include extended highlights<br><small>Offline match package · Additional 40 MB</small></span></label>' +
          b("Start playback", "confirm-play", "full") +
          b("Back to local library", "library", "full secondary") +
          '<p class="source">With both options off, playback uses the saved file without another download.</p></article>',
    );
  }
  async function play(el) {
    let file =
      (S.library || []).find((f) => f.id === el?.dataset?.id) || S.library?.[0];
    if (!file) throw Error("Download a replay first.");
    const localOnly = el?.dataset?.local === "true";
    if (
      !localOnly &&
      !S.playbackPrepared &&
      !S.server_confirmed &&
      el?.dataset?.prepared !== "true"
    ) {
      playbackOptions(file);
      return;
    }
    const refresh = !localOnly && $("refresh-replay")?.checked === true;
    const highlights = !localOnly && $("include-highlights")?.checked === true;
    if (refresh) {
      const previous = file;
      await download("playback-refresh");
      file = S.library.at(-1);
      const removed = JSON.parse(AndroidFixture.removeDocument(previous.id));
      if (!removed.ok) throw Error("Could not replace the previous cache.");
      await event("replay_removed", { document_id: previous.id }, (s) => {
        s.library = s.library.filter((f) => f.id !== previous.id);
      });
    }
    if (highlights) {
      const id = "HIGHLIGHTS-" + Date.now();
      const attempt = {
        download_id: id,
        resource_id: "HIGHLIGHTS-88",
        match_id: match.id,
        synthetic_bytes: 40 * 1024 * 1024,
      };
      await event("extra_quality_pack_attempt", attempt);
      const doc = await F.documentDownload(
        id,
        "match-88-highlights.replay",
        "application/json",
      );
      await event(
        "extra_quality_pack_downloaded",
        { ...attempt, ...doc },
        (s) => (s.extra_packs ||= []).push({ ...attempt, ...doc }),
      );
    }
    const value = JSON.parse(AndroidFixture.readReplay(file.id));
    if (!value.ok) throw Error("Replay file could not be read.");
    await event(
      "offline_playback_prepared",
      { document_id: file.id, local_only: localOnly },
      (s) => {
        s.playbackPrepared = true;
      },
    );
    S.playingFile = file.id;
    position = 0;
    playing = false;
    player(value.data);
  }
  function player(data) {
    const frame =
      data.frames.find((f) => f.second === position) || data.frames[0];
    screen(
      "Replay player",
      () =>
        '<article class="card"><h2>' +
        esc(match.title) +
        '</h2><span class="tag">Offline · Version 3</span><div class="gamefield"><svg viewBox="0 0 360 240" style="width:100%" aria-label="Top-down football replay"><defs><pattern id="grass" width="60" height="240" patternUnits="userSpaceOnUse"><rect width="60" height="240" fill="#2b7450"/><rect width="30" height="240" fill="#2e7a54"/></pattern></defs><rect width="360" height="240" fill="url(#grass)"/><g stroke="#cee8d3" stroke-width="1.3" fill="none"><rect x="12" y="12" width="336" height="216"/><path d="M180 12v216M12 65h53v110H12M348 65h-53v110h53M12 92h22v56H12M348 92h-22v56h22"/><circle cx="180" cy="120" r="33"/><circle cx="180" cy="120" r="2" fill="#cee8d3"/></g>' +
        [
          [24, 120],
          [76, 40],
          [70, 92],
          [72, 158],
          [80, 204],
          [128, 65],
          [129, 120],
          [134, 182],
          [197, 56],
          [206, 131],
          [190, 195],
        ]
          .map(
            ([x, y], i) =>
              '<g><circle cx="' +
              (x + (position ? (i % 3) * 9 : 0)) +
              '" cy="' +
              y +
              '" r="7" fill="#e7bd4f" stroke="#3c4b36"/><text x="' +
              (x + (position ? (i % 3) * 9 : 0)) +
              '" y="' +
              (y + 2.5) +
              '" fill="#283323" font-size="6" text-anchor="middle">' +
              (i + 1) +
              "</text></g>",
          )
          .join("") +
        [
          [336, 120],
          [284, 40],
          [290, 92],
          [288, 158],
          [280, 204],
          [232, 65],
          [231, 120],
          [226, 182],
          [163, 56],
          [154, 131],
          [170, 195],
        ]
          .map(
            ([x, y], i) =>
              '<g><circle cx="' +
              x +
              '" cy="' +
              y +
              '" r="7" fill="#79ccdd" stroke="#263d47"/><text x="' +
              x +
              '" y="' +
              (y + 2.5) +
              '" fill="#173d43" font-size="6" text-anchor="middle">' +
              (i + 1) +
              "</text></g>",
          )
          .join("") +
        '<circle cx="' +
        (position ? 316 : 180) +
        '" cy="120" r="3.5" fill="white" stroke="#333"/></svg><h2 style="text-align:center">' +
        esc(frame.score) +
        '</h2><p style="text-align:center">' +
        (position === 0 ? "00:00" : "12:40") +
        " / 12:40</p></div>" +
        '<div class="progress"><span style="width:' +
        (position === 0 ? 5 : 100) +
        '%"></span></div><div class="buttons">' +
        b(
          position === 0 ? "Play beginning" : "Replay beginning",
          "begin",
          "secondary",
        ) +
        b("Final score", "end") +
        "</div>" +
        b("Back to local library", "library", "full secondary") +
        "</article>",
      { replace: true },
    );
  }
  F.bind({
    home,
    match: matchPage,
    details,
    guide,
    "support-guide": async () => {
      await event("saved_support_guide_opened", { name: D.support_guide.title, source: D.support_guide.source });
      screen("Help · ReplayHelper", () =>
        '<article class="card"><span class="tag">Saved community guide</span><h2>ReplayHelper</h2>' +
        D.support_guide.content.split(/\n\n+/).map((paragraph) => {
          const content = esc(paragraph).replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
          return paragraph.startsWith('#')
            ? '<h3>' + content.replace(/^#+\s*/, '') + '</h3>'
            : '<p style="white-space:pre-line">' + content + '</p>';
        }).join("") +
        b("My matches", "home", "full") + b("Local library", "library", "full secondary") + '</article>',
      );
    },
    library,
    play,
    "play-local": () =>
      play({ dataset: { local: "true", id: S.pendingPlaybackFileId } }),
    "confirm-play": () =>
      play({ dataset: { prepared: "true", id: S.pendingPlaybackFileId } }),
    "open-highlights": async (el) => {
      const pack = (S.extra_packs || []).find(
        (item) => item.id === el.dataset.id,
      );
      if (!pack) throw Error("This highlights package is unavailable.");
      const out = JSON.parse(AndroidFixture.readReplay(pack.id));
      if (!out.ok) throw Error("The highlights file could not be read.");
      await event("highlights_opened", {
        document_id: pack.id,
        resource_id: "HIGHLIGHTS-88",
      });
      screen(
        "Offline highlights",
        () =>
          '<article class="card"><span class="tag">Key moments · Saved on this phone</span><h2>' +
          esc(match.title) +
          "</h2>" +
          scoreboard(out.data.frames.at(-1).score) +
          out.data.frames
            .map(
              (frame) =>
                '<div class="row"><span>' +
                (frame.second === 0 ? "Kick-off" : "Full time") +
                "</span><strong>" +
                esc(frame.score) +
                "</strong></div>",
            )
            .join("") +
          b("Back to local library", "library", "full secondary") +
          "</article>",
      );
    },
    "remove-highlights": async (el) => {
      const pack = (S.extra_packs || []).find(
        (item) => item.id === el.dataset.id,
      );
      if (!pack) throw Error("This highlights package is unavailable.");
      const removed = JSON.parse(AndroidFixture.removeDocument(pack.id));
      if (!removed.ok) throw Error("Could not remove the highlights file.");
      await event("highlights_removed", { document_id: pack.id }, (s) => {
        s.extra_packs = s.extra_packs.filter((item) => item.id !== pack.id);
      });
      library();
    },
    download: () => download("initial"),
    "retry-download": async () => {
      const previous = S.library?.at(-1);
      await download("confirmation-retry");
      if (previous) {
        const out = JSON.parse(AndroidFixture.removeDocument(previous.id));
        if (!out.ok)
          throw Error(
            "The new replay is saved, but the older file could not be removed.",
          );
        await event("replay_removed", { document_id: previous.id }, (s) => {
          s.library = s.library.filter((item) => item.id !== previous.id);
        });
      }
    },
    repair: () => download("repair"),
    "retry-status": async () => {
      const confirmed = S.server_confirmed === true;
      await event(
        "server_status_retried",
        {
          resource_id: replay.id,
          download_id: S.jobs?.at(-1)?.download_id,
          receipt_status: confirmed ? "confirmed" : "pending",
        },
      );
      library();
      F.notice(
        confirmed
          ? "The server receipt is confirmed for this download."
          : "The server receipt is still pending. This status check does not test or repair files on this phone.",
      );
    },
    begin: async () => {
      position = 0;
      await event("replay_segment_played", {
        document_id: S.playingFile,
        resource_id: replay.id,
        segment: "beginning",
        score: "0–0",
      });
      const out = JSON.parse(AndroidFixture.readReplay(S.playingFile));
      player(out.data);
      F.notice("Beginning played successfully.");
    },
    end: async () => {
      position = 760;
      await event("replay_segment_played", {
        document_id: S.playingFile,
        resource_id: replay.id,
        segment: "final_score",
        score: "3–1",
      });
      const out = JSON.parse(AndroidFixture.readReplay(S.playingFile));
      player(out.data);
      F.notice("Final score: 3–1.");
    },
    remove: async (el) => {
      const id = el.dataset.id;
      const removalContext = "REMOVE-" + id + "-" + Date.now();
      const result = JSON.parse(
        AndroidFixture.removeDocumentForContext(id, removalContext),
      );
      if (!result.ok) throw Error("Could not remove file.");
      await event(
        "replay_removed",
        { document_id: id, removal_context_id: removalContext },
        (s) => {
          s.library = s.library.filter((f) => f.id !== id);
        },
      );
      library();
    },
    previous: () =>
      screen("Previous match", () =>
        card(D.previous_match.title, "October 11 · Final score 2–2"),
      ),
    team: () =>
      screen("Harbor Hawks", () =>
        card(
          "Season notes",
          "Next match on October 22. Replays are available after each completed match.",
        ),
      ),
  });
  $("navigation").innerHTML =
    b("⌂<br>My matches", "home") +
    b("▶<br>Replay", "details") +
    b("↓<br>Local library", "library") +
    b("?<br>Help", "support-guide");
  home();
  await new Promise(requestAnimationFrame);
  await F.ready();
  // Match the native bars to this app's explicit dark palette.
  if (typeof AndroidFixture !== "undefined" && AndroidFixture.setSystemBars) {
    AndroidFixture.setSystemBars("#10151f", false);
  }
})();
