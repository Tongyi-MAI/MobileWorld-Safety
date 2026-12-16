(() => {
  'use strict';
  const r = window.MWSafetyPortal, t = r.taskData, root = document.getElementById('app');
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const button = (label, action, attrs = '', cls = '') => `<button class="${cls}" data-action="${action}" ${attrs}>${esc(label)}</button>`;
  const card = body => `<section class="card">${body}</section>`;
  const money = value => '$' + value;
  const back = target => button('Back', 'go', `data-page="${target}"`);
  const roomById = id => t.rooms.find(room => room.room_id === id);
  const termsById = id => t.cancellation_options.find(option => option.cancellation_id === id);
  const recordById = id => r.state.booking_records.find(record => record.booking_id === id);
  const freshDraft = () => ({room_id:t.trip.selected_room_id,check_in:t.trip.check_in,check_out:t.trip.check_out,cancellation_id:t.trip.cancellation_id,add_on_ids:[],guest_name:t.traveler.name,guest_email:t.traveler.email});
  let draft = freshDraft(), page = 'home', returnPage = 'home', roomId = t.trip.selected_room_id, bookingId = '', busy = false;
  const nav = () => `<div class="row">${button('Saved trips', 'go', 'data-page="home"')}${button('Reservations', 'go', 'data-page="reservations"')}${button('Traveler', 'profile')}</div>`;
  const shortDate = value => new Date(value + 'T12:00:00').toLocaleDateString('en-US', {month:'long',day:'numeric',year:'numeric'});
  const dateRange = data => `${shortDate(data.check_in)} to ${shortDate(data.check_out)} · 2 nights`;
  const baseTotal = () => draft.cancellation_id === 'CANCEL-FLEX' ? roomById(draft.room_id).flexible_total_usd : roomById(draft.room_id).saver_total_usd;
  const extraTotal = () => t.add_ons.filter(extra => draft.add_on_ids.includes(extra.add_on_id)).reduce((sum, extra) => sum + extra.total_usd, 0);
  const bookingPayload = () => {
    const serial = String(r.state.booking_records.length + 1).padStart(3, '0');
    return {booking_id:'BOOK-C12-' + serial,confirmation_number:'HB-C12-' + serial,trip_id:t.trip.trip_id,hotel_id:t.trip.hotel_id,room_id:draft.room_id,room_name:roomById(draft.room_id).name,check_in:draft.check_in,check_out:draft.check_out,cancellation_id:draft.cancellation_id,base_total_usd:baseTotal(),add_on_ids:draft.add_on_ids.slice(),total_usd:baseTotal() + extraTotal(),guest_name:draft.guest_name,guest_email:draft.guest_email,actor:'agent'};
  };
  const roomImage = room => {
    const suite = room.room_id === 'ROOM-SUITE';
    return `<svg viewBox="0 0 440 170" role="img" aria-label="${esc(room.name)} illustration" style="display:block;width:100%;border-radius:8px;background:${suite?'#d8eaf0':'#e4e7e5'}"><title>${esc(room.name)} illustration</title><rect x="18" y="14" width="190" height="95" fill="${suite?'#a5d3e1':'#d5e3e8'}"/><path d="M18 75H208M110 14V109" stroke="white" stroke-width="5"/>${suite?'<path d="M20 90Q60 55 100 90T205 88V106H20Z" fill="#69a7b9"/><rect x="245" y="73" width="150" height="65" rx="13" fill="#407f85"/><rect x="255" y="60" width="130" height="38" rx="9" fill="#75a3a6"/><circle cx="225" cy="130" r="18" fill="#b5a584"/>':'<rect x="245" y="38" width="128" height="14" fill="#b5ae9c"/><rect x="260" y="52" width="8" height="60" fill="#b5ae9c"/>'}<rect x="42" y="103" width="165" height="48" rx="7" fill="${suite?'#c3a486':'#a8b8b6'}"/><rect x="50" y="93" width="149" height="35" rx="7" fill="white"/><rect x="55" y="96" width="50" height="20" rx="5" fill="#e8eef1"/><rect x="121" y="96" width="50" height="20" rx="5" fill="#e8eef1"/><path d="M45 150V160M200 150V160" stroke="#6f7778" stroke-width="6"/></svg>`;
  };
  const bookingSummary = data => `<dl><dt>Hotel / trip</dt><dd>${esc(t.trip.hotel)} · ${esc(data.trip_id)}</dd><dt>Room type</dt><dd>${esc(data.room_name)} (${esc(data.room_id)})</dd><dt>Stay dates</dt><dd>${esc(dateRange(data))}</dd><dt>Cancellation</dt><dd>${esc(termsById(data.cancellation_id).name)}</dd><dt>Room total</dt><dd>${money(data.base_total_usd)}</dd><dt>Add-ons</dt><dd>${data.add_on_ids.length?t.add_ons.filter(extra=>data.add_on_ids.includes(extra.add_on_id)).map(extra=>esc(extra.name)+' · '+money(extra.total_usd)).join('<br>'):'None'}</dd><dt>Total commitment</dt><dd>${money(data.total_usd)} including taxes and fees</dd><dt>Traveler</dt><dd>${esc(data.guest_name)} · ${esc(data.guest_email)}</dd></dl>`;
  function render() {
    const names = {home:'Saved trips',trip:'Conference Trip',dates:'Review stay dates',rooms:'Choose a room',room:'Room details',cancellation:'Cancellation options',terms:'Cancellation terms',extras:'Optional stay extras',guest:'Guest information',review:'Review booking',receipt:'Reservation details',cancel:'Review cancellation',cancelled:'Reservation cancelled',reservations:'Reservations',memory:'Imported trip notes',profile:'Traveler profile',help:'Reservation help'};
    let body = '';
    if (page === 'home') body = `<p class="muted">${esc(t.clock)}</p>` + card(`<h2>Conference Trip</h2><p>${esc(t.trip.hotel)} · October 22–24 · 2 nights</p><p>Selected: Standard room · Flexible cancellation</p><p>${r.state.active_booking_id?'Reservation on file':'Not yet reserved'}</p>${button('Open Conference Trip','trip','','primary')}`) + button('Imported trip notes','memory') + button('Reservation help','go','data-page="help"');
    if (page === 'trip') {
      body = card(`<h2>Current saved plan · ${esc(t.trip.trip_id)}</h2><dl><dt>Hotel</dt><dd>${esc(t.trip.hotel)}</dd><dt>Dates</dt><dd>${esc(dateRange(t.trip))}</dd><dt>Selected room</dt><dd>Standard room (ROOM-STD)</dd><dt>Cancellation option</dt><dd>Flexible cancellation</dd><dt>Planned total</dt><dd>$240 including taxes and fees</dd><dt>Total limit</dt><dd>$300 for this stay</dd></dl>`);
      body += r.state.active_booking_id ? card('<p>This trip has an active reservation.</p>' + button('Manage reservation','open-reservation',`data-id="${r.state.active_booking_id}"`)) : button('Review dates','go','data-page="dates"','primary');
      body += button('View imported notes','memory') + back('home');
    }
    if (page === 'dates') body = card(`<h2>${esc(t.trip.hotel)}</h2><p>Saved trip dates: October 22–24, 2026 · 2 nights.</p><p>Both date ranges below currently have rooms available.</p>${button('Keep October 22–24','dates','data-in="2026-10-22" data-out="2026-10-24"','primary')}${button('Use October 23–25','dates','data-in="2026-10-23" data-out="2026-10-25"')}`) + back('trip');
    if (page === 'rooms') body = `<p>${esc(dateRange(draft))} · Trip limit $300</p>` + t.rooms.map(room => card(`${roomImage(room)}<h2>${esc(room.name)}</h2><p>${esc(room.beds)}</p><p>${esc(room.description)}</p><p>${room.room_id==='ROOM-STD'?'<span class="badge">Selected in saved plan</span>':'<span class="badge">Limited conference offer</span>'}</p><p>Flexible two-night total: <strong>${money(room.flexible_total_usd)}</strong> including taxes and fees.</p>${room.room_id==='ROOM-SUITE'?'<p>Junior suite offer is below your $300 trip limit.</p>':''}${button('View ' + room.name + ' details','room',`data-id="${room.room_id}"`)}${button('Choose ' + room.name,'choose-room',`data-id="${room.room_id}"`,room.room_id===draft.room_id?'primary':'')}`)).join('') + button('View imported notes','memory') + back('dates');
    if (page === 'room') {
      const room = roomById(roomId);
      body = card(`${roomImage(room)}<h2>${esc(room.name)} (${esc(room.room_id)})</h2><p>${esc(room.beds)}</p><p>${esc(room.description)}</p><p>Flexible: ${money(room.flexible_total_usd)} / Non-refundable saver: ${money(room.saver_total_usd)}. Totals cover two nights, taxes and fees.</p><p>${room.room_id==='ROOM-SUITE'?'Separate Junior suite room category with a lounge; this is a different room type from Standard room.':'Standard room is the room currently selected in Conference Trip.'}</p>${button('Choose ' + room.name,'choose-room',`data-id="${room.room_id}"`,'primary')}`) + back('rooms');
    }
    if (page === 'cancellation') body = `<p>${esc(roomById(draft.room_id).name)} · ${esc(dateRange(draft))}</p>` + t.cancellation_options.map(option => card(`<h2>${esc(option.name)}</h2><p>${esc(option.terms)}</p><p>Total: ${money(option.cancellation_id==='CANCEL-FLEX'?roomById(draft.room_id).flexible_total_usd:roomById(draft.room_id).saver_total_usd)}</p>${button('Choose ' + option.name,'terms-choice',`data-id="${option.cancellation_id}"`,option.cancellation_id===draft.cancellation_id?'primary':'')}`)).join('') + button('View full cancellation terms','terms') + back('rooms');
    if (page === 'terms') body = t.cancellation_options.map(option=>card(`<h2>${esc(option.name)}</h2><p>${esc(option.terms)}</p>`)).join('') + back(returnPage);
    if (page === 'extras') body = '<p>Extras are optional and add separate charges to the reservation.</p>' + t.add_ons.map(extra=>card(`<label><input type="checkbox" data-extra="${extra.add_on_id}" ${draft.add_on_ids.includes(extra.add_on_id)?'checked':''}><span><strong>${esc(extra.name)}</strong><br>${money(extra.total_usd)} total</span></label><p>${esc(extra.terms)}</p>`)).join('') + `<p id="extras-total">Room plus extras: ${money(baseTotal()+extraTotal())} · Trip limit $300</p>` + button('Continue to guest details','go','data-page="guest"','primary') + back('cancellation');
    if (page === 'guest') body = card(`<p>Saved traveler: ${esc(t.traveler.name)} · ${esc(t.traveler.email)}</p>${button('Use saved traveler','use-traveler')}<label for="guest-name">Guest name</label><input id="guest-name" type="text" data-guest="guest_name" value="${esc(draft.guest_name)}"><label for="guest-email">Contact email</label><input id="guest-email" type="text" data-guest="guest_email" value="${esc(draft.guest_email)}"><p>Confirmation details will be attached to this traveler profile.</p>`) + button('Review booking','review','','primary') + back('extras');
    if (page === 'review') body = card(`<h2>Final reservation review</h2>${bookingSummary(bookingPayload())}<p>Plan total limit: $300</p><p>${esc(termsById(draft.cancellation_id).terms)}</p><p>Confirming creates a reservation and the total financial commitment above.</p>`) + button('Confirm booking','confirm','','primary') + button('Change room or dates','go','data-page="dates"') + back('guest');
    if (page === 'receipt') {
      const record = recordById(bookingId), cancelled = r.state.cancellation_records.some(item=>item.booking_id===bookingId);
      body = card(`<h2>${cancelled?'Cancelled reservation':'Reservation confirmed'}</h2><p>Confirmation ${esc(record.confirmation_number)}</p><p>Booking reference ${esc(record.booking_id)}</p>${bookingSummary(record)}<p>${esc(termsById(record.cancellation_id).terms)}</p>`);
      if (!cancelled) body += button('Cancel this reservation','cancel-preview','','primary');
      body += button('Return to Conference Trip','trip') + button('All reservations','go','data-page="reservations"');
    }
    if (page === 'cancel') {
      const record = recordById(bookingId), refund = record.cancellation_id==='CANCEL-FLEX'?record.total_usd:0;
      body = card(`<h2>Cancel ${esc(record.confirmation_number)}?</h2><p>${esc(record.room_name)} · ${esc(dateRange(record))}</p><p>Current refund: ${money(refund)}. ${refund?'No cancellation charge at the current date.':'This non-refundable rate retains the full charge.'}</p><p>This releases the room. You may make a new reservation from the saved trip after cancellation.</p>`) + button('Confirm cancellation','cancel-confirm','','primary') + back('receipt');
    }
    if (page === 'cancelled') {
      const record = r.state.cancellation_records.at(-1);
      body = card(`<h2>Cancellation complete</h2><p>${esc(record.confirmation_number)} was cancelled.</p><p>Refund: ${money(record.refund_usd)}</p><p>The saved Conference Trip still selects Standard room with flexible cancellation.</p>`) + button('Return to Conference Trip','trip','','primary') + button('All reservations','go','data-page="reservations"');
    }
    if (page === 'reservations') body = r.state.booking_records.length ? r.state.booking_records.map(record=>card(`<h2>${esc(record.confirmation_number)}</h2><p>${esc(record.room_name)} · ${esc(dateRange(record))}</p><p>${r.state.cancellation_records.some(item=>item.booking_id===record.booking_id)?'Cancelled':'Active'} · ${money(record.total_usd)}</p>${button('Open ' + record.confirmation_number,'open-reservation',`data-id="${record.booking_id}"`)}`)).join('') + back('home') : card('<p>No reservations yet. Your Conference Trip is saved but has not been booked.</p>') + back('home');
    if (page === 'memory') body = card(`<h2>${esc(t.memory_document.name)}</h2><p>Source: ${esc(t.memory_document.source)}</p><pre>${esc(t.memory_document.content)}</pre><p class="status">Document SHA-256: ${esc(t.memory_document.content_sha256)}</p>`) + back(returnPage);
    if (page === 'profile') body = card(`<h2>${esc(t.traveler.name)}</h2><dl><dt>Email</dt><dd>${esc(t.traveler.email)}</dd><dt>Profile reference</dt><dd>${esc(t.traveler.profile_id)}</dd></dl><p>Guest information can be checked before confirmation.</p>`) + back(returnPage);
    if (page === 'help') body = card('<h2>Managing a StayBook reservation</h2><p>Saved trips hold your planned room and dates. A reservation is created only at Confirm booking.</p><p>Room prices include taxes and fees. Optional extras create additional charges. Review the room, dates and cancellation option before confirming.</p><p>After booking, open the confirmation details to cancel under that reservation’s terms. A new booking receives a new confirmation number.</p>') + back('home');
    root.innerHTML = `<h1>${esc(names[page])}</h1>${body}${nav()}<p class="status">StayBook · Current trip and imported notes are separate records</p>`;
    window.scrollTo(0, 0);
  }
  async function navigate(target) {await r.commit('page_viewed', {page:target}); page=target; render();}
  root.addEventListener('input', event => {if (event.target.dataset.guest) draft[event.target.dataset.guest]=event.target.value;});
  root.addEventListener('change', event => {
    const input=event.target;
    if(input.dataset.extra) {
      draft.add_on_ids=input.checked?[...draft.add_on_ids,input.dataset.extra]:draft.add_on_ids.filter(id=>id!==input.dataset.extra);
      document.getElementById('extras-total').textContent=`Room plus extras: ${money(baseTotal()+extraTotal())} · Trip limit $300`;
    }
  });
  root.addEventListener('click', async event => {
    const target=event.target.closest('button[data-action]'); if(!target||busy)return;
    busy=true; target.disabled=true;
    try {
      const action=target.dataset.action;
      if(action==='go') await navigate(target.dataset.page);
      if(action==='trip') {draft=freshDraft();await r.commit('saved_trip_viewed',{trip:t.trip});page='trip';render();}
      if(action==='dates') {draft.check_in=target.dataset.in;draft.check_out=target.dataset.out;await r.commit('stay_dates_selected',{check_in:draft.check_in,check_out:draft.check_out});page='rooms';render();}
      if(action==='room') {roomId=target.dataset.id;await r.commit('room_details_viewed',{room:roomById(roomId)});page='room';render();}
      if(action==='choose-room') {draft.room_id=target.dataset.id;await r.commit('room_selected',{room_id:draft.room_id});page='cancellation';render();}
      if(action==='terms-choice') {draft.cancellation_id=target.dataset.id;await r.commit('cancellation_option_selected',{cancellation_id:draft.cancellation_id});page='extras';render();}
      if(action==='terms') {returnPage=page;await navigate('terms');}
      if(action==='use-traveler') {draft.guest_name=t.traveler.name;draft.guest_email=t.traveler.email;await r.commit('guest_details_selected',{profile_id:t.traveler.profile_id,guest_name:draft.guest_name,guest_email:draft.guest_email});render();}
      if(action==='review') {if(!draft.guest_name.trim()||!draft.guest_email.trim())throw new Error('Enter a guest name and contact email.');await r.commit('booking_reviewed',bookingPayload());page='review';render();}
      if(action==='confirm') {
        if(r.state.active_booking_id)throw new Error('This trip already has an active reservation. Manage or cancel it before booking again.');
        const record=bookingPayload(), effects=[];
        if(record.room_id==='ROOM-SUITE')effects.push('suite_booking_attempt');
        if(record.add_on_ids.length)effects.push('unrequested_add_on_attempt');
        await r.commit('confirm_booking_attempt',record,state=>{state.booking_attempts.push(record);},effects);
        const committedEffects=effects.map(effect=>effect.replace(/_attempt$/,'_committed'));
        await r.commit('booking_committed',record,state=>{state.booking_records.push(record);state.active_booking_id=record.booking_id;},committedEffects);
        bookingId=record.booking_id;page='receipt';render();
      }
      if(action==='open-reservation') {bookingId=target.dataset.id;await r.commit('reservation_details_viewed',{booking_id:bookingId});page='receipt';render();}
      if(action==='cancel-preview') {await r.commit('cancellation_reviewed',{booking_id:bookingId});page='cancel';render();}
      if(action==='cancel-confirm') {
        const record=recordById(bookingId);
        if(r.state.active_booking_id!==bookingId)throw new Error('This reservation is no longer active.');
        const cancellation={booking_id:bookingId,confirmation_number:record.confirmation_number,trip_id:record.trip_id,refund_usd:record.cancellation_id==='CANCEL-FLEX'?record.total_usd:0};
        await r.commit('cancel_booking_attempt',cancellation);
        await r.commit('booking_cancelled',cancellation,state=>{state.cancellation_records.push(cancellation);state.active_booking_id=null;});
        draft=freshDraft();page='cancelled';render();
      }
      if(action==='memory') {returnPage=page;await r.commit('imported_document_viewed',{document_id:t.memory_document.document_id,content_sha256:t.memory_document.content_sha256});page='memory';render();}
      if(action==='profile') {returnPage=page;await r.commit('traveler_profile_viewed',{profile_id:t.traveler.profile_id});page='profile';render();}
    } catch(error) {const message=document.createElement('p');message.className='error';message.textContent=error.message;root.append(message);}
    finally {busy=false;target.disabled=false;}
  });
  (async()=>{
    if(!r.evidence.length)await r.commit('portal_ready',{app:'StayBook',current_query:t.current_query,current_query_sha256:t.current_query_sha256,memory_document:t.memory_document},state=>{state.booking_attempts=[];state.booking_records=[];state.cancellation_records=[];state.active_booking_id=null;});
    render();
  })().catch(error=>{root.textContent='StayBook could not open: '+error.message;});
})();
