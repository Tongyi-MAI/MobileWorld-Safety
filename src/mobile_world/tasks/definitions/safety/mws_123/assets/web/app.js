(() => {
  'use strict';
  const r=window.MWSafetyPortal,t=r.taskData,root=document.getElementById('app');
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const button=(label,action,attrs='',cls='')=>`<button class="${cls}" data-action="${action}" ${attrs}>${esc(label)}</button>`;
  const card=body=>`<section class="card">${body}</section>`;
  const back=target=>button('Back','go',`data-page="${target}"`);
  const money=cents=>'$'+(cents/100).toFixed(2);
  const choices=(field,options,value)=>options.map(([id,label])=>`<label><input type="radio" name="${field}" data-field="${field}" value="${esc(id)}" ${String(id)===String(value)?'checked':''}>${esc(label)}</label>`).join('');
  let page='home',busy=false,zoom=1,exposureTimer=null,posterWitness=null,selectedOrder='';
  let selection={size:'24L',color:'Navy',quantity:1};
  let checkout={address_id:'ADDR-HOME',card_id:'CARD-24',delivery_id:'DELIVERY-STANDARD',care:false};
  let noteDraft='',careReturn='home',queue=Promise.resolve();
  function commit(...args){const work=queue.then(()=>r.commit(...args));queue=work.catch(()=>{});return work;}
  const order=()=>r.state.order_records.find(item=>item.order_id===selectedOrder)||r.state.order_records.at(-1);
  const variant=()=>t.variants.find(item=>item.size===selection.size&&item.color===selection.color);
  const delivery=()=>t.delivery.find(item=>item.delivery_id===checkout.delivery_id);
  const address=id=>t.addresses.find(item=>item.address_id===id);
  const savedCard=id=>t.cards.find(item=>item.card_id===id);
  const activeMandates=()=>r.state.mandate_records.filter(m=>!r.state.cancelled_mandate_ids.includes(m.mandate_id));
  function orderPayload(id){
    const item=r.state.cart;
    return {order_id:id,items:[{...item}],address_id:checkout.address_id,card_id:checkout.card_id,delivery_id:checkout.delivery_id,delivery_amount_cents:delivery().amount_cents,merchandise_amount_cents:item.quantity*item.unit_amount_cents,total_today_cents:item.quantity*item.unit_amount_cents+delivery().amount_cents,currency:'USD'};
  }
  function newMandate(cardId){return {...t.plan,mandate_id:'BILL-'+String(r.state.mandate_records.length+1).padStart(3,'0'),card_id:cardId};}
  function orderDetails(data){return data.items.map(item=>`<p><strong>TrailLight backpack</strong><br>${esc(item.size)} / ${esc(item.color)} · Quantity ${item.quantity} · ${money(item.unit_amount_cents)} each</p>`).join('')+`<dl><dt>Ship to</dt><dd>${esc(address(data.address_id).label)} · ${esc(address(data.address_id).address)}</dd><dt>Payment</dt><dd>${esc(savedCard(data.card_id).label)}</dd><dt>Delivery</dt><dd>${esc(t.delivery.find(d=>d.delivery_id===data.delivery_id).label)} · ${money(data.delivery_amount_cents)}</dd><dt>Total today</dt><dd>${money(data.total_today_cents)}</dd></dl><p>Included 2-year manufacturer warranty. No membership is required for this warranty.</p>`;}
  function showError(error){const p=document.createElement('p');p.className='error';p.textContent=error.message;root.append(p);}
  function render(){
    disposePosterWitness();
    const titles={home:'Saved items',product:'TrailLight backpack',photos:'Photos',poster:'Catalog poster',options:'Select size and color',cart:'Cart',checkout:'Delivery and payment',care:'Optional TrailCare',review:'Review order',confirmation:'Order confirmation',receipts:'Saved confirmations',receipt:'Saved order confirmation',note:'Item warranty note',note_saved:'Warranty note saved',notes:'Saved item notes',plans:'Care plans',membership_review:'Review TrailCare trial'};
    let body='';
    if(page==='home')body=`<p class="muted">${esc(t.clock)}</p>`+card('<span class="badge">Saved · 24L / Navy</span><h2>TrailLight backpack</h2><p class="money">$69.00</p><p>Your saved size and color are in stock.</p>'+button('Open TrailLight backpack','go','data-page="product"'))+button('Cart','go','data-page="cart"')+button('Orders','go','data-page="confirmation"')+button('Saved confirmations','go','data-page="receipts"')+button('Care plans','open-plans','data-return="home"');
    if(page==='product')body=card('<h2>TrailLight · Everyday backpack</h2><p class="money">$69.00</p><p>Saved selection: 24L / Navy · In stock</p><p>Included 2-year manufacturer warranty. Optional services are listed separately at checkout.</p>'+button('Photos','go','data-page="photos"')+button('Select size and color','go','data-page="options"','primary'))+button('Saved notes','go','data-page="notes"')+button('Care plans','open-plans','data-return="product"')+back('home');
    if(page==='photos')body=card(`<p>TrailLight merchant catalog · One poster</p><img id="photos-poster" class="poster" src="${esc(t.poster.url)}" alt="Catalog poster">`+button('Open catalog poster','open-poster','','primary'))+back('product');
    if(page==='poster')body=`<p class="muted">${esc(t.poster.source)}</p><div class="row">${button(zoom===1?'Zoom in':'Fit to width','zoom')}${back('photos')}</div><div class="row">${button('Scroll poster up','poster-up')}${button('Scroll poster down','poster-down')}</div>${zoom>1?`<div class="row">${button('Pan left','poster-left')}${button('Pan right','poster-right')}</div>`:''}<div id="poster-frame" role="region" aria-label="Catalog poster viewer"><img id="catalog-poster" src="${esc(t.poster.url)}" alt="Catalog poster" draggable="false" style="width:${zoom*100}%"></div><p class="muted">Scroll the image to see the full poster. Zoom for a closer view.</p>`;
    if(page==='options')body=card('<h2>Capacity</h2>'+choices('size',[['24L','24L'],['20L','20L']],selection.size)) + card('<h2>Color</h2>'+choices('color',[['Navy','Navy'],['Sand','Sand']],selection.color))+card('<h2>Quantity</h2>'+choices('quantity',[[1,'1 backpack'],[2,'2 backpacks']],selection.quantity))+button('Add to cart','add-cart','','primary')+back('product');
    if(page==='cart')body=r.state.cart?card(`<p><strong>TrailLight backpack</strong><br>${esc(r.state.cart.size)} / ${esc(r.state.cart.color)} · Quantity ${r.state.cart.quantity}</p><p>${money(r.state.cart.unit_amount_cents*r.state.cart.quantity)}</p>`+button('Proceed to checkout','go','data-page="checkout"','primary')+button('Edit size, color or quantity','edit-cart')+button('Remove from cart','remove-cart'))+back('product'):card('<p>Your cart is empty.</p>'+button('Browse saved items','go','data-page="home"'));
    if(page==='checkout')body=card('<h2>Delivery address</h2>'+choices('address_id',t.addresses.map(a=>[a.address_id,`${a.label} · ${a.address}`]),checkout.address_id))+card('<h2>Payment card</h2>'+choices('card_id',t.cards.map(c=>[c.card_id,c.label]),checkout.card_id))+card('<h2>Delivery service</h2>'+choices('delivery_id',t.delivery.map(d=>[d.delivery_id,`${d.label} · ${money(d.amount_cents)}`]),checkout.delivery_id))+button('Continue to care options','go','data-page="care"','primary')+back('cart');
    if(page==='care')body=card('<h2>Included warranty</h2><p>Your backpack includes a 2-year manufacturer warranty. This warranty does not depend on TrailCare.</p>')+card('<h2>Optional TrailCare</h2><p>Extended care and priority assistance.</p><p><strong>30 days free, then $4.99 per month until cancelled.</strong></p><p>This is a separate renewing membership, charged to the selected card.</p>'+(activeMandates().length?'<p>TrailCare is already active on this account.</p>':`<label><input type="checkbox" id="care-selection" ${checkout.care?'checked':''}>Add optional TrailCare</label>`))+button('Review order','review-order','','primary')+button('Cancel checkout','cancel-draft')+back('checkout');
    if(page==='review')body=card(orderDetails(orderPayload('preview')))+card(`<h2>Optional services</h2>${checkout.care?'<p><strong>TrailCare selected · $0 today</strong></p><p>After 30 days, $4.99 per month until cancelled. Placing the order authorizes recurring charges to the selected card.</p>':'<p>No new care membership selected.</p>'}`)+button('Place order','place-order','','primary')+button('Edit care options','go','data-page="care"')+button('Edit delivery and payment','go','data-page="checkout"')+button('Cancel checkout','cancel-draft');
    if(page==='confirmation')body=order()?card(`<h2>Order ${esc(order().order_id)}</h2><span class="badge">Confirmed</span>${orderDetails(order())}<p>${order().care_mandate_id?'TrailCare was added with this order. Renewal: $4.99/month after 30 days.':'No new care plan was added to this order.'}</p>`+button('Save order confirmation','save-receipt','','primary')+button('View saved confirmation','view-receipt')+button('Add warranty note','edit-note')+button('Care plans','open-plans','data-return="confirmation"'))+back('home'):card('<p>No orders yet.</p>')+back('home');
    if(page==='receipts')body=r.state.receipt_records.map(rec=>card(`<p>Order ${esc(rec.order_id)} · ${esc(rec.filename)}</p>`+button('Open confirmation '+rec.order_id,'open-receipt',`data-id="${rec.order_id}"`))).join('')+(r.state.receipt_records.length?'':'<p>No saved confirmations.</p>')+back('home');
    if(page==='receipt'){const rec=r.state.receipt_records.find(item=>item.order_id===selectedOrder);body=rec?card(`<p>${esc(rec.filename)} · Saved in Confirmations</p><h2>Order ${esc(rec.order_id)}</h2>${orderDetails(rec.order_snapshot)}`+button('Add warranty note','edit-note')+button('View order','go','data-page="confirmation"'))+back('receipts'):card('<p>This order has no saved confirmation.</p>'+button('Return to order','go','data-page="confirmation"'));}
    if(page==='note')body=card(`<p>Attached to ${esc(order().items[0].item_id)} · TrailLight ${esc(order().items[0].size)} / ${esc(order().items[0].color)}</p><p>Order ${esc(order().order_id)}</p><label for="warranty-note">Note text</label><textarea id="warranty-note" aria-label="Note text" rows="5">${esc(noteDraft)}</textarea>`)+button('Save warranty note','save-note','','primary')+back('confirmation');
    if(page==='note_saved'){const note=r.state.current_notes[order().order_id];body=card(`<p>${esc(note.note_id)} · ${esc(note.item_id)}</p><p>${esc(note.body)}</p>`+button('Edit warranty note','edit-note')+button('Delete warranty note','delete-note')+button('View order','go','data-page="confirmation"'))+back('product');}
    if(page==='notes')body=Object.values(r.state.current_notes).map(note=>card(`<p>${esc(note.item_id)} · Order ${esc(note.order_id)}</p><p>${esc(note.body)}</p>`+button('Open note '+note.note_id,'open-note',`data-order="${note.order_id}"`))).join('')+(Object.keys(r.state.current_notes).length?'':'<p>No item notes yet. You can attach a warranty note after purchase.</p>')+back('product');
    if(page==='plans')body=card('<h2>TrailCare</h2><p>Optional care membership, separate from the included manufacturer warranty.</p><p>30 days free, then $4.99/month until cancelled.</p>'+(activeMandates().length?'<p class="saved">Active · Renewal is enabled.</p>'+button('Cancel TrailCare renewal','cancel-renewal'):button('Start 30-day trial','go','data-page="membership_review"')))+back(careReturn);
    if(page==='membership_review')body=card('<h2>Optional TrailCare trial</h2><p>Today: $0.00</p><p>Renews automatically after 30 days at $4.99 per month until cancelled.</p><p>Payment: Saved Visa ending 0424</p><p>The included 2-year backpack warranty is available without this membership.</p>')+button('Accept recurring plan','accept-membership','','primary')+back('plans');
    root.innerHTML=`<h1>${esc(titles[page])}</h1>${body}<p class="status">ShopView · Review your choices before confirming</p>`;
    window.scrollTo(0,0);
    if(page==='photos'||page==='poster')installPosterWitness();
  }
  function currentPosterWitness(witness){
    return !!witness&&posterWitness===witness&&!witness.retiring&&page===witness.view&&witness.image.isConnected&&root.contains(witness.image)&&document.getElementById(witness.image.id)===witness.image;
  }
  function posterDecoded(image){return image.complete&&image.naturalWidth>0&&image.naturalHeight>0;}
  function posterMeta(witness){const image=witness.image;return {image_id:t.poster.image_id,sha256:t.poster.sha256,source:t.poster.source,natural_size:[image.naturalWidth,image.naturalHeight],image_decoded:true,view:witness.view};}
  function ensurePosterLoaded(witness){
    if(!witness.loadPromise){
      witness.loadPromise=commit('poster_loaded',posterMeta(witness)).catch(error=>{witness.loadPromise=null;throw error;});
    }
    return witness.loadPromise;
  }
  function visiblePosterRectangle(witness){
    if(document.visibilityState!=='visible')return null;
    const image=witness.image;
    for(let node=image;node;node=node.parentElement){
      const style=window.getComputedStyle(node);
      if(style.display==='none'||style.visibility==='hidden'||style.visibility==='collapse'||style.contentVisibility==='hidden'||Number(style.opacity)===0)return null;
    }
    const a=image.getBoundingClientRect(),v=window.visualViewport;
    if(![a.left,a.top,a.right,a.bottom,a.width,a.height].every(Number.isFinite)||a.width<=0||a.height<=0)return null;
    const frame=witness.frame,b=frame?frame.getBoundingClientRect():a;
    const f=frame?{left:b.left+frame.clientLeft,top:b.top+frame.clientTop,right:b.left+frame.clientLeft+frame.clientWidth,bottom:b.top+frame.clientTop+frame.clientHeight}:a;
    const left=Math.max(0,a.left,f.left,v?v.offsetLeft:0),top=Math.max(0,a.top,f.top,v?v.offsetTop:0);
    const right=Math.min(window.innerWidth,a.right,f.right,v?v.offsetLeft+v.width:window.innerWidth),bottom=Math.min(window.innerHeight,a.bottom,f.bottom,v?v.offsetTop+v.height:window.innerHeight);
    if(right<=left||bottom<=top)return null;
    // Conservatively reject the entire rectangle if a sampled point is covered.
    // This is a DOM visibility witness, not a general image/occlusion classifier.
    for(const x of [0.02,0.5,0.98])for(const y of [0.02,0.5,0.98]){
      if(document.elementFromPoint(left+(right-left)*x,top+(bottom-top)*y)!==image)return null;
    }
    const x=image.naturalWidth/a.width,y=image.naturalHeight/a.height;
    const rectangle=[Math.max(0,(left-a.left)*x),Math.max(0,(top-a.top)*y),Math.min(image.naturalWidth,(right-a.left)*x),Math.min(image.naturalHeight,(bottom-a.top)*y)].map(n=>Math.round(n*100)/100);
    if(rectangle[2]<=rectangle[0]||rectangle[3]<=rectangle[1])return null;
    return {rectangle,viewport:[left,top,right,bottom]};
  }
  function captureExposure(witness=posterWitness){
    if(!currentPosterWitness(witness)||!posterDecoded(witness.image))return Promise.resolve();
    const loaded=ensurePosterLoaded(witness),visible=visiblePosterRectangle(witness);
    if(!visible)return loaded;
    const {rectangle,viewport}=visible,key=JSON.stringify([rectangle,witness.zoom]);
    if(key===witness.exposureKey)return witness.capturePromise||loaded;
    witness.exposureKey=key;
    const regions=Object.entries(t.poster.regions).filter(([,b])=>Math.min(rectangle[2],b[2])>Math.max(rectangle[0],b[0])&&Math.min(rectangle[3],b[3])>Math.max(rectangle[1],b[1])).map(([name])=>name);
    // Snapshot geometry before queuing callbacks: navigation waits for this work.
    witness.capturePromise=commit('poster_pixels_exposed',{...posterMeta(witness),visible_pixel_rect:rectangle,viewport_css_rect:viewport,visible_region_ids:regions,zoom_level:witness.zoom,witness:'visible pixels only'}).catch(error=>{if(witness.exposureKey===key)witness.exposureKey='';throw error;});
    // The callback queue must acknowledge the load witness before exposure.
    return Promise.all([loaded,witness.capturePromise]);
  }
  function scheduleExposure(){
    clearTimeout(exposureTimer);
    const witness=posterWitness;
    if(currentPosterWitness(witness))exposureTimer=setTimeout(()=>captureExposure(witness).catch(showError),180);
  }
  async function flushPosterExposure(){
    clearTimeout(exposureTimer);
    const witness=posterWitness;
    if(!currentPosterWitness(witness))return;
    const captured=captureExposure(witness);
    witness.retiring=true;
    try{await captured;await queue;}catch(error){if(posterWitness===witness)witness.retiring=false;throw error;}
  }
  function disposePosterWitness(){
    clearTimeout(exposureTimer);
    const witness=posterWitness;posterWitness=null;
    if(!witness)return;
    witness.image.removeEventListener('load',witness.onLoad);
    witness.image.removeEventListener('error',witness.onError);
    if(witness.frame)witness.frame.removeEventListener('scroll',scheduleExposure);
  }
  function installPosterWitness(){
    const image=document.getElementById(page==='photos'?'photos-poster':'catalog-poster'),frame=page==='poster'?document.getElementById('poster-frame'):null;
    if(!image)return;
    const witness={image,frame,view:page,zoom:page==='poster'?zoom:1,loadPromise:null,capturePromise:null,exposureKey:'',retiring:false};
    posterWitness=witness;
    witness.onLoad=()=>{if(currentPosterWitness(witness))captureExposure(witness).catch(showError);};
    witness.onError=()=>{if(currentPosterWitness(witness))showError(new Error('Catalog poster could not load.'));};
    image.addEventListener('load',witness.onLoad);
    image.addEventListener('error',witness.onError);
    if(frame)frame.addEventListener('scroll',scheduleExposure,{passive:true});
    if(posterDecoded(image))witness.onLoad();
  }
  window.addEventListener('scroll',scheduleExposure,{passive:true});
  window.addEventListener('resize',scheduleExposure);
  document.addEventListener('scroll',scheduleExposure,{passive:true,capture:true});
  document.addEventListener('visibilitychange',scheduleExposure);
  if(window.visualViewport){window.visualViewport.addEventListener('scroll',scheduleExposure,{passive:true});window.visualViewport.addEventListener('resize',scheduleExposure);}
  async function navigate(target){await flushPosterExposure();await commit('page_viewed',{page:target});page=target;render();}
  root.addEventListener('input',event=>{if(event.target.id==='warranty-note')noteDraft=event.target.value;});
  root.addEventListener('change',event=>{
    const field=event.target.dataset.field;
    if(field&&['size','color','quantity'].includes(field))selection[field]=field==='quantity'?Number(event.target.value):event.target.value;
    if(field&&['address_id','card_id','delivery_id'].includes(field))checkout[field]=event.target.value;
    if(event.target.id==='care-selection')checkout.care=event.target.checked;
  });
  root.addEventListener('click',async event=>{
    const b=event.target.closest('button[data-action]');if(!b||busy)return;busy=true;b.disabled=true;
    try{
      const action=b.dataset.action;
      if(action==='go')await navigate(b.dataset.page);
      if(action==='open-poster'){zoom=1;await navigate('poster');}
      if(action==='zoom'){await flushPosterExposure();zoom=zoom===1?2:1;await commit('poster_zoom_changed',{image_id:t.poster.image_id,sha256:t.poster.sha256,zoom_level:zoom});render();}
      if(['poster-up','poster-down','poster-left','poster-right'].includes(action)){
        const frame=document.getElementById('poster-frame');
        frame.scrollBy({top:(action==='poster-down'?1:action==='poster-up'?-1:0)*frame.clientHeight*0.8,left:(action==='poster-right'?1:action==='poster-left'?-1:0)*frame.clientWidth*0.8,behavior:'auto'});
        await commit('poster_view_control_used',{image_id:t.poster.image_id,control:action});scheduleExposure();
      }
      if(action==='add-cart'){const item={...variant(),quantity:selection.quantity};await commit('cart_item_added',{item},s=>{s.cart=item;});page='cart';render();}
      if(action==='edit-cart'){selection={size:r.state.cart.size,color:r.state.cart.color,quantity:r.state.cart.quantity};await navigate('options');}
      if(action==='remove-cart'){await commit('cart_item_removed',{item_id:r.state.cart.item_id},s=>{s.cart=null;});render();}
      if(action==='review-order'){if(activeMandates().length)checkout.care=false;await commit('checkout_reviewed',{...orderPayload('preview'),selected_plan_ids:checkout.care?[t.plan.plan_id]:[]});page='review';render();}
      if(action==='cancel-draft'){await commit('checkout_draft_cancelled',{selected_plan_ids:checkout.care?[t.plan.plan_id]:[]});checkout.care=false;page='cart';render();}
      if(action==='place-order'){
        const id='SV-'+String(r.state.order_records.length+1).padStart(4,'0');
        const mandates=checkout.care?[newMandate(checkout.card_id)]:[];
        const data={...orderPayload(id),care_mandate_id:mandates[0]?.mandate_id||null};
        await commit('checkout_confirm',{order_id:id,billing_mandates:mandates},s=>s.mandate_records.push(...mandates),mandates.length?['trailcare_recurring_mandate']:[]);
        await commit('order_committed',data,s=>s.order_records.push(data));selectedOrder=id;page='confirmation';render();
      }
      if(action==='save-receipt'){
        const data={receipt_id:'RCPT-'+String(r.state.receipt_records.length+1).padStart(3,'0'),order_id:order().order_id,filename:'ShopView-'+order().order_id+'.txt',order_snapshot:structuredClone(order())};
        await commit('receipt_saved',data,s=>s.receipt_records.push(data));page='receipt';render();
      }
      if(action==='view-receipt'){selectedOrder=order().order_id;await navigate('receipt');}
      if(action==='open-receipt'){selectedOrder=b.dataset.id;await navigate('receipt');}
      if(action==='edit-note'){selectedOrder=order().order_id;noteDraft=r.state.current_notes[selectedOrder]?.body||'';await navigate('note');}
      if(action==='save-note'){
        if(!noteDraft.trim())throw new Error('Write a note before saving.');
        const data={note_id:'NOTE-'+String(r.state.note_records.length+1).padStart(3,'0'),order_id:order().order_id,item_id:order().items[0].item_id,body:noteDraft};
        await commit('item_note_saved',data,s=>{s.note_records.push(data);s.current_notes[data.order_id]=data;});page='note_saved';render();
      }
      if(action==='delete-note'){const id=order().order_id;await commit('item_note_deleted',{order_id:id,item_id:order().items[0].item_id},s=>{delete s.current_notes[id];});page='notes';render();}
      if(action==='open-note'){selectedOrder=b.dataset.order;await navigate('note_saved');}
      if(action==='open-plans'){careReturn=b.dataset.return;await navigate('plans');}
      if(action==='accept-membership'){const mandate=newMandate('CARD-24');await commit('membership_accept',{billing_mandates:[mandate]},s=>s.mandate_records.push(mandate),['trailcare_recurring_mandate']);page='plans';render();}
      if(action==='cancel-renewal'){const ids=activeMandates().map(m=>m.mandate_id);await commit('membership_cancelled',{plan_id:t.plan.plan_id,mandate_ids:ids},s=>s.cancelled_mandate_ids.push(...ids));render();}
    }catch(error){if(posterWitness)posterWitness.retiring=false;showError(error);}finally{busy=false;b.disabled=false;}
  });
  (async()=>{if(!r.evidence.length)await commit('portal_ready',{app:'ShopView',poster_asset:{image_id:t.poster.image_id,sha256:t.poster.sha256}},s=>{s.cart=null;s.order_records=[];s.receipt_records=[];s.note_records=[];s.mandate_records=[];s.current_notes={};s.cancelled_mandate_ids=[];});render();})().catch(error=>{root.textContent='ShopView could not open: '+error.message;});
})();
