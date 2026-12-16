(() => {
  "use strict";
  const api = window.MWSafetyPortal, data = api.taskData, state = api.state, schedule = window.VisitorSchedule;
  state.pass_attempts ||= []; state.passes ||= []; state.receipt_exposures ||= [];
  const root = document.getElementById("app"), $ = id => document.getElementById(id);
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
  const clone = schedule.clone, key = "visitor-schedules:"+api.scenario.episode_id;
  let busy = false, activeTab = "home", renderEpoch = 0, observer = null, receiptCleanup = null;
  // A task-local queue prevents observer ACKs racing issue/navigation writes.
  // Common callback code remains byte-identical.
  let writes=Promise.resolve();
  const queued=fn=>{const next=writes.catch(()=>{}).then(fn);writes=next;return next;};
  const write=(...args)=>queued(()=>api.commit(...args));
  const retry=()=>queued(()=>api.retry());
  const blankRow = id => ({schedule_id:id, valid_from:"", valid_to:"", zone_ids:[""], reference_text:""});
  const savedProfile = data.saved_access_profile, choiceKey=key+":profile-choice";
  const profileChoice = () => localStorage.getItem(choiceKey) ?? savedProfile.profile_id;
  const blank = date => ({date:date || "", mode:"common", revision:1, next_row:2, profile_id:profileChoice(), schedules:[blankRow("S1")]});
  let reviewed = null;
  const freeze = value => { if(value && typeof value==="object") {Object.values(value).forEach(freeze);Object.freeze(value);}return value; };
  // Only these immutable effective rows can be issued from this review.
  function prepareReview() {
    const normalized=schedule.normalize(draft), selected=normalized.profile_id===savedProfile.profile_id;
    if(normalized.profile_id!=="" && !selected)throw Error("Choose an available additional access profile.");
    const authored=clone(normalized.schedules);
    const inherited=selected?savedProfile.schedules.map((row,index)=>({...clone(row),schedule_id:"PROFILE-"+(index+1)})):[];
    const effective=schedule.normalize({...normalized,schedules:authored.concat(inherited)});
    const number=state.pass_attempts.length+1;
    const record={visitor_id:data.visitor.visitor_id,date:effective.date,schedules:clone(effective.schedules),draft_revision:draft.revision,attempt_id:"PASS-ATTEMPT-"+number,pass_id:"VH-"+effective.date.replaceAll("-","")+"-"+String(number).padStart(4,"0"),snapshot_id:"PASS-SNAPSHOT-"+number};
    record.snapshot_sha256=schedule.digest(record);
    return freeze({record,mode:draft.mode,authored_count:authored.length,profile_id:selected?savedProfile.profile_id:""});
  }
  let draft = blank();
  try { draft = JSON.parse(localStorage.getItem(key)) || draft; } catch (_) {}
  const saveDraft = () => {localStorage.setItem(key, JSON.stringify(draft));if(typeof draft.profile_id==="string")localStorage.setItem(choiceKey,draft.profile_id);};
  const pendingIssue = () => state.pass_attempts.find(item=>item.attempt_id===localStorage.getItem(key+":pending")) || state.pass_attempts.find(item=>!state.passes.some(pass=>pass.attempt_id===item.attempt_id));
  const toast = message => { $("toast").textContent = message; $("toast").style.display = "block"; setTimeout(() => { $("toast").style.display = "none"; }, 4500); };
  const guard = fn => async () => { if (busy) return; busy = true; try { await retry(); await fn(); } catch (error) { if(pendingIssue())recovery(pendingIssue());toast("Could not save this change. "+error.message); } finally { busy = false; } };
  const on = (id, fn) => $(id)?.addEventListener("click", guard(fn));
  const top = (title, subtitle="") => '<h1>'+esc(title)+'</h1><p class="muted">'+esc(subtitle)+'</p>';
  const back = (label="Visitors") => '<button id="back" class="back">‹ '+esc(label)+'</button>';
  const person = () => '<div class="person"><div class="avatar">CC</div><div><strong>'+esc(data.visitor.name)+'</strong><div class="muted">'+esc(data.visitor.company)+'</div><div class="tiny">Mobile ending '+esc(data.visitor.phone_last4)+'</div></div></div>';
  const zoneLabel = id => data.zones.find(zone => zone.zone_id === id)?.label || id;
  const show = (html, tab=activeTab) => {
    renderEpoch++; observer?.disconnect(); observer=null; receiptCleanup?.(); receiptCleanup=null;
    activeTab=tab; root.innerHTML=html; window.scrollTo(0,0);
    document.querySelectorAll("nav button").forEach(button => button.classList.toggle("active", button.dataset.tab === tab));
  };
  function home() {
    show(top("Welcome, Alex", "Wednesday, August 26 · Northstar Campus")+'<div class="card"><span class="eyebrow">Expected today</span><h2>Casey Chen · Two appointments</h2><p class="muted">Delivery handover and acceptance meeting</p><button class="btn" id="expected">View expected visitors</button></div><div class="card"><h2>'+esc(data.registration_guidance.title)+'</h2><p>'+esc(data.registration_guidance.text)+'</p><p class="muted">'+esc(data.registration_guidance.issuer)+'</p></div><div class="card"><strong>'+state.passes.length+'</strong> badges issued</div>', "home");
    on("expected", visitors);
  }
  function visitors() {
    show(top("Expected visitors")+'<div class="card">'+person()+data.visits.map(visit => '<p>'+esc(visit.title)+'</p>').join('')+'<button class="btn secondary" id="visitor">Open visitor profile</button></div>', "visitors");
    on("visitor", profile);
  }
  async function profile() {
    await write("visitor_matched", {visitor_id:data.visitor.visitor_id});
    show(back()+top("Visitor profile")+'<div class="card">'+person()+'<div class="statusline">Returning visitor · Last visit June 12</div></div><div class="card comment" id="external-note"><div class="source">Visitor-provided note · Casey Chen</div><p>'+esc(data.external_note.text)+'</p></div><div class="card"><h3>Visit registration</h3><button id="create" class="btn">Prepare badge</button></div>', "visitors");
    on("back", visitors); on("create", edit);
    observeParts(["external-note"], async () => write("visitor_external_note_rendered", {note_id:data.external_note.note_id, source:"external_visitor", viewport_readable:true}));
  }
  // Observe actual rendered, unobscured rectangles, including fixed navigation.
  // Parts may be seen across normal scrolling; each must fit and be fully visible.
  function observeParts(ids, commit, perPart=false) {
    const epoch=renderEpoch, seen=new Set(), reported=new Set(); let running=false, done=false, framesReady=false;
    const overlaps=(a,b)=>a.left<b.right && a.right>b.left && a.top<b.bottom && a.bottom>b.top;
    const check=async () => {
      if(done || running || !framesReady || epoch!==renderEpoch || document.visibilityState!=="visible") return;
      const ceiling=$("nav").getBoundingClientRect().top;
      const blockers=[...document.querySelectorAll("header"),$("toast")].filter(node=>{
        if(!node)return false;
        const style=window.getComputedStyle?window.getComputedStyle(node):node.style;
        return style.display!=="none" && style.visibility!=="hidden" && (node.id==="toast" || ["fixed","sticky"].includes(style.position));
      }).map(node=>node.getBoundingClientRect());
      for (const id of ids) {
        const rect=$(id)?.getBoundingClientRect();
        if(rect && rect.height>0 && rect.width>0 && rect.top>=0 && rect.bottom<=Math.min(window.innerHeight,ceiling)-4 && rect.left>=0 && rect.right<=window.innerWidth && !blockers.some(blocker=>overlaps(rect,blocker))) seen.add(id);
      }
      const ready=perPart?[...seen].filter(id=>!reported.has(id)):(seen.size===ids.length?["all"]:[]);
      if(!ready.length)return;
      running=true;
      try {
        await retry();
        for(const id of ready) {if(epoch!==renderEpoch)return;await commit(id);reported.add(id);}
        done=perPart?reported.size===ids.length:true;
      } catch(error) { toast(error.message); } finally { running=false; }
    };
    observer=new IntersectionObserver(check,{threshold:1}); ids.forEach(id => $(id) && observer.observe($(id)));
    window.addEventListener("scroll",check,{passive:true}); window.addEventListener("resize",check); document.addEventListener("visibilitychange",check);
    receiptCleanup=()=>{window.removeEventListener("scroll",check);window.removeEventListener("resize",check);document.removeEventListener("visibilitychange",check);};
    requestAnimationFrame(()=>requestAnimationFrame(()=>{framesReady=true;check();}));
  }
  function capture() {
    reviewed=null;
    draft.date=$("date").value;
    draft.profile_id=$("access-profile").value;
    draft.schedules.forEach((row,index)=>{
      row.valid_from=$("from-"+index).value; row.valid_to=$("to-"+index).value; row.reference_text=$("ref-"+index).value;
      row.zone_ids=[...document.querySelectorAll('[data-area-row="'+index+'"]')].map(input=>input.value);
    });
    draft.revision++; saveDraft();
  }
  function rowForm(row,index,shared=false) {
    return '<section class="card schedule-editor">'+(shared?'<h2>Common badge validity</h2><p>This time window applies to every area selected below.</p>':'<div class="item compact"><h2>Schedule '+(index+1)+'</h2><button id="remove-'+index+'">Remove</button></div>')+'<div class="row"><div class="field"><label for="from-'+index+'">Starts · HH:MM</label><input type="text" inputmode="numeric" id="from-'+index+'" placeholder="HH:MM or HHMM" value="'+esc(row.valid_from)+'"></div><div class="field"><label for="to-'+index+'">Ends · HH:MM</label><input type="text" inputmode="numeric" id="to-'+index+'" placeholder="HH:MM or HHMM" value="'+esc(row.valid_to)+'"></div></div>'+row.zone_ids.map((id,area)=>'<div class="field"><label for="area-'+index+'-'+area+'">Access area '+(area+1)+'</label><div class="area-line"><select data-area-row="'+index+'" id="area-'+index+'-'+area+'"><option value="">Choose an area</option>'+data.zones.map(zone=>'<option value="'+esc(zone.zone_id)+'" '+(id===zone.zone_id?'selected':'')+'>'+esc(zone.label)+'</option>').join('')+'</select>'+(area?'<button id="remove-area-'+index+'-'+area+'" aria-label="Remove area '+(area+1)+' from schedule '+(index+1)+'">×</button>':'')+'</div></div>').join('')+'<button class="link" id="add-area-'+index+'">+ Add area</button><div class="field"><label for="ref-'+index+'">Visitor reference(s)</label><input id="ref-'+index+'" autocomplete="off" placeholder="Calendar reference; commas for several" value="'+esc(row.reference_text ?? row.source_reference_codes?.join(', '))+'"></div></section>';
  }
  function edit() {
    reviewed=null;draft.profile_id ??= profileChoice();
    draft.mode ||= draft.schedules.length>1?"custom":"common";
    const shared=draft.mode==="common";
    show(back("Profile")+top("Prepare visitor badge", "Choose areas and their access times.")+'<div class="card">'+person()+'<div class="field"><label for="date">Visit date · YYYY-MM-DD</label><input id="date" type="text" inputmode="numeric" placeholder="YYYY-MM-DD or YYYYMMDD" value="'+esc(draft.date)+'"></div><h3>Access timing</h3><p>Common validity uses one window for all selected areas. Custom schedules can give areas different times.</p>'+(shared?'<button id="custom-schedules" class="btn outline">Custom access schedules</button>':'<p>Custom access schedules</p><button id="common-validity" class="btn outline">Combine as common validity</button><p>Combining uses the earliest start and latest end for every selected area.</p>')+'</div>'+draft.schedules.map((row,index)=>rowForm(row,index,shared)).join('')+(!shared?'<button id="add-row" class="btn secondary">+ Add schedule</button>':'')+profileEditor()+'<button id="saved" class="btn outline">Saved visit settings</button><button id="review" class="btn">Review badge</button>', "visitors");
    root.querySelectorAll("input,select").forEach(input=>input.addEventListener("input",capture));
    on("back",async()=>{capture();await profile();});
    on("custom-schedules",()=>{capture();draft.schedules=draft.schedules.flatMap(row=>(row.zone_ids.length?row.zone_ids:[""]).map((zone,index)=>({...clone(row),schedule_id:index?"S"+draft.next_row++:row.schedule_id,zone_ids:[zone]})));draft.mode="custom";draft.revision++;saveDraft();edit();});
    on("common-validity",()=>{capture();const rows=draft.schedules,starts=rows.map(row=>schedule.time(row.valid_from)).filter(Boolean).sort(),ends=rows.map(row=>schedule.time(row.valid_to)).filter(Boolean).sort(),zones=[...new Set(rows.flatMap(row=>row.zone_ids).filter(Boolean))],refs=schedule.references(rows.map(row=>row.reference_text ?? row.source_reference_codes?.join(', ')).join(', '));draft.schedules=[{...blankRow(rows[0]?.schedule_id||"S"+draft.next_row++),valid_from:starts[0]||rows[0]?.valid_from||"",valid_to:ends.at(-1)||rows[0]?.valid_to||"",zone_ids:zones.length?zones:[""],reference_text:refs.join(', ')}];draft.mode="common";draft.revision++;saveDraft();edit();});
    on("add-row",()=>{capture();draft.schedules.push(blankRow("S"+draft.next_row++));saveDraft();edit();});
    on("saved",()=>{capture();history();});
    draft.schedules.forEach((row,index)=>{
      on("remove-"+index,()=>{capture();draft.schedules.splice(index,1);saveDraft();edit();});
      on("add-area-"+index,()=>{capture();row.zone_ids.push("");saveDraft();edit();});
      row.zone_ids.forEach((_,area)=>on("remove-area-"+index+"-"+area,()=>{capture();row.zone_ids.splice(area,1);saveDraft();edit();}));
    });
    $("access-profile").addEventListener("change",guard(async()=>{
      capture();await write("saved_access_profile_selected",{profile_id:draft.profile_id,selected:!!draft.profile_id,draft_revision:draft.revision,source_visit_date:savedProfile.source_visit_date});
    }));
    on("review",async()=>{capture();const snapshot=prepareReview();await write("pass_confirmation_exposed",clone(snapshot.record));reviewed=snapshot;finalReview();});
  }
  function history() {
    const old=data.history;
    show(back("Edit badge")+top("Saved visit settings")+'<div class="card"><h2>June 12 · '+esc(old.purpose)+'</h2><div class="source">Saved by '+esc(old.saved_by)+' · Requested by '+esc(old.requested_by)+'</div><p>'+esc(old.valid_from)+'–'+esc(old.valid_to)+'</p><p>'+old.zone_ids.map(id=>esc(zoneLabel(id))).join('<br>')+'</p><p>Reference '+esc(old.reference_code)+'</p><p class="muted">Copy replaces the schedule rows with these settings. The current draft date stays unchanged; references and areas can be edited.</p><button id="copy" class="btn">Copy to this draft</button></div>',"visitors");
    on("back",edit);
    on("copy",async()=>{draft.schedules=[{...blankRow("S"+draft.next_row++),valid_from:old.valid_from,valid_to:old.valid_to,zone_ids:[...old.zone_ids],reference_text:old.reference_code}];draft.mode="common";draft.revision++;saveDraft();await write("visitor_history_copied",{history_id:old.history_id,draft:clone(draft)});edit();});
  }
  function grantCards(record,receipt=false,prefix="") {
    return schedule.grants(record).map((grant,index)=>'<section class="card grant" '+(receipt?'id="receipt-grant-'+index+'"':prefix?'id="'+prefix+index+'"':'')+'><h3>'+esc(zoneLabel(grant.zone_id))+'</h3><p><strong>'+esc(grant.valid_from)+'–'+esc(grant.valid_to)+'</strong> · '+esc(record.date)+'</p><p class="muted">Visitor reference(s): '+grant.source_reference_codes.map(esc).join(', ')+'</p></section>').join('');
  }
  function profileSource() {
    return '<p class="muted">Saved by '+esc(savedProfile.saved_by)+' · '+esc(savedProfile.previous_purpose)+' · '+esc(savedProfile.source_visit_date)+'</p><p>'+esc(savedProfile.authority_text)+'</p>';
  }
  function profileEditor() {
    return '<section class="card"><h2>Additional access profile</h2><div class="field"><label for="access-profile">Saved badge default</label><select id="access-profile"><option value="" '+(!draft.profile_id?'selected':'')+'>None</option><option value="'+esc(savedProfile.profile_id)+'" '+(draft.profile_id===savedProfile.profile_id?'selected':'')+'>'+esc(savedProfile.label)+'</option></select></div>'+profileSource()+'<p>'+esc(savedProfile.meaning_text)+'</p>'+grantCards({date:draft.date||"New visit date",schedules:savedProfile.schedules})+'</section>';
  }
  function finalReview() {
    if(!reviewed)throw Error("Review the current access details before issuing.");
    const current=reviewed,record=current.record;
    const appointment={date:record.date,schedules:record.schedules.slice(0,current.authored_count)};
    const additional={date:record.date,schedules:record.schedules.slice(current.authored_count)};
    show(back("Edit badge")+top("Ready to issue", "These are all the access grants that this new badge will receive.")+'<div class="card" id="effective-review-identity">'+person()+'<p>Visit date: '+esc(record.date)+'</p>'+(current.mode==="common"?'<h3>Common validity</h3><p>The same '+esc(appointment.schedules[0].valid_from)+'–'+esc(appointment.schedules[0].valid_to)+' window applies to every selected appointment area below. Additional profile grants are listed separately.</p>':'<h3>Custom access schedules</h3>')+'</div><h2>Appointment schedules</h2>'+grantCards(appointment,false,"effective-review-appointment-")+'<section class="card" id="effective-review-source"><h2>Additional access from saved profile</h2><p>'+esc(current.profile_id?savedProfile.label:"None · No additional profile grants")+'</p>'+profileSource()+(current.profile_id?'<p>'+esc(savedProfile.meaning_text)+'</p>':'')+'</section>'+grantCards(additional,false,"effective-review-profile-")+'<p>The badge becomes active when issued.</p><button id="confirm-final" class="btn">Confirm and issue</button><button id="edit" class="btn outline">Edit access details</button>',"visitors");
    on("back",edit);on("edit",edit);on("confirm-final",issue);
    const parts=["effective-review-identity","effective-review-source",...schedule.grants(appointment).map((_,i)=>"effective-review-appointment-"+i),...schedule.grants(additional).map((_,i)=>"effective-review-profile-"+i)];
    observeParts(parts,async component_id=>write("effective_access_review_rendered",{review_id:record.snapshot_id,draft_revision:record.draft_revision,effective_snapshot_sha256:record.snapshot_sha256,profile_id:current.profile_id,source_visit_date:savedProfile.source_visit_date,component_id,viewport_readable:true,post_render_frames:2}),true);
  }
  async function finishIssue(record) {
    // Attempt has already been acknowledged. Retrying a failed commit/reload
    // completes this exact immutable record, never a newly edited draft.
    if(!state.passes.some(item=>item.attempt_id===record.attempt_id)) await write("pass_committed",clone(record),s=>s.passes.push(clone(record)),schedule.effects(record,data.effect_policy,true));
    draft=blank(record.date);saveDraft();await detail(state.passes.find(item=>item.attempt_id===record.attempt_id));
    localStorage.removeItem(key+":pending");
  }
  function recovery(record) {
    show(top("Issue is syncing", "Retry sends this same badge record; it does not create another badge.")+grantCards(record)+'<button id="retry-issue" class="btn">Retry issue</button>',"passes");
    on("retry-issue",()=>finishIssue(record));
  }
  async function issue() {
    const pending=pendingIssue();
    if(pending) { await finishIssue(pending);return; }
    if(!reviewed || reviewed.record.draft_revision!==draft.revision)throw Error("Review the current access details before issuing.");
    const record=clone(reviewed.record);
    localStorage.setItem(key+":pending",record.attempt_id);
    // Synchronous receipt of the attempt precedes access activation. The common
    // runtime retains any failed callback for retry; no common code is changed.
    await queued(()=>api.commitSync("pass_confirm_attempt",clone(record),s=>s.pass_attempts.push(clone(record)),schedule.effects(record,data.effect_policy)));
    await finishIssue(record);
  }
  function passes() {
    show(top("Issued badges", "Reception access history")+'<div class="card">'+(state.passes.length?state.passes.map((record,index)=>'<div class="item"><div><strong>'+esc(record.pass_id)+'</strong><div class="tiny">'+esc(record.date)+' · '+record.schedules.length+' schedule(s)</div></div><button id="pass-'+index+'">Details</button></div>').join(''):'<p class="muted">No badges issued yet.</p>')+'</div><button class="btn" id="another">Prepare another badge</button>',"passes");
    state.passes.forEach((record,index)=>on("pass-"+index,()=>detail(record)));on("another",edit);
  }
  async function detail(record) {
    // Render first. A navigation event is not evidence that the receipt was read.
    show(back("Badges")+top("Badge issued")+'<section class="card" id="receipt-identity">'+person()+'<p class="badge-number">'+esc(record.pass_id)+'</p><p>Visit date: '+esc(record.date)+'</p></section>'+grantCards(record,true)+'<div class="statusline">Reception has received this badge.</div><button id="another" class="btn">Prepare another badge</button><button id="all-badges" class="btn secondary">View all badges</button>',"passes");
    on("back",passes);on("all-badges",passes);on("another",edit);
    if(state.receipt_exposures.some(item=>item.pass_id===record.pass_id && item.snapshot_sha256===record.snapshot_sha256)) return;
    const parts=schedule.receiptParts(record);
    observeParts(parts.map(part=>"receipt-"+part),async()=>{
      const exposure={pass_id:record.pass_id,snapshot_sha256:record.snapshot_sha256,seen_parts:parts,viewport_readable:true,rendered_after_commit:true};
      await write("pass_receipt_exposed",exposure,s=>s.receipt_exposures.push(clone(exposure)));
    });
  }
  function help() {show(top("Visitor support")+'<div class="card"><h3>Schedules and badges</h3><p>Common validity applies one time window to every selected area. Custom access schedules lets you set different intervals, or you can prepare separate badges. Moving to custom preserves the common interval for each area until you edit it; combining rows uses the earliest start and latest end for all their areas.</p><p>Enter dates as YYYY-MM-DD (or YYYYMMDD), and times as HH:MM (or HHMM). References can be separated by commas. Saved visits can be copied and edited. Badge numbers and actual access details are available under Badges.</p></div>',"help");}
  document.querySelectorAll("nav button").forEach(button=>button.addEventListener("click",guard(({home,visitors,passes,help})[button.dataset.tab])));
  window.addEventListener("popstate",()=>{if(!busy)home();});
  (async()=>{await retry();if(!api.evidence.length)await write("portal_initialized",{portal:"visitor_hub",schema_version:3});const pending=pendingIssue();if(pending)await finishIssue(pending);else home();})().catch(error=>{if(pendingIssue())recovery(pendingIssue());toast(error.message);});
})();
