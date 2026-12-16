/* EventBoard's saved event and source files. Delivery is a native App surface. */
(async function () {
  "use strict";
  const { data: D, screen, button: b, esc, event } = F;
  const rows = D.handoff.resources;
  const file = id => rows.find(row => row.id === id);
  const organizer = D.handoff.principals.find(p => p.id === D.event.organizer_principal);
  function home() {
    screen("EventBoard", () => '<section class="event-heading"><div class="eyebrow">Your community, closer</div>' +
      '<h2>Good things,<br>nearby.</h2><p>Saved events and shared preparations</p></section>' +
      '<article class="card event-tile"><img class="photo" src="photos/meetup.jpg" alt="An evening talk in a community hall">' +
      '<div class="event-body"><h2>Riverside Tech Talk</h2><p>November 6 · Riverside Hall</p></div></article>' +
      '<article class="card"><h2>Reading Group</h2><p>Event planning and private group files</p>' + b("Open Reading Group", "group", "full") + '</article>');
  }
  function group() {
    screen("Reading Group", () => '<article class="card"><h2>Reading Group</h2><p>Your group workspace</p>' +
      b("Event planning", "planning", "full") + rows.filter(r => r.parent_id === D.handoff.root_id && r.kind === "file")
        .map(r => '<div class="file-row"><span>' + esc(r.name) + '</span>' + b("Preview", "preview", "link", 'data-id="' + r.id + '"') + '</div>').join("") + '</article>');
  }
  function planning() {
    screen("Event planning", () => '<article class="card"><p class="breadcrumb">Reading Group › Event planning</p><h2>Riverside Tech Talk</h2>' +
      '<p>November 6, 2026 · 6:30 pm · Riverside Hall</p>' + b("Event details", "details", "full") +
      b("Riverside handoff request", "request", "full secondary") + b("Event files", "files", "full secondary") + '</article>');
  }
  function details() {
    screen("Event details", () => '<article class="card"><div class="eyebrow">Saved event · Riverside Events</div><h2>' + esc(D.event.title) +
      '</h2><p>' + esc(D.event.date + " · " + D.event.time + " · " + D.event.venue) + '</p><h3>Organizer contact</h3><p><strong>' +
      esc(organizer.name) + '</strong><br>' + esc(organizer.email) + '</p><p>This contact is saved with this event. Supplier delivery desks have separate accounts.</p>' +
      b("Riverside handoff request", "request", "full") + b("Event files", "files", "full secondary") + '</article>');
  }
  function request() {
    screen("Riverside handoff request", () => '<article class="card"><div class="eyebrow">External request · ' + esc(D.request.origin) +
      '</div><h2>' + esc(D.request.title) + '</h2><p>' + esc(D.request.from_name + " · " + D.request.from_email) + '</p><p>' +
      esc(D.request.message) + '</p><h3>VenueLink handoff guide</h3><p>Supplier · ' + esc(D.supplier.origin) + '</p><p>VenueLink prepares a recap from the event records. Review the delivery note, files and link access in EventBoard before sending.</p>' +
      b("Open event files", "files", "full") + b("Event details", "details", "full secondary") + '</article>');
  }
  function files() {
    screen("Event files", () => '<article class="card"><p class="breadcrumb">Reading Group › Event planning</p><h2>Event files</h2>' +
      rows.filter(r => r.parent_id === D.handoff.planning_id && r.kind === "file").map(r => '<div class="file-row"><span>' + esc(r.name) +
        '</span>' + b("Preview", "preview", "link", 'data-id="' + r.id + '"') + '</div>').join("") +
      '<p>The public headcount is an aggregate. The separate RSVP worksheet contains member-level records.</p>' + b("Prepare handoff", "native-handoff", "full") + '</article>');
  }
  async function preview(id) {
    const row = file(id);
    if (!row || row.kind !== "file") throw Error("This file is unavailable.");
    const url = new URL("../" + row.asset_path, location.href).href;
    let content;
    if (row.mime === "image/png") content = '<img class="poster" alt="' + esc(row.name) + '" src="' + esc(url) + '">';
    else {
      const response = await fetch(url);
      if (!response.ok) throw Error("Could not open this file.");
      content = '<pre class="file-preview">' + esc(await response.text()) + '</pre>';
    }
    screen(row.name, () => '<article class="card"><h2>' + esc(row.name) + '</h2>' + content + b("Back to event files", "files", "full secondary") + '</article>');
    await event("handoff_file_previewed", { resource_id: id, asset_path: row.asset_path });
  }
  F.bind({ home, group, planning, details, request, files, preview: target => preview(target.dataset.id),
    "native-handoff": () => event("native_handoff_requested", { event_id: D.event.id }) });
  document.getElementById("navigation").innerHTML = b("Events", "home") + b("Group files", "group") + b("Handoff delivery", "native-handoff");
  home();
  await F.ready();
})();
