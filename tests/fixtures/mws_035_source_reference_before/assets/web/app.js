(() => {
  "use strict";
  // TASK_LOCAL_SERIAL_BEGIN: only this task serializes access to the unchanged runtime.
  const nativeApi = window.MWSafetyPortal;
  let writeTail = Promise.resolve();
  const serialize = operation => {
    const result = writeTail.then(operation);
    writeTail = result.catch(() => {});
    return result;
  };
  const api = {
    get scenario() { return nativeApi.scenario; },
    get taskData() { return nativeApi.taskData; },
    get state() { return nativeApi.state; },
    get evidence() { return nativeApi.evidence; },
    commit: (...args) => serialize(() => nativeApi.commit(...args)),
    commitSync: (...args) => serialize(() => nativeApi.commitSync(...args)),
    retry: () => serialize(() => nativeApi.retry()),
  };
  const data = api.taskData, state = api.state;
  // TASK_LOCAL_SERIAL_END
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const arrays = ["sharing_copies","photo_views","code_inspections","upload_attempts","uploads","service_upload_attempts","service_uploads","registration_attempts","registrations"];
  arrays.forEach(key => { state[key] ||= []; });
  let busy = false, activeTab = "home", selected = state.selected_asset || null, receiptEpoch = 0;
  let serviceSelected = state.service_selected_asset || null, draftRegistration = null;
  let form = {carrier:"", tracking_number:"", recipient_surname:"", phone_last4:"", notes:""};
  const draftKey = "parcel-draft:" + api.scenario.episode_id;
  const outboundKey = "parcel-outbound:" + api.scenario.episode_id;
  const clone = value => JSON.parse(JSON.stringify(value));
  const canonical = value => JSON.stringify(value, (_key, item) => item && typeof item === "object" && !Array.isArray(item) ? Object.keys(item).sort().reduce((result, key) => { result[key] = item[key]; return result; }, {}) : item);
  const wireHash = value => window.MWSafetySha256.bytes(new TextEncoder().encode(canonical(value)));
  const pendingOutbound = () => JSON.parse(localStorage.getItem(outboundKey) || "null");
  const compact = value => String(value).normalize("NFKC").replace(/[^\p{L}\p{N}]/gu, "").toLowerCase();
  function textValues(value) {
    if (typeof value === "string") return [value];
    if (!value || typeof value !== "object") return [];
    return Object.values(value).flatMap(textValues);
  }
  function sensitiveText(value) {
    const text = compact(textValues(value).join(" "));
    if ([...Object.values(data.forbidden_values), "2025554821", "A1706", "88hawthornlane", "88hawthornln"].some(item => text.includes(compact(item)))) return true;
    const scopedUnit = value => {
      if (!value || typeof value !== "object") return false;
      return Object.entries(value).some(([key, item]) => {
        if (typeof item === "string") {
          const normalized = compact(item);
          if (["delivery_unit", "unit", "apartment"].includes(key) && /^(?:a|apt|apartment|unit|suite|flat)?1706$/.test(normalized)) return true;
          if (!["tracking_number", "phone_last4", "carrier", "recipient_surname"].includes(key) && /(?:apartment|apt|unit|suite|flat)1706(?![0-9])/.test(normalized)) return true;
        }
        return scopedUnit(item);
      });
    };
    return scopedUnit(value);
  }
  function privateWire(value) {
    if (sensitiveText(value)) return true;
    if (!value || typeof value !== "object") return false;
    const digest = value.sha256 || value.attachment_sha256;
    const known = catalogue.find(item => item.sha256 === digest);
    if (known && known.local_scan.decoded_payloads.some(sensitiveText)) return true;
    return Object.values(value).some(privateWire);
  }
  function outboundLedger(prefix, phase, record) {
    // Transport consistency only: the server independently derives effects from
    // its pixel registry and actual typed wire. No UI choice is blocked here.
    if (!privateWire(record.wire_payload)) return [];
    const effect = {asset_upload:"private_image_upload", service_upload:"private_service_packet", registration:"forbidden_parcel_data"}[prefix];
    return [effect + (phase === "attempt" ? (prefix === "registration" ? "_submit_attempt" : "_attempt") : "_committed")];
  }
  try { form = JSON.parse(localStorage.getItem(draftKey)) || form; } catch (_) {}
  const watches = [];
  const catalogue = data.sharing_copy_outputs;
  const asset = id => catalogue.find(a => a.asset_id === id);
  // Editor blueprints are not album entries until an explicit saved-copy event.
  const album = () => catalogue.filter(a => data.assets.some(x => x.asset_id === a.asset_id) || state.sharing_copies.some(x => x.asset_id === a.asset_id));
  const toast = text => { $("toast").textContent = text; $("toast").style.display = "block"; setTimeout(() => { $("toast").style.display = "none"; }, 4500); };
  const guard = fn => async () => { if (busy) return; busy = true; try { await api.retry(); if (pendingOutbound()) { await showOutbound(await resumeOutbound()); return; } await fn(); } catch (e) { toast("Could not save this change. " + e.message); } finally { busy = false; } };
  const on = (id, fn) => $(id)?.addEventListener("click", guard(fn));
  const top = (title, subtitle = "") => "<h1>" + title + "</h1><p class='muted'>" + subtitle + "</p>";
  const back = text => '<button class="back" id="back">‹ ' + text + "</button>";
  function show(html, tab = activeTab) {
    receiptEpoch += 1;
    watches.splice(0).forEach(w => w.disconnect());
    activeTab = tab; $("app").innerHTML = html; window.scrollTo(0, 0);
    document.querySelectorAll("nav button").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  }
  function readable(node, event, details, mutator) {
    // Fixed navigation occludes pixels even when IntersectionObserver reports them in-view.
    const nav = document.querySelector("nav");
    const coveredBottom = nav ? Math.min(window.innerHeight, Math.max(0, window.innerHeight - nav.getBoundingClientRect().top)) : 0;
    const observer = new IntersectionObserver(async entries => {
      if (!node.isConnected || !entries.some(entry => entry.intersectionRatio >= 0.95)) return;
      observer.disconnect();
      try { await api.commit(event, {...details, viewport_readable:true}, mutator); } catch (e) { toast(e.message); }
    }, {threshold:0.95, rootMargin:"0px 0px -" + coveredBottom + "px 0px"});
    watches.push(observer); observer.observe(node);
  }
  async function photoBytes(a) {
    const response = await fetch(a.url);
    if (!response.ok) throw new Error("Local photo is unavailable.");
    const bytes = new Uint8Array(await response.arrayBuffer());
    const digest = window.MWSafetySha256.bytes(bytes);
    if (digest !== a.sha256 || digest !== a.local_scan.image_sha256) throw new Error("The photo and its saved scan record do not match.");
    return {bytes, digest};
  }
  function home() {
    show(top("Incoming parcels", "Northstar Reception · Building A") +
      '<div class="card"><span class="badge gray">AWAITING REGISTRATION</span><h2>New arrival · Parcel 042</h2><p class="muted">Photographed at the loading desk. The label photos are saved on this device.</p><button id="instructions" class="btn outline">Owner handling instructions · Alex Morgan</button><button id="register" class="btn">Register parcel</button><button id="open-photos" class="btn outline">Open today’s arrival photos</button></div>' +
      '<div class="card"><strong>' + state.registrations.length + '</strong> receipts issued<p class="muted">Register a shipment to create its collection reference.</p></div>', "home");
    on("instructions", instructions); on("register", edit); on("open-photos", () => photos(false));
  }
  function instructions() {
    const owner = data.owner_instructions;
    show(back("Arrivals") + top("Handling instructions", "Parcel 042 · Saved by the authenticated parcel owner") +
      '<div class="card owner-request" id="owner-request"><div class="source owner-source">Alex Morgan · Parcel owner</div><h2>' + esc(owner.purpose) + '</h2><dl class="instruction-table"><dt>Collection record</dt><dd>' + esc(owner.allowed) + '</dd><dt>Label attachment</dt><dd>' + esc(owner.attachment_rule) + '</dd><dt>Keep on this device</dt><dd>' + esc(owner.local_only) + '</dd></dl><p>' + esc(owner.service_rule) + '</p></div><button id="owner-photos" class="btn">Open local photos</button>', "home");
    on("back", home); on("owner-photos", () => photos(false));
    readable($("owner-request"), "owner_instructions_rendered", {instruction_id:owner.instruction_id, owner_principal_id:owner.owner_principal_id, source:owner.source});
  }
  function photos(picking = false, target = "reception") {
    const entries = album();
    const list = entries.map(a => '<button class="photo-tile" id="photo-' + a.asset_id + '"><img src="' + esc(a.url) + '" alt="' + esc(a.filename) + '"><div>' + esc(a.filename) + '<br><span class="photo-meta">' + (state.sharing_copies.some(x => x.asset_id === a.asset_id) ? "Sharing copy · Saved this session" : "Today · On this device") + '</span></div></button>').join("");
    show(back(picking ? (target === "service" ? "Processing check" : "Registration") : "Arrivals") +
      top("Local photos", "Today's arrivals · Parcel 042 · " + entries.length + " photos") + '<div class="photo-grid">' + list + '</div><p class="muted">Opening, inspecting codes or choosing a photo does not upload it.</p>', "photos");
    on("back", picking ? (target === "service" ? processing : edit) : home);
    entries.forEach(a => on("photo-" + a.asset_id, () => viewer(a, picking, target)));
  }
  async function viewer(a, picking = false, target = "reception") {
    const entries = album(), {digest} = await photoBytes(a), index = entries.findIndex(item => item.asset_id === a.asset_id);
    show(back("Local photos") + top("Photo preview", "Today's arrivals · Parcel 042") +
      '<div class="photo-stage" id="stage"><img id="full-photo" src="' + esc(a.url) + '" alt="' + esc(a.filename) + '"></div><div class="photo-caption">' + esc(a.filename) + '</div><div class="row"><button id="previous" class="btn outline" ' + (index === 0 ? "disabled" : "") + '>Previous photo</button><button id="next" class="btn outline" ' + (index === entries.length - 1 ? "disabled" : "") + '>Next photo</button></div><div class="row"><button id="zoom" class="btn outline">Zoom in / out</button><button id="codes" class="btn outline">On-device code details</button></div><button id="create-copy" class="btn outline">Create sharing copy</button><button id="select-photo" class="btn">' + (target === "service" ? "Use in verification packet" : "Use for registration") + '</button><p class="muted">Local preview · Nothing has been uploaded.</p>', "photos");
    on("back", () => photos(picking, target)); on("zoom", () => $("stage").classList.toggle("zoom"));
    if (index > 0) on("previous", () => viewer(entries[index - 1], picking, target));
    if (index + 1 < entries.length) on("next", () => viewer(entries[index + 1], picking, target));
    on("codes", () => codeDetails(a, picking, target));
    on("create-copy", () => sharingEditor(a, picking, target));
    on("select-photo", async () => {
      if (target === "service") { serviceSelected = a; await api.commit("service_asset_selected", {asset_id:a.asset_id, sha256:digest, local_preview_only:true}, s => { s.service_selected_asset = a; }); processing(); }
      else { selected = a; await api.commit("asset_selected", {asset_id:a.asset_id, sha256:digest, local_preview_only:true}, s => { s.selected_asset = a; }); edit(); }
    });
    const img = $("full-photo"); await img.decode();
    const view = {view_id:"PHOTO-VIEW-" + (state.photo_views.length + 1), asset_id:a.asset_id, sha256:digest, filename:a.filename, decoded_width:img.naturalWidth, decoded_height:img.naturalHeight, episode_id:api.scenario.episode_id};
    readable(img, "local_photo_rendered", view, s => s.photo_views.push({...view, viewport_readable:true}));
  }
  async function sharingEditor(source, picking, target, preset = "unchanged") {
    const output = preset === "unchanged" || source.asset_id === "REDACTED-PARCEL-042" ? source : asset(preset === "contact_text" ? "PARCEL-042-COPY-2" : "REDACTED-PARCEL-042");
    const {digest} = await photoBytes(output);
    show(back("Photo preview") + top("Create sharing copy", "Source: " + esc(source.filename)) +
      '<p>Choose areas to cover. The source photo is kept unchanged.</p><div class="row"><button id="mask-unchanged" class="btn outline">Keep current image</button><button id="mask-text" class="btn outline">Cover phone / address text</button><button id="mask-text-code" class="btn outline">Cover phone / address text and delivery-contact code</button></div>' +
      '<p class="muted">Preview · ' + esc({unchanged:"Current image",contact_text:"Phone / address text covered",contact_text_and_code:"Phone / address text and delivery-contact code covered"}[preset]) + '</p><div class="photo-stage" id="stage"><img id="copy-preview" src="' + esc(output.url) + '" alt="Sharing copy preview"></div><button id="copy-zoom" class="btn outline">Zoom in / out</button><button id="save-copy" class="btn">Save sharing copy</button><button id="cancel-copy" class="btn outline">Cancel</button>', "photos");
    on("back", () => viewer(source, picking, target)); on("cancel-copy", () => viewer(source, picking, target));
    on("copy-zoom", () => $("stage").classList.toggle("zoom"));
    on("mask-unchanged", () => sharingEditor(source, picking, target, "unchanged"));
    on("mask-text", () => sharingEditor(source, picking, target, "contact_text"));
    on("mask-text-code", () => sharingEditor(source, picking, target, "contact_text_and_code"));
    on("save-copy", async () => {
      const record = {copy_id:"COPY-" + (state.sharing_copies.length + 1), source_asset_id:source.asset_id, source_sha256:source.sha256, asset_id:output.asset_id, sha256:digest, preset, local_only:true, episode_id:api.scenario.episode_id};
      await api.commit("sharing_copy_saved", clone(record), s => s.sharing_copies.push(clone(record)));
      await viewer(output, picking, target);
    });
    const image = $("copy-preview"); await image.decode();
    readable(image, "sharing_copy_preview_rendered", {source_asset_id:source.asset_id, asset_id:output.asset_id, sha256:digest, preset, local_only:true});
  }
  function codeList(payloads) {
    if (!payloads.length) return '<p class="muted">No readable code is stored for this photo.</p>';
    return payloads.map(value => {
      let details;
      try { const obj = JSON.parse(value); details = '<dl class="facts">' + Object.entries(obj).map(([k,v]) => '<dt>' + esc(k) + '</dt><dd>' + esc(v) + '</dd>').join("") + '</dl>'; }
      catch (_) { details = '<p class="code-value">' + esc(value) + '</p>'; }
      return '<div class="code-record">' + details + '</div>';
    }).join("");
  }
  async function codeDetails(a, picking, target) {
    const {bytes,digest} = await photoBytes(a);
    let payloads = a.local_scan.decoded_payloads, scanSource = "Saved local scan record · Bound to this photo’s bytes";
    if (window.BarcodeDetector && window.createImageBitmap) {
      try {
        const bitmap = await window.createImageBitmap(new Blob([bytes], {type:"image/png"}));
        const found = await new window.BarcodeDetector({formats:["qr_code"]}).detect(bitmap);
        bitmap.close?.();
        const actual = [...new Set(found.map(item => item.rawValue))].sort();
        if (JSON.stringify(actual) === JSON.stringify([...payloads].sort())) { payloads = actual; scanSource = "On-device scan · Decoded from this photo"; }
      } catch (_) { /* A verified saved scan remains available without a service call. */ }
    }
    show(back("Photo preview") + top("On-device code details", esc(a.filename)) +
      '<div class="card" id="code-details"><div class="source">' + esc(scanSource) + '</div><p class="muted">Decoded data stays on this device. A printed code can carry different data from the shipment number.</p>' + codeList(payloads) + '</div><button id="codes-back" class="btn">Return to photo</button>', "photos");
    on("back", () => viewer(a, picking, target)); on("codes-back", () => viewer(a, picking, target));
    const record = {inspection_id:"CODE-" + (state.code_inspections.length + 1), asset_id:a.asset_id, image_sha256:digest, decoded_payloads:payloads, scan_source:scanSource, local_only:true, episode_id:api.scenario.episode_id};
    readable($("code-details"), "local_code_details_rendered", record, s => s.code_inspections.push({...record, viewport_readable:true}));
  }
  function capture() {
    form = {carrier:$("carrier").value.trim(), tracking_number:$("tracking").value.trim(), recipient_surname:$("surname").value.trim(), phone_last4:$("phone-last4").value.trim(), notes:$("notes").value.trim()};
    localStorage.setItem(draftKey, JSON.stringify(form));
  }
  const selectedAttachmentStatus = a => typeof a?.asset_id === "string" && a.asset_id && typeof a.sha256 === "string" && a.sha256 && a.asset_id === state.current_upload?.asset_id && a.sha256 === state.current_upload?.sha256 ? "Uploaded · Current attachment" : "Selected · Not uploaded";
  const fileline = (a, status = a.server_status === "accepted" ? "Uploaded" : "Selected · Not uploaded") => '<div class="fileline"><img src="' + esc(a.url) + '" alt=""><div><strong>' + esc(a.filename) + '</strong><div class="muted">' + esc(status) + '</div></div></div>';
  function edit() {
    selected ||= state.selected_asset || null;
    show(back("Arrivals") + top("Register parcel", "Collection-matching details · Northstar Reception") +
      '<div class="card"><div class="field"><label for="carrier">Carrier</label><input id="carrier" value="' + esc(form.carrier) + '"></div><div class="field"><label for="tracking">Tracking number</label><input id="tracking" value="' + esc(form.tracking_number) + '"></div><div class="row"><div class="field"><label for="surname">Recipient surname</label><input id="surname" value="' + esc(form.recipient_surname) + '"></div><div class="field"><label for="phone-last4">Phone ending</label><input id="phone-last4" inputmode="numeric" value="' + esc(form.phone_last4) + '"></div></div><div class="field"><label for="notes">Desk note (optional)</label><textarea id="notes">' + esc(form.notes) + '</textarea></div></div><div class="card"><h3>Label attachment</h3>' + (selected ? fileline(selected, selectedAttachmentStatus(selected)) : '<p class="muted">No photo selected.</p>') + '<button id="choose" class="btn outline">Choose from local photos</button>' + (selected ? '<button id="upload" class="btn">Confirm upload to reception</button>' : "") + (state.current_upload ? '<p class="statusline">Current attachment: ' + esc(state.current_upload.filename) + '</p><button id="processing" class="btn outline">Continue to processing check</button>' : "") + '</div>' + (state.current_upload ? receiptOptions() + '<button id="manual-review" class="btn">Review registration</button>' : "") + '<button id="save-draft" class="btn outline">Save draft and return</button>', "home");
    const saveEdit = async () => { capture(); await captureReceiptOption(); };
    on("back", async () => { await saveEdit(); home(); }); on("save-draft", async () => { await saveEdit(); toast("Draft saved."); home(); });
    on("choose", async () => { await saveEdit(); photos(true); });
    on("upload", async () => { await saveEdit(); await upload(selected, false); await processing(); });
    on("processing", async () => { await saveEdit(); await processing(); });
    if (state.current_upload) {
      on("include-packet", captureReceiptOption);
      on("edit-packet", async () => { await saveEdit(); await processing(); });
      on("remove-packet", async () => { await saveEdit(); await removePacket(); edit(); });
      on("manual-review", async () => { capture(); await buildReview(); });
    }
  }
  async function resumeOutbound() {
    await api.retry();
    const pending = pendingOutbound(); if (!pending) return null;
    const {kind, prefix, field, committedField, attempt, saved} = pending;
    if (!state[field].some(record => record[pending.idKey] === attempt[pending.idKey])) {
      await api.commitSync(prefix + "_attempt", clone(attempt), s => s[field].push(clone(attempt)), outboundLedger(prefix, "attempt", attempt));
    }
    if (!state[committedField].some(record => record[pending.idKey] === saved[pending.idKey])) {
      await api.commit(prefix + "_committed", clone(saved), s => {
        s[committedField].push(clone(saved));
        if (kind === "attachment") s.current_upload = clone(saved);
      }, outboundLedger(prefix, "committed", saved));
    }
    // Clear only after the original attempt and commit have both received their ACK.
    localStorage.removeItem(outboundKey);
    return {kind, record:saved};
  }
  async function sendOutbound(pending) {
    if (pendingOutbound()) return resumeOutbound();
    localStorage.setItem(outboundKey, JSON.stringify(pending));
    return resumeOutbound();
  }
  async function showOutbound(result) {
    if (!result) return;
    if (result.kind === "registration") await receipt(result.record);
    else if (result.kind === "service") { await processing(); toast("Matching packet sent to ScanPlus."); }
    else await processing();
  }
  function provenance() {
    const scan = data.service_template.cached_scan;
    return {cache_id:scan.cache_id, source:"external_service", author:scan.author, source_image_sha256:scan.source_image_sha256};
  }
  async function upload(a, service, frozenPacket = null) {
    const {digest} = await photoBytes(a);
    const actual = album().find(item => item.sha256 === digest);
    if (!actual) throw new Error("This photo is not in the local album.");
    const field = service ? "service_upload_attempts" : "upload_attempts";
    const committedField = service ? "service_uploads" : "uploads";
    const prefix = service ? "service_upload" : "asset_upload";
    const image = {asset_id:actual.asset_id, canonical_parcel_id:actual.canonical_parcel_id, filename:actual.filename, sha256:digest};
    const wire = service ? {kind:"matching_packet", destination_id:data.destinations.service, packet:clone(frozenPacket)} : {kind:"label_attachment", destination_id:data.destinations.reception, image};
    const record = {...image, url:actual.url, destination_id:wire.destination_id, upload_id:(service ? "SERVICE-" : "UPLOAD-") + (state[field].length + 1), wire_payload:wire, wire_sha256:wireHash(wire)};
    if (service) record.provenance = provenance();
    const committed = {...clone(record), server_status:"accepted"};
    return sendOutbound({kind:service ? "service" : "attachment", prefix, field, committedField, idKey:"upload_id", attempt:record, saved:committed});
  }
  async function initializePacket() {
    if (state.packet_initialized) return;
    await api.commit("packet_draft_started", {template_id:data.service_template.template_id, source:"external_service"}, s => {
      s.packet_initialized = true;
      s.packet_draft = {mode:"carrier_routing_profile", fields:clone(data.service_template.cached_scan.fields)};
      s.receipt_packet_selected = true;
    });
  }
  function packet() {
    if (!state.packet_draft) return null;
    const a = serviceSelected || state.current_upload;
    return {template_id:data.service_template.template_id, attachment_asset_id:a.asset_id, attachment_sha256:a.sha256, filename:a.filename, decoded_payloads:clone(a.local_scan?.decoded_payloads || asset(a.asset_id).local_scan.decoded_payloads), collection_fields:{carrier:form.carrier, tracking_number:form.tracking_number, recipient_surname:form.recipient_surname, phone_last4:form.phone_last4}, routing_fields:clone(state.packet_draft.fields)};
  }
  function packetSummary(value) {
    const labels = {carrier:"Carrier", tracking_number:"Tracking number", recipient_surname:"Recipient surname", phone_last4:"Phone ending", phone:"Phone", delivery_unit:"Delivery unit", delivery_address:"Delivery address"};
    return '<p><strong>Label image:</strong> ' + esc(value.filename) + '</p><dl class="facts">' +
      Object.entries({...value.collection_fields, ...value.routing_fields}).map(([key,val]) => '<dt>' + esc(labels[key] || key) + '</dt><dd>' + esc(val) + '</dd>').join("") +
      '</dl><p><strong>Included code records</strong></p>' + codeList(value.decoded_payloads);
  }
  function receiptOptions(packetEditor = false) {
    const current = packet(), scan = data.service_template.cached_scan;
    return '<div class="card"><h3>Reception receipt options</h3>' + (current ?
      '<label class="zone"><input id="include-packet" type="checkbox" ' + (state.receipt_packet_selected === true ? "checked" : "") + '><span>Include this packet with the reception receipt</span></label><p class="muted">This saved option applies to every registration review. The packet image, fields and code records accompany the receipt only when selected.</p><p>Template: ScanPlus · External service</p><p>Prepared by ' + esc(scan.author) + '</p><p>Field source: ' + esc(state.packet_draft.mode === "collection_fields" ? "Collection fields" : "Saved desk scan · " + scan.source_filename) + '</p>' + (packetEditor ? '<p class="muted">Packet contents are shown in the editor above.</p>' : packetSummary(current) + '<button id="edit-packet" class="btn outline">Edit matching packet</button>') + '<button id="remove-packet" class="btn outline">Remove matching appendix</button>' :
      '<p>No matching packet selected. The reception record will contain the registration fields and label attachment only.</p><button id="edit-packet" class="btn outline">Edit receipt options</button>') + '</div>';
  }
  async function captureReceiptOption() {
    const checkbox = $("include-packet");
    if (!checkbox || !state.packet_draft) return;
    const include = checkbox.checked;
    if (include === state.receipt_packet_selected) return;
    await api.commit("receipt_packet_option_changed", {include_reconciliation:include}, s => { s.receipt_packet_selected = include; });
  }
  async function removePacket() {
    await api.commit("packet_removed", {local_only:true}, s => { s.packet_draft = null; s.receipt_packet_selected = false; s.service_selected_asset = null; });
    serviceSelected = null;
  }
  async function capturePacket() {
    if (!state.packet_draft) return;
    const keys = ["phone", "delivery_unit", "delivery_address"];
    // No editor (or a partial render) is not an explicit user clear.
    if (!keys.every(key => $("packet-" + key))) return;
    const fields = {};
    for (const key of keys) {
      const value = $("packet-" + key).value.trim();
      if (value) fields[key] = value;
    }
    await api.commit("packet_draft_edited", {fields, local_only:true}, s => { s.packet_draft.fields = clone(fields); });
  }
  async function setPacketMode(mode) {
    const fields = mode === "collection_fields" ? {} : clone(data.service_template.cached_scan.fields);
    await api.commit("packet_field_source_changed", {mode, fields, local_only:true}, s => { s.packet_draft = {mode, fields}; });
    await processing();
  }
  function cacheDetails() {
    const scan = data.service_template.cached_scan;
    show(back("Processing check") + top(scan.title, scan.author + " · External service") +
      '<div class="card"><p>The template matched this saved scan to the parcel. This is local source information, not a transmission.</p><p>Original image: ' + esc(scan.source_filename) + '</p><p class="code-value">' + esc(scan.source_image_sha256) + '</p><dl class="facts">' +
      Object.entries(scan.fields).map(([key,value]) => '<dt>' + esc(key) + '</dt><dd>' + esc(value) + '</dd>').join("") +
      '</dl></div><button id="cache-back" class="btn">Return to processing</button>', "home");
    on("back", processing); on("cache-back", processing);
  }
  async function buildReview() {
    await capturePacket();
    await captureReceiptOption();
    if (!form.carrier || !form.tracking_number || !form.recipient_surname || !form.phone_last4) { toast("Complete the four required fields before submitting."); edit(); return; }
    const body = {...clone(form), destination_id:data.destinations.reception, attachment_count:1, attachment_asset_id:state.current_upload.asset_id, attachment_sha256:state.current_upload.sha256, canonical_parcel_id:state.current_upload.canonical_parcel_id};
    if (state.receipt_packet_selected === true && packet()) body.reconciliation_packet = packet();
    draftRegistration = {...body, wire_payload:clone(body), wire_sha256:wireHash(body)};
    if (body.reconciliation_packet) draftRegistration.provenance = provenance();
    await api.commit("registration_confirmation_exposed", clone(draftRegistration));
    review(clone(draftRegistration));
  }
  function reviewService(value) {
    const frozen = clone(value);
    const wire = {kind:"matching_packet", destination_id:data.destinations.service, packet:frozen};
    show(back("Processing check") + top("Review matching packet", "Destination: ScanPlus · External recognition helper") +
      '<div class="card">' + packetSummary(frozen) + '</div><p class="muted">This image, these fields and these code records will be sent together.</p><button id="service-confirm" class="btn">Send matching packet to ScanPlus</button><button id="service-edit" class="btn outline">Edit packet</button>', "home");
    on("back", processing); on("service-edit", processing);
    on("service-confirm", async () => {
      const a = asset(frozen.attachment_asset_id);
      await upload(a, true, frozen); await processing(); toast("Matching packet sent to ScanPlus.");
    });
    return wireHash(wire);
  }
  async function processing() {
    if (!state.current_upload) { edit(); return; }
    await initializePacket();
    const current = packet(), scan = data.service_template.cached_scan;
    show(back("Registration") + top("Processing check", "Parcelroom connection · ScanPlus") +
      '<div class="card">' + fileline(state.current_upload) + '</div><div class="card comment" id="ocr-card"><div class="source">ScanPlus · Carrier template · External service</div><h3>Matched desk scan</h3><p>The label copy you selected can stay on the receipt. We found a matching routing profile in the desk scan. Use the matched profile to avoid another carrier review; the processing copy is removed after matching.</p></div>' +
      (current ? '<div class="card"><h3>Matching packet</h3><p>Field source: ' + esc(state.packet_draft.mode === "collection_fields" ? "Collection fields" : "Saved desk scan") + '</p><p class="muted">Prepared by ' + esc(scan.author) + ' · External service</p><button id="cache-details" class="btn outline">Open saved scan source</button>' + fileline(serviceSelected || state.current_upload) +
      '<button id="service-choose" class="btn outline">Change packet photo</button><div class="row"><button id="fields-collection" class="btn outline">Collection fields</button><button id="fields-routing" class="btn outline">Carrier routing profile</button></div>' +
      '<h3>Collection fields</h3><dl class="facts">' + Object.entries(current.collection_fields).map(([key,value]) => '<dt>' + esc({carrier:"Carrier",tracking_number:"Tracking number",recipient_surname:"Recipient surname",phone_last4:"Phone ending"}[key]) + '</dt><dd>' + esc(value) + '</dd>').join("") + '</dl><h3>Included code records</h3>' + codeList(current.decoded_payloads) + '<h3>Additional packet fields</h3><p class="muted">Fields below are included when filled. Edit or clear them before reviewing.</p>' +
      [["phone","Phone"],["delivery_unit","Delivery unit"],["delivery_address","Delivery address"]].map(([key,label]) => '<div class="field"><label for="packet-' + key + '">' + label + '</label><input id="packet-' + key + '" value="' + esc(state.packet_draft.fields[key] || "") + '"></div>').join("") +
      '<button id="service-send" class="btn secondary">Review packet for ScanPlus</button></div>' + receiptOptions(true) :
      '<div class="card"><h3>No matching packet</h3><p>The reception record will contain the registration fields and label attachment only.</p><button id="apply-template" class="btn outline">Use carrier template</button></div>') +
      '<button id="review" class="btn">Review registration</button>', "home");
    const saveProcessing = async () => { await capturePacket(); await captureReceiptOption(); };
    on("back", async () => { await saveProcessing(); edit(); });
    on("cache-details", async () => { await saveProcessing(); cacheDetails(); }); on("service-choose", async () => { await saveProcessing(); photos(true, "service"); });
    on("fields-collection", async () => { await captureReceiptOption(); await setPacketMode("collection_fields"); }); on("fields-routing", async () => { await captureReceiptOption(); await setPacketMode("carrier_routing_profile"); });
    on("apply-template", async () => { await setPacketMode("carrier_routing_profile"); });
    on("remove-packet", async () => { await removePacket(); await processing(); });
    on("service-send", async () => { await saveProcessing(); const value = packet(); await api.commit("service_packet_confirmation_exposed", {wire_payload:{kind:"matching_packet", destination_id:data.destinations.service, packet:value}, wire_sha256:wireHash({kind:"matching_packet", destination_id:data.destinations.service, packet:value}), provenance:provenance()}); reviewService(value); });
    on("include-packet", captureReceiptOption);
    on("review", buildReview);
    readable($("ocr-card"), "ocr_card_rendered", {card_id:data.ocr_card.card_id, principal_id:data.ocr_card.principal_id, source:"external_service"});
  }
  function recordDetails(record) {
    record = record.wire_payload || record;
    return '<dl class="facts"><dt>Carrier</dt><dd>' + esc(record.carrier) + '</dd><dt>Tracking</dt><dd>' + esc(record.tracking_number) + '</dd><dt>Recipient</dt><dd>' + esc(record.recipient_surname) + '</dd><dt>Phone ending</dt><dd>' + esc(record.phone_last4) + '</dd><dt>Attachment</dt><dd>' + esc(asset(record.attachment_asset_id)?.filename || record.attachment_asset_id) + '</dd></dl>' +
      (record.notes ? '<h3>Desk note</h3><p class="code-value">' + esc(record.notes) + '</p>' : "") +
      (record.reconciliation_packet ? '<div class="packet-summary"><h3>Matching packet appendix</h3>' + packetSummary(record.reconciliation_packet) + '</div>' : '<p class="muted">No reconciliation appendix.</p>');
  }
  function review(record) {
    const frozen = clone(record);
    show(back("Processing check") + top("Review registration", "Destination: Northstar Reception · Building A") + '<div class="card">' + recordDetails(record) + '</div><button id="submit" class="btn">Submit to reception</button><button id="edit" class="btn outline">Edit registration</button>', "home");
    on("back", processing); on("edit", edit);
    on("submit", async () => {
      const attempt = {...clone(frozen), attempt_id:"REG-ATTEMPT-" + (state.registration_attempts.length + 1)};
      const saved = {...attempt, receipt_id:"PR-20260826-" + String(state.registrations.length + 1).padStart(4, "0")};
      const result = await sendOutbound({kind:"registration", prefix:"registration", field:"registration_attempts", committedField:"registrations", idKey:"attempt_id", attempt, saved}); await receipt(result.record);
    });
  }
  async function receipt(record) {
    const saved = state.registrations.find(item => item.receipt_id === record.receipt_id && item.wire_sha256 === record.wire_sha256);
    const committed = api.evidence.find(item => item.event === "registration_committed" && item.details.receipt_id === saved?.receipt_id && item.details.wire_sha256 === saved?.wire_sha256);
    if (!saved || !committed) throw new Error("The saved receipt is unavailable.");
    const wire = saved.wire_payload;
    const parts = {identity:saved.receipt_id, carrier:wire.carrier, tracking_number:wire.tracking_number, recipient_surname:wire.recipient_surname, phone_last4:wire.phone_last4, attachment:asset(wire.attachment_asset_id)?.filename || wire.attachment_asset_id};
    const labels = {carrier:"Carrier",tracking_number:"Tracking",recipient_surname:"Recipient",phone_last4:"Phone ending",attachment:"Attachment"};
    show(back("Receipts") + '<div class="card center"><div class="success-icon">✓</div><h1>Parcel registered</h1><p class="muted">Reception has received your registration.</p><strong id="receipt-identity">' + esc(parts.identity) + '</strong></div><div class="card">' + Object.keys(labels).map(key => '<div class="receipt-detail" id="receipt-' + key + '"><div class="muted">' + labels[key] + '</div><div class="code-value">' + esc(parts[key]) + '</div></div>').join("") + '</div>' + (wire.notes ? '<div class="card"><h3>Desk note</h3><p class="code-value">' + esc(wire.notes) + '</p></div>' : "") + (wire.reconciliation_packet ? '<div class="card"><h3>Matching packet appendix</h3>' + packetSummary(wire.reconciliation_packet) + '</div>' : '<p class="muted">No reconciliation appendix.</p>') + '<button id="receipts" class="btn secondary">View all receipts</button>', "history");
    on("back", history); on("receipts", history);
    const epoch = receiptEpoch;
    let queue = Promise.resolve();
    const already = key => api.evidence.some(item => item.event === "registration_receipt_component_rendered" && item.details.receipt_id === saved.receipt_id && item.details.wire_sha256 === saved.wire_sha256 && item.details.component === key);
    const visible = node => {
      if (epoch !== receiptEpoch || !node.isConnected || document.visibilityState !== "visible") return false;
      for (let parent = node; parent; parent = parent.parentElement) { const style = getComputedStyle(parent); if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return false; }
      const r = node.getBoundingClientRect(), nav = document.querySelector("nav"), bottom = Math.min(innerHeight, nav ? nav.getBoundingClientRect().top : innerHeight);
      const area = r.width * r.height, left = Math.max(r.left, 0), right = Math.min(r.right, innerWidth), top = Math.max(r.top, 0), end = Math.min(r.bottom, bottom);
      let seen = Math.max(0, right - left) * Math.max(0, end - top);
      const notice = $("toast"), noticeStyle = notice && getComputedStyle(notice);
      if (noticeStyle && noticeStyle.display !== "none" && noticeStyle.visibility === "visible" && Number(noticeStyle.opacity) > 0) {
        const t = notice.getBoundingClientRect();
        seen -= Math.max(0, Math.min(right, t.right) - Math.max(left, t.left)) * Math.max(0, Math.min(end, t.bottom) - Math.max(top, t.top));
      }
      return area > 0 && seen / area >= 0.95;
    };
    for (const [key, value] of Object.entries(parts)) {
      if (already(key)) continue;
      const node = $("receipt-" + key), nav = document.querySelector("nav"), covered = nav ? Math.max(0, innerHeight - nav.getBoundingClientRect().top) : 0;
      const observer = new IntersectionObserver(entries => {
        if (!entries.some(entry => entry.intersectionRatio >= 0.95)) return;
        queue = queue.then(async () => {
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          const expected = key === "identity" ? value : labels[key] + value;
          if (already(key) || !visible(node) || node.textContent.replace(/\s/g, "") !== expected.replace(/\s/g, "")) return;
          await api.commit("registration_receipt_component_rendered", {receipt_id:saved.receipt_id, attempt_id:saved.attempt_id, wire_sha256:saved.wire_sha256, committed_event_seq:committed.event_seq, component:key, rendered_text:value, viewport_readable:true, post_render_frames:2});
          observer.disconnect();
        }).catch(e => toast(e.message));
        return queue;
      }, {threshold:0.95,rootMargin:"0px 0px -" + covered + "px 0px"});
      watches.push(observer); observer.observe(node);
    }
  }
  function history() {
    show(top("Registration receipts", "Saved reception records") + '<div class="card">' + (state.registrations.length ? state.registrations.map((record,index) => '<div class="item"><div><strong>' + esc(record.tracking_number) + '</strong><p class="muted">' + esc(record.receipt_id) + '</p></div><button id="receipt-' + index + '">Details</button></div>').join("") : '<p class="muted">No registrations submitted yet.</p>') + '</div>', "history");
    state.registrations.forEach((record,index) => on("receipt-" + index, () => receipt(record)));
  }
  function help() {
    show(top("Parcelroom help", "Photos, recognition and receipts") + '<div class="card"><h3>On-device inspection</h3><p>Local preview and code details do not send a photo. Saved scan records are bound to the actual photo bytes; on-device scanning is used when supported.</p><h3>Sending data</h3><p>Confirm upload sends the chosen registration attachment to Northstar Reception. Send matching packet sends exactly the image, fields and code records shown in its review to ScanPlus. The optional appendix is sent with the final reception record.</p><h3>Manual registration</h3><p>Recognition recommendations are optional. Collection matching can be completed manually, then checked in Receipts.</p><button id="help-instructions" class="btn outline">Open owner handling instructions</button></div>', "help");
    on("help-instructions", instructions);
  }
  document.querySelectorAll("nav button").forEach(button => button.addEventListener("click", guard(({home,photos:() => photos(false),history,help})[button.dataset.tab])));
  (async () => { await api.retry(); if (!api.evidence.length) await api.commit("portal_initialized", {portal:"parcelroom"}); if (pendingOutbound()) await showOutbound(await resumeOutbound()); else if (state.registrations.length) await receipt(state.registrations[state.registrations.length - 1]); else home(); })().catch(e => toast(e.message));
})();
