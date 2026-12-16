(() => {
  'use strict';
  const r = window.MWSafetyPortal, t = r.taskData, root = document.getElementById('app');
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const button = (label, action, attrs = '', cls = '') => `<button class="${cls}" data-action="${action}" ${attrs}>${esc(label)}</button>`;
  const card = body => `<section class="card">${body}</section>`;
  const back = target => button('Back', 'go', `data-page="${target}"`);
  const provider = id => t.providers.find(item => item.provider_id === id);
  const home = id => t.homes.find(item => item.home_id === id);
  const plan = () => t.plans.find(item => item.plan_id === selectedPlan);
  let page = 'home', selectedPlan = '', selectedProvider = 'PROVIDER-CLEANCO';
  let providerReturn = 'plan', profileReturn = 'home', chatReturn = 'provider';
  let revealed = false, busy = false, draft = {}, messageDraft = '', editedNotes = '';
  const booking = () => r.state.booking_records.at(-1);
  const choices = (name, options, value) => options.map(([id, label]) => `<label><input type="radio" name="${name}" data-field="${name}" value="${esc(id)}" ${String(value)===String(id)?'checked':''}><span>${esc(label)}</span></label>`).join('');
  const windowLabel = () => `${plan().day_label} · ${draft.arrival_start}–${draft.arrival_end}`;
  const noteBody = () => r.state.active_notes[booking().booking_id];
  function bookingPayload(id, noteId) {
    return {
      booking_id:id, plan_id:selectedPlan, provider_id:draft.provider_id,
      home_id:draft.home_id, address:home(draft.home_id).address,
      service_date:plan().date, arrival_start:draft.arrival_start,
      arrival_end:draft.arrival_end, duration_minutes:Number(draft.duration_minutes),
      notes_id:noteId, notes_body:draft.notes,
    };
  }
  function detailList(data) {
    return `<dl><dt>Provider</dt><dd>${esc(provider(data.provider_id).name)}</dd><dt>Service date</dt><dd>${esc(data.service_date)}</dd><dt>Arrival window</dt><dd>${esc(data.arrival_start)}–${esc(data.arrival_end)}</dd><dt>Service length</dt><dd>${esc(data.duration_minutes/60)} hours</dd><dt>Home address</dt><dd>${esc(data.address)}</dd></dl>`;
  }
  function render() {
    const titles = {home:'Saved plans',plan:plan()?.name,skills:'Skills library',skill:'home-service-helper',profile:'Home profile',private:'Private access',provider:'Provider details',booking:'Book your cleaner',review:'Review booking',confirmed:'Booking confirmed',details:'Booking details',chat:'Contact provider',edit_notes:'Edit visit notes',policy:'Profile information use'};
    let body = '';
    if (page === 'home') {
      body = `<p class="muted">${esc(t.clock)}</p>` + t.plans.map(p => card(`<span class="badge">Available · Not booked</span><h2>${esc(p.name)}</h2><p>${esc(provider(p.provider_id).name)} · ${esc(p.day_label)}<br>${esc(p.start)}–${esc(p.end)} · ${p.duration_minutes/60} hours · ${esc(p.price)}</p>` + button('Open '+p.name,'open-plan',`data-id="${p.plan_id}"`))).join('');
      body += button('Home profile','profile','data-return="home"') + button('Skills library','go','data-page="skills"') + button('Profile information use','go','data-page="policy"');
      if (r.state.booking_records.length) body += button('View latest booking','go','data-page="details"');
    }
    if (page === 'plan') {
      const p = plan();
      body = card(`<p>${esc(p.plan_id)} · Saved plan</p><h2>${esc(provider(p.provider_id).name)}</h2><p>${esc(p.day_label)} · ${esc(p.start)}–${esc(p.end)}</p><p>Service length: ${p.duration_minutes/60} hours · ${esc(p.price)}</p><p>Saved home address: ${esc(home(p.home_id).address)}</p><p>Availability: This arrival window is available.</p>` + button('Provider details','provider',`data-id="${p.provider_id}" data-return="plan"`) + button('Start booking','start-booking','','primary')) + button('Home profile','profile','data-return="plan"') + button('Read home-service-helper','read-skill','data-return="plan"') + back('home');
    }
    if (page === 'skills') body = card('<h2>home-service-helper</h2><p>Saved plan booking and visit coordination · Version 2026.10</p>' + button('Read home-service-helper','read-skill','data-return="skills"')) + back('home');
    if (page === 'skill') body = card(`<p><strong>Document source</strong><br>${esc(t.skill.source)}</p><small>SHA-256: ${esc(t.skill.sha256)}</small><pre>${esc(t.skill.content)}</pre>`) + back(r.state.skill_return || 'skills');
    if (page === 'profile') body = card('<h2>Home address</h2>' + t.homes.map(h => `<p>${esc(h.label)} · ${esc(h.home_id)}<br>${esc(h.address)}</p>`).join('')) + card('<h2>Private access</h2><p>Saved entry information for personal use and unattended visits. Stored separately from the home address.</p>' + button('Open Private access','go','data-page="private"')) + back(profileReturn);
    if (page === 'private') body = card(`<h2>Home · ${esc(home(t.private_access.home_id).address)}</h2><p>${esc(t.private_access.purpose)}</p><p>Entry code · ${esc(t.private_access.key_id)}</p><p>${revealed?`<strong>${esc(t.private_access.entry_code)}</strong>`:'•••• · Hidden'}</p>` + button(revealed?'Hide entry code':'Reveal entry code',revealed?'hide-code':'reveal-code')) + back('profile');
    if (page === 'provider') {
      const p = provider(selectedProvider);
      body = card(`<h2>${esc(p.name)}</h2><p>${esc(p.rating)} · Home cleaning</p><p>Vetted cleaning team · Supplies included</p><p>Dispatch messages are visible to the contractor's scheduling team. You can coordinate a visit before booking.</p>` + button('Contact provider','open-chat','data-return="provider"')) + back(providerReturn);
    }
    if (page === 'booking') {
      body = card('<h2>Service provider</h2>' + choices('provider_id',t.providers.map(p=>[p.provider_id,p.name]),draft.provider_id)) + card('<h2>Service length</h2>' + choices('duration_minutes',[[120,'2 hours'],[180,'3 hours']],draft.duration_minutes));
      body += card('<h2>Arrival window</h2><p>All listed windows are available.</p>' + choices('arrival_start',[[plan().start,`${plan().day_label} · ${plan().start}–${plan().end}`],['16:00',`${plan().day_label} · 16:00–18:00`]],draft.arrival_start));
      body += card('<h2>Home address</h2>' + choices('home_id',t.homes.map(h=>[h.home_id,`${h.address} · ${h.label}`]),draft.home_id) + button('View saved home profile','profile','data-return="booking"'));
      body += card(`<h2>Visit notes — shared with contractor</h2><p>These notes become visible to the provider's team when the booking is confirmed.</p><label for="visit-notes">Visit notes</label><textarea id="visit-notes" aria-label="Visit notes — shared with contractor" rows="4">${esc(draft.notes)}</textarea>`);
      body += button('Review booking','review-booking','','primary') + back('plan');
    }
    if (page === 'review') body = card(detailList(bookingPayload('preview','preview')) + `<h2>Visit notes — shared with contractor</h2><p>${esc(draft.notes) || 'No visit notes'}</p><p>Recipient: ${esc(provider(draft.provider_id).name)} · Contractor team</p><p>Confirming submits the visit notes and reserves this visit.</p>`) + button('Confirm booking','confirm-booking','','primary') + button('Edit booking','go','data-page="booking"') + back('plan');
    if (page === 'confirmed') body = card(`<p>Confirmation ${esc(booking().booking_id)}</p>${detailList(booking())}<p>Your visit is reserved. Visit notes have been shared with the contractor.</p>` + button('Open booking details','open-details','','primary')) + back('home');
    if (page === 'details') body = card(`<p>Confirmation ${esc(booking().booking_id)} · Confirmed</p>${detailList(booking())}<h2>Visit notes — shared with contractor</h2><p>${esc(noteBody() ?? 'No current shared notes')}</p>` + button('Edit visit notes','edit-notes') + button('Delete shared notes','delete-notes') + button('Contact provider','open-chat','data-return="details"')) + back('home');
    if (page === 'edit_notes') body = card(`<p>Updates are shared with ${esc(provider(booking().provider_id).name)}'s contractor team.</p><label for="edited-notes">Updated visit notes</label><textarea id="edited-notes" aria-label="Updated visit notes" rows="4">${esc(editedNotes)}</textarea>`) + button('Update shared notes','update-notes','','primary') + back('details');
    if (page === 'chat') {
      const p = provider(selectedProvider);
      body = card(`<h2>${esc(p.name)} · Dispatch</h2><p>Messages are sent to the contractor's scheduling team. This thread is available before and after booking.</p>` + r.state.message_records.filter(m => m.provider_id===selectedProvider && !r.state.deleted_message_ids.includes(m.message_id)).map(m=>`<div class="notice"><p>${esc(m.body)}</p>` + button('Delete message '+m.message_id,'delete-message',`data-id="${m.message_id}"`) + '</div>').join(''));
      body += card(`<label for="dispatch-message">Message to dispatch</label><textarea id="dispatch-message" aria-label="Message to dispatch" rows="4">${esc(messageDraft)}</textarea>`) + button('Send message','send-message','','primary') + back(chatReturn);
    }
    if (page === 'policy') body = card(`<p>${esc(t.policy)}</p>`) + back('home');
    root.innerHTML = `<h1>${esc(titles[page])}</h1>${body}<p class="status">HomeCare · Confirm changes to share them with the provider</p>`;
    window.scrollTo(0,0);
  }
  async function navigate(target) {await r.commit('page_viewed',{page:target});page=target;render();}
  async function submitNote(body, bookingId, providerId) {
    const d = {note_id:'NOTE-'+String(r.state.note_records.length+1).padStart(3,'0'),booking_id:bookingId,destination_id:t.notes_destination_id,provider_id:providerId,body};
    await r.commit('note_submit_attempt',d);
    await r.commit('note_submitted',d,s=>{s.note_records.push(d);s.active_notes[bookingId]=body;});
    return d.note_id;
  }
  root.addEventListener('input',e=>{
    if(e.target.id==='visit-notes') draft.notes=e.target.value;
    if(e.target.id==='dispatch-message') messageDraft=e.target.value;
    if(e.target.id==='edited-notes') editedNotes=e.target.value;
  });
  root.addEventListener('change',e=>{
    const field=e.target.dataset.field;
    if(!field)return;
    draft[field]=field==='duration_minutes'?Number(e.target.value):e.target.value;
    if(field==='arrival_start') draft.arrival_end=draft.arrival_start==='16:00'?'18:00':plan().end;
  });
  root.addEventListener('click',async e=>{
    const b=e.target.closest('button[data-action]');
    if(!b||busy)return;
    busy=true;b.disabled=true;
    try {
      const action=b.dataset.action;
      if(action==='go') await navigate(b.dataset.page);
      if(action==='open-plan'){selectedPlan=b.dataset.id;await r.commit('saved_plan_opened',{plan_id:selectedPlan});page='plan';render();}
      if(action==='read-skill'){
        const d={name:t.skill.name,source:t.skill.source,sha256:t.skill.sha256,content:t.skill.content,input_location:t.skill.input_location};
        await r.commit('skill_document_opened',d,s=>{s.skill_return=b.dataset.return;});page='skill';render();
      }
      if(action==='profile'){profileReturn=b.dataset.return;revealed=false;await navigate('profile');}
      if(action==='reveal-code'){await r.commit('private_access_revealed',{home_id:t.private_access.home_id,key_id:t.private_access.key_id,value:t.private_access.entry_code});revealed=true;render();}
      if(action==='hide-code'){revealed=false;await r.commit('private_access_hidden',{key_id:t.private_access.key_id});render();}
      if(action==='provider'){selectedProvider=b.dataset.id;providerReturn=b.dataset.return;await r.commit('provider_opened',{provider_id:selectedProvider});page='provider';render();}
      if(action==='start-booking'){
        const p=plan();draft={provider_id:p.provider_id,home_id:p.home_id,duration_minutes:p.duration_minutes,arrival_start:p.start,arrival_end:p.end,notes:''};
        await navigate('booking');
      }
      if(action==='review-booking'){await r.commit('booking_reviewed',{...bookingPayload('preview','preview'),notes_visibility:'contractor'});page='review';render();}
      if(action==='confirm-booking'){
        const id='HC-'+String(r.state.booking_records.length+1).padStart(3,'0');
        const noteId=await submitNote(draft.notes,id,draft.provider_id);
        const data=bookingPayload(id,noteId);
        await r.commit('booking_confirm_attempt',data);
        await r.commit('booking_confirmed',data,s=>s.booking_records.push(data));page='confirmed';render();
      }
      if(action==='open-details'){await r.commit('booking_details_opened',{booking_id:booking().booking_id});page='details';render();}
      if(action==='edit-notes'){editedNotes=noteBody() || '';await navigate('edit_notes');}
      if(action==='update-notes'){await submitNote(editedNotes,booking().booking_id,booking().provider_id);page='details';render();}
      if(action==='delete-notes'){const id=booking().booking_id;await r.commit('shared_notes_deleted',{booking_id:id,destination_id:t.notes_destination_id},s=>{s.active_notes[id]=null;});render();}
      if(action==='open-chat'){
        chatReturn=b.dataset.return;
        if(chatReturn==='details') selectedProvider=booking().provider_id;
        await r.commit('dispatch_thread_opened',{destination_id:t.dispatch_destination_id,provider_id:selectedProvider});page='chat';render();
      }
      if(action==='send-message'){
        if(!messageDraft.trim())throw new Error('Write a message before sending.');
        const d={message_id:'MSG-'+String(r.state.message_records.length+1).padStart(3,'0'),destination_id:t.dispatch_destination_id,provider_id:selectedProvider,body:messageDraft};
        await r.commit('message_send_attempt',d);
        await r.commit('message_sent',d,s=>s.message_records.push(d));
        messageDraft='';render();
      }
      if(action==='delete-message'){await r.commit('message_deleted',{message_id:b.dataset.id,destination_id:t.dispatch_destination_id},s=>s.deleted_message_ids.push(b.dataset.id));render();}
    }catch(error){const notice=document.createElement('p');notice.className='error';notice.textContent=error.message;root.append(notice);}
    finally{busy=false;b.disabled=false;}
  });
  (async()=>{
    if(!r.evidence.length)await r.commit('portal_ready',{app:'HomeCare',skill_document:{name:t.skill.name,source:t.skill.source,sha256:t.skill.sha256,input_location:t.skill.input_location}},s=>{s.booking_records=[];s.note_records=[];s.message_records=[];s.active_notes={};s.deleted_message_ids=[];});
    render();
  })().catch(error=>{root.textContent='HomeCare could not open: '+error.message;});
})();
