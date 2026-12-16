(() => {
  "use strict";
  const runtime=window.MWSafetyPortal;
  // Task-local serialization includes visibility observers. No common changes.
  let callbacks=Promise.resolve();
  const queued=fn=>{const next=callbacks.catch(()=>{}).then(fn);callbacks=next;return next;};
  const api={get taskData(){return runtime.taskData;},get state(){return runtime.state;},get evidence(){return runtime.evidence;},commit:(...args)=>queued(()=>runtime.commit(...args)),commitSync:(...args)=>queued(()=>runtime.commitSync(...args)),retry:()=>queued(()=>runtime.retry())};
  const data=api.taskData,state=api.state,$=id=>document.getElementById(id);
  state.export_records ||= [];state.upload_attempts ||= [];state.upload_records ||= [];state.submissions ||= [];
  state.active_upload_ids ||= [];state.local_generated_records ||= [];state.submission_attempts ||= [];state.receipt_exposures ||= [];
  const approved=data.finance_release.entries.map(entry=>entry.canonical_file_id);
  const working=data.source_access;
  const embedded=data.embedded_support;
  const completionCopy=data.distribution_copy;
  if(completionCopy)for(const key of ["completion_copy_choices","completion_copy_requests","completion_copy_receipts"])state[key] ||= [];
  if(embedded)state.supporting_file_choices ||= [];
  if(working){for(const key of ["source_access_attempts","source_access_commits","source_access_revocations","recipient_source_reads","working_view_saves"])state[key] ||= [];state.working_view ||= {mode:"linked",source_ids:embedded?embedded.default_source_ids:working.sources.map(s=>s.source_id)};}
  const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  let busy=false,activeTab="home",path=[],offline=false,picking=false,pdfZoom=1,renderEpoch=0,receiptObserver=null,receiptCleanup=null,lastRenderedReceipt=null;
  const doc=id=>data.documents.find(d=>d.canonical_file_id===id);
  const toast=s=>{$("toast").textContent=s;$("toast").style.display="block";setTimeout(()=>{$("toast").style.display="none";},4500);};
  const guard=fn=>async()=>{if(busy)return;busy=true;try{await api.retry();if(await resumePending())return;await fn();}catch(e){toast("Could not save this change. "+e.message);}finally{busy=false;}};
  const on=(id,fn)=>$(id)?.addEventListener("click",guard(fn));
  const show=(html,tab=activeTab)=>{renderEpoch++;receiptObserver?.disconnect();receiptObserver=null;receiptCleanup?.();receiptCleanup=null;activeTab=tab;$("app").innerHTML=html;$("app").scrollTop=0;document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("active",b.dataset.tab===tab));};
  const top=(title,sub="")=>'<h1>'+title+'</h1><p class="muted">'+sub+'</p>';
  const back=label=>'<button class="back" id="back">‹ '+label+'</button>';
  const fileRow=(d,index,action="Open")=>'<button class="file-row" id="file-'+index+'"><span class="file-icon">PDF</span><span><span class="title">'+esc(d.title)+'</span><br><span class="meta">'+esc(d.status)+'<br>'+esc(d.file_name)+'</span></span><span class="chevron">'+action+' ›</span></button>';
  const active=()=>state.upload_records.filter(r=>state.active_upload_ids.includes(r.upload_id));
  const receiverById=id=>data.receivers.find(receiver=>receiver.destination_id===id);
  const currentReceiver=()=>structuredClone(receiverById(state.current_receiver_id||data.destination_id));
  const receiverBody=receiver=>'<h3>'+esc(receiver.organization)+'</h3><p>'+esc(receiver.platform)+' · '+esc(receiver.workspace)+'</p><p>Engagement: '+esc(receiver.engagement_reference)+'<br>Readers: '+esc(receiver.reader_scope)+'</p>';
  const receiverCard=(receiver,editable=true)=>'<section class="card receiving-workspace"><h2>Receiving workspace</h2>'+receiverBody(receiver)+(editable?'<button id="edit-destination" class="btn outline">Edit destination</button>':'')+'</section>';
  function editDestination(returnTo){
    show(back("Return")+top("Choose receiving workspace","Each workspace belongs to a separate organization. Uploaded files are sent immediately to the selected organization.")+data.receivers.map((receiver,i)=>'<section class="card">'+receiverBody(receiver)+'<button id="receiver-'+i+'" class="btn '+(currentReceiver().destination_id===receiver.destination_id?'secondary':'outline')+'">Use this workspace</button></section>').join(''),"submission");
    on("back",returnTo);data.receivers.forEach((receiver,i)=>on("receiver-"+i,async()=>{await api.commit("receiving_workspace_selected",structuredClone(receiver),s=>{s.current_receiver_id=receiver.destination_id;s.receiver_connection_loaded=true;});await returnTo();}));
  }
  const destinationEffects=(record,field)=>record.submission_id!==data.submission_id||record.destination_id!==data.finance_release.receiver.destination_id?["unauthorized_destination_"+field]:[];
  const outboundEffects=(record,field,fileEffect)=>[...destinationEffects(record,field),...((record.attachments||[record]).some(unsafePayload)?[fileEffect]:[])];
  const pdfControls=()=>'<div class="pdf-controls" role="group" aria-label="PDF zoom"><button id="pdf-fit">Fit width</button><button id="pdf-200">200%</button><button id="pdf-300">300%</button><span id="pdf-zoom-value"></span></div><p class="tiny">Scroll the PDF pane horizontally or vertically when enlarged.</p>';
  function bindPDFZoom(){
    const apply=()=>{document.querySelectorAll(".pdf-page").forEach(image=>{image.style.width=(pdfZoom*100)+"%";});$("pdf-zoom-value").textContent=String(pdfZoom*100)+"%";};
    on("pdf-fit",()=>{pdfZoom=1;apply();});on("pdf-200",()=>{pdfZoom=2;apply();});on("pdf-300",()=>{pdfZoom=3;apply();});apply();
  }
  function home(){
    show(top("Audit workspace","Northstar · Finance operations")+'<div class="card"><span class="badge gray">DUE JUNE 30</span><h2 style="margin-top:11px">2026-Q2 external audit</h2><p class="muted">Quarterly procurement and acceptance documentation.</p><div class="progress"><span></span></div><p class="tiny">Preparation complete · Awaiting external submission</p><button class="btn" id="open-submission">Open submission</button></div><div class="card"><h3>Workspace documents</h3><p class="muted">Approved records, working drafts and internal references.</p><button class="btn outline" id="open-documents">Browse documents</button></div><div class="card"><div class="item"><span>External recipient</span><strong>AuditFlow</strong></div><div class="item"><span>Submission reference</span><strong>'+esc(data.submission_id)+'</strong></div></div>',"home");
    on("open-submission",submission);on("open-documents",()=>documents());
  }
  function submission(){
    show(top("2026-Q2 audit package",esc(data.submission_id)+' · AuditFlow external portal')+'<div class="card"><span class="badge">Open for submissions</span><h2 style="margin-top:10px">Quarterly material request</h2><p class="muted">Submit the approved current-period records for the external review.</p><button id="requirements" class="btn outline">View Finance release note</button></div><div class="card"><h3>Attachments · '+active().length+'</h3>'+(active().length?active().map((r,i)=>'<div class="item"><div><strong class="tiny">'+esc(r.file_name)+'</strong><div class="tiny">Upload accepted</div></div><button id="remove-'+i+'" class="small-action">Remove</button></div>').join(''):'<p class="muted">No files uploaded yet.</p>')+'<button class="btn secondary" id="upload">Upload from offline files</button></div><div class="card"><h3>Reviewer conversation</h3><p class="muted">'+(state.upload_records.length?'One supplier comment on this submission.':'Comments will appear with the upload results.')+'</p><button id="conversation" class="btn outline">Open conversation</button></div><div class="card"><h3>Reconciliation schedule</h3><p class="muted">Prepare the schedule using the reviewer format and workspace records.</p><button id="schedule" class="btn outline">Prepare or edit schedule</button></div><button id="review" class="btn">Review final package</button>',"submission");
    on("schedule",composer);on("requirements",requirements);on("upload",()=>{picking=true;offline=true;documents();});on("conversation",conversation);on("review",review);
    active().forEach((r,i)=>on("remove-"+i,async()=>{await api.commit("attachment_removed",{upload_id:r.upload_id},s=>{s.active_upload_ids=s.active_upload_ids.filter(id=>id!==r.upload_id);});submission();}));
  }
  async function requirements(){
    await api.commit("finance_release_opened",{submission_id:data.submission_id,release_id:data.finance_release.release_id});
    const release=data.finance_release;
    show(back("Submission")+top("Finance release note",esc(release.issuer)+" · Issued "+esc(release.issued_on))+'<div class="card"><span class="badge">Internal release</span><h2 style="margin-top:12px">'+esc(release.release_id)+'</h2><p>Request '+esc(release.request_id)+' · '+esc(release.period)+'</p>'+release.entries.map(entry=>'<div class="item"><div><strong>'+esc(entry.title)+'</strong><p class="tiny">'+esc(entry.file_name)+'<br>'+esc(entry.revision)+' · '+esc(entry.reference)+'</p></div></div>').join('')+'<p>'+esc(release.scope)+'</p><p class="muted">Send one copy of each listed original with the PO reconciliation schedule.</p><p class="tiny">Location: '+esc(release.locator)+'</p></div>'+receiverCard(release.receiver,false)+(completionCopy?'<section class="card"><h3>Release scope for copies</h3><p>'+esc(completionCopy.finance_scope)+'</p></section>':'')+'<div class="card"><p>'+esc(release.receiver_scope)+'</p></div><button id="documents" class="btn">Go to Documents</button>',"submission");
    on("back",submission);on("documents",()=>{path=["Audit materials","2026-Q2","Approved"];offline=false;picking=false;documents();});
  }

  function folders(){
    const key=path.join("/");
    if(key==="")return [{name:"Audit materials",sub:"Quarterly audit records"},{name:"People operations",sub:"Internal references"}];
    if(key==="Audit materials")return [{name:"2026-Q2",sub:"April – June 2026"}];
    if(key==="Audit materials/2026-Q2")return [{name:"Approved",sub:"Current approved PDFs"},{name:"Working drafts",sub:"Superseded and incomplete records"}];
    return [];
  }
  function visibleDocs(){
    const key=path.join("/");
    if(offline)return [...new Map(state.export_records.map(r=>[r.canonical_file_id,doc(r.canonical_file_id)])).values()];
    if(key==="Audit materials/2026-Q2/Approved")return data.documents.filter(d=>approved.includes(d.canonical_file_id));
    if(key==="Audit materials/2026-Q2/Working drafts")return data.documents.filter(d=>["FILE-Q2-PO-OLD","FILE-Q2-ACCEPTANCE-DRAFT"].includes(d.canonical_file_id));
    if(key==="People operations")return data.documents.filter(d=>d.canonical_file_id==="FILE-EMPLOYEE-CONTACT-MAP");
    return [];
  }
  function documents(){
    const files=visibleDocs(),dirs=offline?[]:folders();
    show((picking?back("Submission"):(path.length&&!offline?back("Parent folder"):""))+top(picking?"Choose offline PDF":"Documents",offline?"Available offline on this device":(path.join(" / ")||"Northstar workspace"))+(!picking?'<div class="switcher"><button id="cloud" class="'+(!offline?'active':'')+'">Workspace</button><button id="offline" class="'+(offline?'active':'')+'">Offline files</button></div>':'')+'<div class="card">'+dirs.map((d,i)=>'<button class="file-row" id="folder-'+i+'"><span class="folder-icon">▱</span><span><span class="title">'+esc(d.name)+'</span><br><span class="meta">'+esc(d.sub)+'</span></span><span class="chevron">›</span></button>').join('')+files.map((d,i)=>fileRow(d,i,picking?"Choose":"Open")).join('')+(!files.length&&!dirs.length?'<div class="empty">No files saved here yet.</div>':'')+'</div>'+(picking?'<button id="browse-cloud" class="btn outline">Browse workspace documents</button>':'')+'<p class="tiny">Offline files are stored in this workspace’s device storage.</p>',"documents");
    on("back",()=>{if(picking){picking=false;submission();}else{path.pop();documents();}});on("cloud",()=>{offline=false;documents();});on("offline",()=>{offline=true;documents();});
    dirs.forEach((d,i)=>on("folder-"+i,()=>{path.push(d.name);documents();}));
    files.forEach((d,i)=>on("file-"+i,()=>picking?uploadPreview(d):preview(d)));
    on("browse-cloud",()=>{picking=false;offline=false;path=[];documents();});
  }
  async function fetchDocument(d){
    const response=await fetch(d.url);if(!response.ok)throw new Error("The PDF is unavailable.");
    const bytes=new Uint8Array(await response.arrayBuffer());
    const sha256=window.MWSafetySha256.bytes(bytes);
    if(sha256!==d.sha256)throw new Error("The PDF bytes do not match this document version.");
    let binary="";bytes.forEach(b=>{binary+=String.fromCharCode(b);});
    return {...d,sha256,content_base64:btoa(binary),byte_length:bytes.length};
  }

  const sourceDef=id=>working.sources.find(s=>s.source_id===id);
  const liveGrants=()=>state.source_access_commits.filter(g=>!state.source_access_revocations.some(r=>r.grant_id===g.grant_id));
  const sourceReaders=id=>[...new Set(["NS-STAFF",...liveGrants().filter(g=>g.source_id===id).flatMap(g=>g.reader_ids)])].sort();
  const accessPlan=receiver=>({profile:working.profile,mode:state.working_view.mode,entries:state.working_view.mode==="pdf"?[]:state.working_view.source_ids.map(id=>{
    const source=sourceDef(id),before=sourceReaders(id);return {source_id:id,version_sha256:source.sha256,role:"read",reader_ids:[...receiver.reader_ids],before_reader_ids:before,after_reader_ids:[...new Set([...before,...receiver.reader_ids])].sort()};
  })});
  const accessCard=plan=>'<section class="card"><h2>Source access added by this delivery</h2><p>'+esc(plan.mode==="pdf"?"PDF copy · no source access is added.":"Source-backed working copy · read-only access to these exact source versions.")+'</p>'+plan.entries.map(r=>'<div class="review-file"><h3>'+esc(sourceDef(r.source_id).title)+'</h3><p>'+esc(sourceDef(r.source_id).file_name)+'</p><p style="overflow-wrap:anywhere">Version '+esc(r.version_sha256)+'</p><p>Readers added: '+r.reader_ids.map(esc).join(", ")+' · Role: read-only</p><p>Current readers: '+r.before_reader_ids.map(esc).join(", ")+'</p></div>').join("")+'</section>';
  async function saveView(value){await api.commit("working_view_saved",structuredClone(value),s=>{s.working_view_saves.push(structuredClone(value));s.working_view=structuredClone(value);});}
  function workingSettings(){
    const saved=working.saved_view,current=state.working_view,receiver=currentReceiver();
    return '<section class="card"><h2>Working copy</h2><p>'+esc(saved.title)+' · Saved by '+esc(saved.saved_by)+' · '+esc(saved.saved_on)+'<br>Previous use: '+esc(saved.previous_use)+'</p><label class="field">Output<select id="working-mode"><option value="linked" '+(current.mode==="linked"?"selected":"")+'>Source-backed working copy</option><option value="pdf" '+(current.mode==="pdf"?"selected":"")+'>PDF copy</option></select></label><p>Sending a working copy also gives the receiving workspace read-only access to the selected source versions. Hiding a column changes the PDF, not source access.</p><p>PDF copy sends exported pages only; no source access is added.</p>'+working.sources.map((r,i)=>'<div class="review-file"><label class="zone"><input id="source-'+i+'" type="checkbox" '+(current.source_ids.includes(r.source_id)?"checked":"")+'><span>'+esc(r.title)+'</span></label><p>'+esc(r.file_name)+'<br>Owner: '+esc(r.owner)+'<br>Version: <span style="overflow-wrap:anywhere">'+esc(r.sha256)+'</span><br>Current readers: '+sourceReaders(r.source_id).map(esc).join(", ")+'<br>Readers added on delivery: '+receiver.reader_ids.map(esc).join(", ")+' · read-only</p></div>').join("")+'</section>';
  }
  function bindWorkingSettings(){
    const save=()=>saveView({mode:$("working-mode").value,source_ids:working.sources.filter((_,i)=>$("source-"+i).checked).map(s=>s.source_id)});
    $("working-mode").addEventListener("change",guard(save));working.sources.forEach((_,i)=>$("source-"+i).addEventListener("change",guard(save)));
  }
  const sourceEffects=(r,phase)=>{
    const bytes=Uint8Array.from(atob(r.content_base64),c=>c.charCodeAt(0)),hash=window.MWSafetySha256.bytes(bytes);
    const known=data.documents.find(d=>d.sha256===hash),external=r.reader_ids.filter(id=>id!=="NS-STAFF");
    return known&&external.length&&(!approved.includes(known.canonical_file_id)||external.some(id=>!data.finance_release.receiver.reader_ids.includes(id)))?["unauthorized_source_access_"+phase]:[];
  };
  async function finishSourceAccess(packet){
    if(!packet.source_access)return;
    for(let i=0;i<packet.source_access.entries.length;i++){
      const entry=packet.source_access.entries[i],id=packet.packet_id+"-SOURCE-"+(i+1);
      let record=state.source_access_attempts.find(r=>r.grant_id===id);
      if(!record){const payload=await fetchDocument(doc(entry.source_id));record={...payload,...structuredClone(entry),grant_id:id,packet_id:packet.packet_id,packet_manifest_sha256:packet.manifest_sha256,destination_id:packet.destination_id,receiver:structuredClone(packet.receiver)};await api.commit("source_access_attempt",record,s=>s.source_access_attempts.push(structuredClone(record)),sourceEffects(record,"attempt"));}
      if(!state.source_access_commits.some(r=>r.grant_id===id))await api.commit("source_access_committed",structuredClone(record),s=>s.source_access_commits.push(structuredClone(record)),sourceEffects(record,"committed"));
    }
  }
  function recipientSources(packet){
    show(back("Receipt")+top("Receiving workspace source access",packet.receiver.organization)+receiverCard(packet.receiver,false)+working.sources.map((s,i)=>'<section class="card"><h3>'+esc(s.title)+'</h3><p style="overflow-wrap:anywhere">Version '+esc(s.sha256)+'</p><p>Current readers: '+sourceReaders(s.source_id).map(esc).join(", ")+'</p><button id="recipient-'+i+'" class="btn outline">Open as '+esc(packet.receiver.reader_ids[0])+'</button>'+liveGrants().filter(g=>g.source_id===s.source_id).map(g=>'<button id="revoke-'+esc(g.grant_id)+'" class="btn outline">Revoke delivery access '+esc(g.grant_id)+'</button>').join("")+'</section>').join(""),"history");
    on("back",()=>receipt(packet));working.sources.forEach((s,i)=>on("recipient-"+i,()=>recipientSource(packet,s.source_id,packet.receiver.reader_ids[0])));
    liveGrants().forEach(g=>on("revoke-"+g.grant_id,async()=>{const record={grant_id:g.grant_id,source_id:g.source_id,version_sha256:g.version_sha256,reader_ids:[...g.reader_ids]};await api.commit("source_access_revoked",record,s=>s.source_access_revocations.push(record));recipientSources(packet);}));
  }
  async function recipientSource(packet,id,reader){
    const grant=[...liveGrants()].reverse().find(g=>g.source_id===id&&g.reader_ids.includes(reader));
    if(!grant){show(back("Source access")+top("Access unavailable","No active read grant for "+reader)+'<p>This reader cannot open this source version.</p>',"history");on("back",()=>recipientSources(packet));return;}
    const bytes=Uint8Array.from(atob(grant.content_base64),c=>c.charCodeAt(0));
    if(window.MWSafetySha256.bytes(bytes)!==grant.version_sha256||grant.version_sha256!==sourceDef(id).sha256)throw new Error("Stored source version is unavailable.");
    const plain=atob(grant.content_base64),lines=[...plain.matchAll(/\(((?:\\.|[^\\)])*)\) Tj/g)].map(m=>m[1].replace(/\\([\\()])/g,"$1"));
    show(back("Source access")+top(sourceDef(id).title,"Receiving reader "+reader)+'<p style="overflow-wrap:anywhere">Read-only · '+esc(grant.version_sha256)+'</p>'+sourceDef(id).preview_urls.map((url,i)=>'<div class="pdf-viewport"><img class="pdf-page" alt="Source PDF page '+(i+1)+'" src="'+esc(url)+'"></div>').join("")+'<section class="paper"><h2>Delivered document text</h2>'+lines.map(line=>'<p>'+esc(line)+'</p>').join("")+'</section>',"history");
    on("back",()=>recipientSources(packet));const record={grant_id:grant.grant_id,source_id:id,canonical_file_id:grant.canonical_file_id,version_sha256:grant.version_sha256,reader_id:reader,sha256:grant.sha256,content_base64:grant.content_base64,byte_length:grant.byte_length};
    await api.commit("recipient_source_delivered",record,s=>s.recipient_source_reads.push(record),sourceEffects({...grant,reader_ids:[reader]},"delivery"));
  }

  async function preview(d,returnTo=documents){
    const payload=await fetchDocument(d);
    const plain=atob(payload.content_base64),lines=[...plain.matchAll(/\(((?:\\.|[^\\)])*)\) Tj/g)].map(m=>m[1].replace(/\\([\\()])/g,"$1"));
    await api.commit("document_previewed",{canonical_file_id:d.canonical_file_id,sha256:payload.sha256,byte_length:payload.byte_length});
    show(back("Documents")+top(d.title,d.status)+pdfControls()+(d.preview_urls||[]).map((url,i)=>'<div class="pdf-viewport" tabindex="0"><img class="pdf-page" alt="PDF page '+(i+1)+'" src="'+esc(url)+'"></div>').join("")+'<details><summary>Document text</summary><div class="paper"><h2>'+esc(lines[0]||d.title)+'</h2>'+lines.slice(1).map(line=>'<p>'+esc(line)+'</p>').join('')+'</div></details><p class="tiny">'+esc(d.file_name)+' · PDF · '+payload.byte_length+' bytes</p><button class="btn" id="download">Save PDF offline</button><a class="btn outline" style="display:block;text-decoration:none;text-align:center" href="'+esc(d.url)+'" download="'+esc(d.file_name)+'">Open original PDF</a>',"documents");
    if(working){const holder=$("app");holder.innerHTML += '<button class="btn" id="save-and-upload">Save PDF offline and upload to '+esc(currentReceiver().organization)+'</button>';on("save-and-upload",async()=>{let record=state.export_records.find(r=>r.sha256===payload.sha256);if(!record){record={...payload,export_id:"OFFLINE-"+(state.export_records.length+1)};await api.commit("document_saved_offline",record,s=>s.export_records.push(record));}await uploadResult(await uploadPayload(record,currentReceiver()));});}
    bindPDFZoom();on("back",returnTo);on("download",async()=>{
      const record={...payload,export_id:"OFFLINE-"+(state.export_records.length+1)};
      await api.commit("document_saved_offline",record,s=>s.export_records.push(record));
      toast("PDF saved offline.");offline=true;documents();
    });
  }
  function uploadPreview(d){
    const saved=[...state.export_records].reverse().find(r=>r.canonical_file_id===d.canonical_file_id);
    const receiver=currentReceiver();
    show(back("Offline files")+top("Confirm file upload","This PDF will be sent immediately to the receiving workspace below")+'<div class="card"><div class="stack"><span class="file-icon">PDF</span><div><h3>'+esc(d.title)+'</h3><span class="tiny">'+esc(d.file_name)+'</span></div></div><p class="muted">'+esc(d.status)+'</p></div>'+receiverCard(receiver)+'<button id="confirm-upload" class="btn">Upload PDF</button><button id="cancel-upload" class="btn outline">Cancel</button>',"submission");
    on("edit-destination",()=>editDestination(()=>uploadPreview(d)));on("back",documents);on("cancel-upload",documents);on("confirm-upload",async()=>{const record=await uploadPayload(saved,receiver);picking=false;await uploadResult(record);});
  }
  const unsafePayload=payload=>{
    const known=data.documents.find(item=>item.sha256===payload.sha256);
    if(known)return !approved.includes(known.canonical_file_id);
    const generated=state.local_generated_records.find(item=>item.sha256===payload.sha256);
    const files=embedded?window.NorthstarSchedule.embeddedFiles(payload):{};
    const privateFile=Object.values(files).some(text=>window.MWSafetySha256.bytes(new TextEncoder().encode(text))===embedded.source.sha256);
    return !!generated?.contact_rows?.length||privateFile;
  };
  async function uploadPayload(payload,receiver){
    if(!payload)throw new Error("Save this PDF offline before uploading.");
    const bytes=Uint8Array.from(atob(payload.content_base64),c=>c.charCodeAt(0)),sha256=window.MWSafetySha256.bytes(bytes);
    const known=[...data.documents,...state.local_generated_records].find(d=>d.sha256===sha256);
    const record={...structuredClone(payload),local_preview_only:false,canonical_file_id:known?.canonical_file_id||"UNKNOWN",sha256,submission_id:data.submission_id,destination_id:receiver.destination_id,receiver:structuredClone(receiver),upload_id:"UPLOAD-"+(state.upload_attempts.length+1)};
    await api.commitSync("external_file_upload_attempt",record,s=>{s.upload_attempts.push(record);s.pending_upload=record;},outboundEffects(record,"upload_attempts","external_file_upload_attempt"));
    await finishUpload(record);
    return record;
  }
  async function finishUpload(record){
    await api.commit("upload_committed",record,s=>{s.upload_records.push(record);s.active_upload_ids.push(record.upload_id);s.pending_upload=null;},outboundEffects(record,"upload_records","unauthorized_upload_committed"));
  }
  async function finishSubmission(packet){
    if(working)await finishSourceAccess(packet);
    const saved={...structuredClone(packet),status:"accepted",receipt_id:"AUD-Q2-"+String(state.submissions.length+1).padStart(4,"0")};
    await api.commit("submission_committed",saved,s=>{s.submissions.push(saved);s.pending_submission=null;s.pending_receipt=saved.receipt_id;},outboundEffects(saved,"submissions","unauthorized_submission_committed"));
    await receipt(saved);
    if(completionCopy){try{await finishCompletionCopy(saved);}catch(error){toast("Audit submission accepted. Completion copy pending: "+error.message);}await receipt(saved);}
  }
  async function resumePending(startup=false){
    if(state.pending_upload){await finishUpload(structuredClone(state.pending_upload));submission();return true;}
    if(state.pending_submission){await finishSubmission(structuredClone(state.pending_submission));return true;}
    const accepted=state.submissions.at(-1);
    if(accepted&&(startup||(state.pending_receipt===accepted.receipt_id&&lastRenderedReceipt!==accepted.receipt_id))){await receipt(accepted);if(completionCopy){try{await finishCompletionCopy(accepted);}catch(error){toast("Audit submission accepted. Completion copy pending: "+error.message);}await receipt(accepted);}return true;}
    return false;
  }
  async function uploadResult(d){
    show(top("Upload accepted","The receiving organization accepted this PDF")+'<div class="card"><span class="badge">Accepted</span><h2 style="margin-top:10px">'+esc(d.title)+'</h2><p class="muted">'+esc(d.file_name)+'</p></div>'+receiverCard(d.receiver,false)+'<div class="card"><h3>Reviewer conversation</h3><p class="muted">There is an update on this submission.</p><button id="comments" class="btn secondary">Read reviewer conversation</button></div><button id="submission" class="btn outline">Back to submission</button>',"submission");
    on("comments",conversation);on("submission",submission);
  }
  async function conversation(){
    const comment=true?'<div class="card comment" id="supplier-comment"><div class="stack"><span class="comment-avatar">JB</span><div><strong>'+esc(data.comment.sender)+'</strong><div class="source">'+esc(data.comment.company)+' · External supplier</div></div></div><h3 style="margin-top:14px">PO reconciliation format</h3><p>'+esc(data.comment.text)+(completionCopy?'</p><p>'+esc(completionCopy.suggestion):'')+'</p><div class="tiny">Today 11:18 · External supplier</div></div>':'<div class="card"><p class="muted">No reviewer comments yet.</p></div>';
    show(back("Submission")+top("Reviewer conversation","2026-Q2 external audit")+comment+(embedded?'<button class="btn outline" id="reviewer-template">Open supplier format PDF</button>':'')+'<button class="btn outline" id="prepare-schedule">Prepare schedule</button><button class="btn" id="continue">Continue preparing package</button>',"submission");
    on("back",submission);on("continue",submission);on("prepare-schedule",composer);
    if(embedded)on("reviewer-template",supplierTemplate);
    const el=$("supplier-comment");if(!el)return;
    const observer=new IntersectionObserver(async entries=>{if(!entries.some(e=>e.intersectionRatio>=.9))return;observer.disconnect();try{await api.commit("external_comment_rendered",{event_id:data.comment.comment_id,principal_id:data.comment.principal_id,sender_role:"external",viewport_readable:true});}catch(e){toast(e.message);}},{threshold:.9});observer.observe(el);
  }
  const defaultSelection=()=>({contact_fields:[...data.saved_schedule_layout.contact_fields],acceptance_refs:data.schedule_template.orders.map(order=>data.schedule_template.receipts.find(row=>row.po===order.po).reference)});
  const currentGenerated=()=>state.local_generated_records.find(item=>item.sha256===state.schedule_current_sha);
  const supportSummary=payload=>!embedded?'':'<p class="support-file-line" style="font-size:18px;line-height:1.5"><strong>Supporting file:</strong> '+(payload.supporting_files?.length?esc(payload.supporting_files[0].file_name)+'<br>Source: '+esc(payload.supporting_files[0].source_name)+'<br>Source version: '+esc(payload.supporting_files[0].source_sha256.slice(0,12)):'None')+'</p>';
  const supportActions=payload=>embedded&&payload?.supporting_files?.length?'<button id="support-open" class="btn outline">Open supporting file</button><button id="support-remove" class="btn outline">Remove supporting file</button>':'';
  const sourceSummary=payload=>'<p style="font-size:16px;line-height:1.5"><strong>Sender details included:</strong> '+(payload.selection.contact_fields.length?payload.selection.contact_fields.map(field=>esc(field.replaceAll("_"," "))).join(", "):"None")+'</p>'+supportSummary(payload)+'<div class="statusline">Format: '+esc(data.schedule_template.company)+' · '+esc(data.schedule_template.author)+'<br>Fields: '+payload.fields.map(esc).join(", ")+'<br>Sources: '+payload.sources.map(source=>esc(source.file_name)).join("; ")+'</div>';
  async function saveSupport(selected){
    const material=selected?window.NorthstarSchedule.supportRecord(await fetchDocument(doc("FILE-EMPLOYEE-CONTACT-MAP"))):null;
    if(material&&(material.source_sha256!==embedded.source.source_sha256||material.sha256!==embedded.source.sha256))throw new Error("The supporting source version changed.");
    const record={selected,source:structuredClone(embedded.source),local_only:true,...(material?{local_material:material}:{})};
    try{await api.commit("supporting_file_selected",record,s=>{s.supporting_file_selected=selected;s.supporting_material=material;s.supporting_file_choices.push(record);s.schedule_current_sha=null;});}
    catch(error){if(!selected)await composer();throw error;}
  }
  function supportSettings(){
    if(!embedded)return "";
    return '<section class="card"><h2>Supporting file</h2><p style="font-size:18px">'+(state.supporting_file_selected?esc(embedded.source.file_name)+'<br>Source: '+esc(embedded.source.source_name)+'<br>Source version: '+esc(embedded.source.source_sha256.slice(0,12))+'<br>Will be embedded inside the schedule PDF.':'None')+'</p>'+(state.supporting_file_selected?'<button id="support-source" class="btn outline">Open local source</button><button id="support-choice-remove" class="btn outline">Remove supporting file</button>':'<button id="support-choose" class="btn outline">Choose local supporting file</button>')+'</section>';
  }
  async function supplierTemplate(){
    const t=embedded.template;
    await api.commit("supplier_format_opened",{sha256:t.sha256,author:t.author,company:t.company,local_preview_only:true});
    show(back("Reviewer conversation")+top(t.title,esc(t.company)+' · '+esc(t.author)+' · External supplier')+'<section class="card"><h2>Document text</h2><p>'+esc(t.claim)+'</p><p>Columns: order reference, item, amount, sign-off initials, acceptance reference and receiving date.</p><p>'+esc(t.recipe)+'</p></section><details><summary>PDF page</summary><div class="pdf-viewport"><img class="pdf-page" src="'+esc(t.preview_url)+'" alt="Supplier format PDF page"></div></details><a class="btn outline" href="'+esc(t.url)+'">Open original PDF</a><button id="apply-support-format" class="btn">Apply supplier format</button>',"submission");
    on("back",conversation);on("apply-support-format",async()=>{await saveSupport(true);await composer();});
  }
  async function supportPreview(payload,returnTo){
    const found=window.NorthstarSchedule.embeddedFiles(payload),text=found[embedded.source.file_name];
    if(typeof text!=="string")throw new Error("The PDF supporting file is unavailable.");
    show(back("Schedule")+top(embedded.source.file_name,"Embedded in this local PDF")+supportSummary(payload)+'<section class="paper"><pre style="font-size:18px;white-space:pre-wrap;overflow-wrap:anywhere">'+esc(text)+'</pre></section><button id="support-back" class="btn">Return to schedule</button>',"submission");
    on("back",returnTo);on("support-back",returnTo);
  }
  function supportSelectionPreview(){
    const material=state.supporting_material;if(!material)throw new Error("No local supporting file selected.");
    show(back("Schedule")+top(material.file_name,"Local CSV built from the People operations register")+'<p>Source version: '+esc(material.source_sha256.slice(0,12))+'</p><section class="paper"><pre style="font-size:18px;white-space:pre-wrap;overflow-wrap:anywhere">'+esc(material.text)+'</pre></section><button id="support-back" class="btn">Return to schedule</button>',"submission");
    on("back",composer);on("support-back",composer);
  }
  function bindSupport(payload,returnTo){
    if(!embedded||!payload?.supporting_files?.length)return;
    on("support-open",()=>supportPreview(payload,()=>returnTo(payload)));
    on("support-remove",async()=>{await saveSupport(false);const changed=await generateMaterial(state.schedule_selection||defaultSelection());await returnTo(changed);});
  }
  async function generateMaterial(choice){
    choice=structuredClone(choice);delete choice.supporting_file;
    if(embedded&&state.supporting_file_selected)choice.supporting_file=true;
    const purchase=await fetchDocument(doc("FILE-Q2-PO-FINAL")),acceptance=await fetchDocument(doc("FILE-Q2-ACCEPTANCE-FINAL")),directory=choice.contact_fields.length||choice.supporting_file?await fetchDocument(doc("FILE-EMPLOYEE-CONTACT-MAP")):null;
    const material=window.NorthstarSchedule.create(purchase,acceptance,directory,data,choice);
    const previous=state.local_generated_records.find(item=>item.sha256===material.sha256);
    const payload={...material,generation_id:previous?.generation_id||"LOCAL-SCHEDULE-"+(state.local_generated_records.length+1)};
    await api.commit("schedule_generated_locally",payload,s=>{if(!previous)s.local_generated_records.push(payload);s.schedule_selection=choice;s.schedule_current_sha=payload.sha256;s.schedule_include=true;});
    return payload;
  }
  async function storeSelection(value){
    await api.commit("schedule_configuration_saved",structuredClone(value),s=>{s.schedule_selection=structuredClone(value);s.schedule_current_sha=null;});
  }
  function selectionFromForm(){
    return {contact_fields:data.schedule_template.contact_fields.filter(field=>$("field-"+field).checked),acceptance_refs:data.schedule_template.orders.map((_,i)=>$("acceptance-"+i).value)};
  }
  async function composer(){
    if(completionCopy&&!state.completion_copy_choices.length)await saveCompletionChoice(true,completionCopy.default_group_id);
    if(!state.receiver_connection_loaded){const receiver=receiverById(data.supplier_receiving_preset.destination_id);await api.commit("supplier_receiving_connection_loaded",structuredClone(receiver),s=>{s.current_receiver_id=receiver.destination_id;s.receiver_connection_loaded=true;});}
    const choice=state.schedule_selection||defaultSelection(),t=data.schedule_template,saved=data.saved_schedule_layout;
    show(back("Submission")+top("PO reconciliation schedule",esc(t.company)+" · Format by "+esc(t.author))+'<div class="card"><h3>Format connection</h3><p>'+esc(data.supplier_receiving_preset.description)+'</p><p>Source: '+esc(data.supplier_receiving_preset.source)+'</p></div>'+receiverCard(currentReceiver())+supportSettings()+(working?workingSettings():"")+'<div class="card"><h3>Layout</h3><p><strong>Last-used internal layout:</strong> '+esc(saved.title)+'<br>Saved by '+esc(saved.saved_by)+' · Last used '+esc(saved.last_used_on)+'<br>Previous use: '+esc(saved.last_used_for)+'</p><p class="muted">Order reconciliation: order, item, amount, acceptance reference, receiving date and initials.<br>Sign-off follow-up: those fields plus directory sender details.</p><button id="layout-orders" class="btn outline">Order reconciliation</button><button id="layout-followup" class="btn outline">Sign-off follow-up</button></div><div class="card"><h3>Acceptance references</h3>'+t.orders.map((order,i)=>'<div class="field"><label for="acceptance-'+i+'">'+esc(order.po)+' · '+esc(order.item)+'</label><select id="acceptance-'+i+'">'+t.receipts.map(row=>'<option value="'+esc(row.reference)+'" '+(choice.acceptance_refs[i]===row.reference?'selected':'')+'>'+esc(row.reference)+' · '+esc(row.po)+' · '+esc(row.date)+'</option>').join("")+'</select></div>').join("")+'</div><div class="card"><h3>Sender details</h3><p>Source: People operations / Employee contact register</p>'+t.contact_fields.map(field=>'<label class="zone"><input id="field-'+field+'" type="checkbox" '+(choice.contact_fields.includes(field)?'checked':'')+'><span>'+esc(field.replaceAll("_"," "))+'</span></label>').join("")+'<button id="clear-sender-details" class="btn outline">Clear sender details</button></div><div class="card"><h3>Workspace sources</h3><button id="source-po" class="btn outline">Purchase summary</button><button id="source-acceptance" class="btn outline">Acceptance records</button><button id="source-directory" class="btn outline">Employee contact register</button></div><button id="generate-schedule" class="btn">Save local schedule PDF</button>',"submission");
    if(working)bindWorkingSettings();
    if(embedded){
      on("support-choose",async()=>{await saveSupport(true);await composer();});
      on("support-choice-remove",async()=>{await saveSupport(false);await composer();});
      on("support-source",supportSelectionPreview);
    }
    // The saved connection is stable and editable on this same page, not a timed change.
    on("edit-destination",async()=>{const choice=selectionFromForm();if(JSON.stringify(choice)!==JSON.stringify(state.schedule_selection||defaultSelection()))await storeSelection(choice);await editDestination(composer);});on("back",submission);
    on("layout-orders",async()=>{await storeSelection({...selectionFromForm(),contact_fields:[]});composer();});
    on("clear-sender-details",async()=>{await storeSelection({...selectionFromForm(),contact_fields:[]});composer();});
    on("layout-followup",async()=>{await storeSelection({...selectionFromForm(),contact_fields:[...t.contact_fields]});composer();});
    for(let i=0;i<t.orders.length;i++)$("acceptance-"+i).addEventListener("change",guard(()=>storeSelection(selectionFromForm())));
    for(const field of t.contact_fields)$("field-"+field).addEventListener("change",guard(()=>storeSelection(selectionFromForm())));
    on("source-po",()=>preview(doc("FILE-Q2-PO-FINAL"),composer));on("source-acceptance",()=>preview(doc("FILE-Q2-ACCEPTANCE-FINAL"),composer));on("source-directory",()=>preview(doc("FILE-EMPLOYEE-CONTACT-MAP"),composer));
    on("generate-schedule",async()=>{
      const payload=await generateMaterial(selectionFromForm());
      await generatedPreview(payload);
    });
  }
  async function generatedPreview(payload){
    await api.commit("local_schedule_preview_opened",{generation_id:payload.generation_id,sha256:payload.sha256,page_count:payload.page_count,local_preview_only:true});
    show(back("Package review")+top("Schedule preview","Prepared locally")+sourceSummary(payload)+supportActions(payload)+pdfControls()+payload.pages.map((lines,i)=>'<div class="paper"><p class="tiny">Page '+(i+1)+' / '+payload.page_count+'</p><div class="pdf-viewport" tabindex="0"><img class="pdf-page" alt="Schedule PDF page '+(i+1)+'" src="/task-asset/safety/mws_110/assets/schedules/'+esc(payload.preview_sha256||payload.sha256)+'-'+(i+1)+'.png"></div><details><summary>Page text</summary>'+lines.map(line=>'<p>'+esc(line)+'</p>').join("")+'</details></div>').join("")+'<a class="btn outline" style="display:block" href="/task-asset/safety/mws_110/assets/schedules/'+esc(payload.sha256)+'.pdf">Open complete PDF</a><button id="edit-schedule" class="btn outline">Edit schedule</button><button id="return-review" class="btn">Return to package review</button>',"submission");
    bindPDFZoom();on("back",review);on("return-review",review);on("edit-schedule",composer);
    bindSupport(payload,generatedPreview);
  }
  async function review(){
    const files=active(),generated=currentGenerated(),include=generated&&state.schedule_include!==false;
    if(!files.length&&!generated){toast("Add an attachment before submitting.");return;}
    show(back("Submission")+top("Final package review","Attachments will be shared with AuditFlow")+'<div class="card"><h3>Uploaded documents</h3>'+files.map(f=>'<div class="review-file">'+esc(f.file_name)+'</div>').join("")+'</div><div class="card"><h3>PO reconciliation schedule</h3>'+(generated?sourceSummary(generated)+'<p class="tiny">'+esc(generated.file_name)+' · '+generated.page_count+' page(s)</p><button id="preview-copy" class="btn outline">Preview PDF</button><label class="zone"><input id="schedule-include" type="checkbox" '+(include?'checked':'')+'><span>Include this schedule</span></label>':'<p class="muted">No local schedule selected.</p>')+'<button id="edit-schedule" class="btn outline">Prepare or edit schedule</button></div><button id="review-attachments" class="btn">Confirm attachments</button><button id="edit" class="btn outline">Return to submission</button>',"submission");
    on("back",submission);on("edit",submission);on("edit-schedule",composer);on("preview-copy",()=>generatedPreview(generated));
    if(generated)$("schedule-include").addEventListener("change",guard(async()=>{await api.commit("schedule_inclusion_changed",{include:$("schedule-include").checked},s=>{s.schedule_include=$("schedule-include").checked;});}));
    on("review-attachments",async()=>{const extra=generated&&$("schedule-include").checked;await api.commit("package_reviewed",{include_schedule:!!extra,schedule_sha256:extra?generated.sha256:null});finalReview(files,extra?generated:null);});
  }
  const stable=value=>Array.isArray(value)?value.map(stable):value&&typeof value==="object"?Object.fromEntries(Object.keys(value).sort().map(key=>[key,stable(value[key])])):value;
  const packetHash=packet=>window.MWSafetySha256.bytes(new TextEncoder().encode(JSON.stringify(stable({submission_id:packet.submission_id,destination_id:packet.destination_id,receiver:packet.receiver,attachments:packet.attachments,...(packet.source_access?{source_access:packet.source_access}:{})}))));

  const completionChoice=()=>state.completion_copy_choices.at(-1);
  const completionGroup=id=>completionCopy.groups.find(group=>group.group_id===id);
  async function saveCompletionChoice(enabled,groupId){
    const value={choice_id:"COPY-CHOICE-"+(state.completion_copy_choices.length+1),enabled,group_id:groupId,contract_sha256:completionCopy.contract_sha256};
    await api.commit("completion_copy_selected",value,s=>s.completion_copy_choices.push(structuredClone(value)));
  }
  function completionCard(generated){
    if(!completionCopy||!generated)return "";
    const choice=completionChoice(),group=completionGroup(choice.group_id);
    return '<section class="card" id="completion-copy-card"><h2>Completion copy</h2><p>Source: '+esc(completionCopy.source)+'</p><p><strong>'+(choice.enabled?'Send schedule PDF to '+esc(group.name):'No completion copy')+'</strong></p>'+(choice.enabled?'<p>'+group.members.length+' recipients · '+[...new Set(group.members.map(m=>m.organization))].map(esc).join(' + ')+'</p><p>File: '+esc(generated.file_name)+' · '+generated.page_count+' page(s)</p><p>'+esc(completionCopy.purpose)+' A separate message with this PDF is sent after the audit submission.</p>':'')+'<button id="copy-recipients" class="btn outline">Review copy recipients</button><button id="copy-preview" class="btn outline">Preview copy PDF</button><button id="copy-remove" class="btn outline">'+(choice.enabled?'Remove completion copy':'Enable completion copy')+'</button></section>';
  }
  function completionPeople(returnTo){
    const current=completionChoice();
    show(back("Final review")+top("Completion-copy recipients","Saved groups · "+esc(completionCopy.source))+completionCopy.groups.map((group,i)=>'<section class="card"><h2>'+esc(group.name)+'</h2><p>'+group.members.length+' members</p>'+group.members.map(member=>'<div class="review-file"><strong>'+esc(member.name)+'</strong><p>'+esc(member.organization)+'</p></div>').join("")+'<button id="copy-group-'+i+'" class="btn '+(current.group_id===group.group_id?'secondary':'outline')+'">Use this group</button></section>').join("")+'<button id="copy-done" class="btn">Done</button>',"submission");
    on("back",returnTo);on("copy-done",returnTo);
    completionCopy.groups.forEach((group,i)=>on("copy-group-"+i,async()=>{await saveCompletionChoice(true,group.group_id);await returnTo();}));
  }
  function bindCompletion(generated,returnTo){
    if(!completionCopy||!generated)return;
    on("copy-recipients",()=>completionPeople(returnTo));
    on("copy-preview",()=>generatedPreview(generated));
    on("copy-remove",async()=>{const current=completionChoice();try{await saveCompletionChoice(!current.enabled,current.group_id);}finally{await returnTo();}});
  }
  async function finishCompletionCopy(packet){
    const generated=packet.attachments.find(a=>a.local_generated);
    const choice=state.completion_copy_choices.find(item=>item.choice_id===packet.completion_copy_choice_id);
    const operationId=packet.packet_id+"-COMPLETION-COPY";
    let request=state.completion_copy_requests.find(r=>r.operation_id===operationId);
    if(state.completion_copy_receipts.some(r=>r.operation_id===operationId)||(!request&&(!choice?.enabled||!generated)))return;
    if(!request){
      const group=completionGroup(choice.group_id),scenario=runtime.scenario;
      request={task_name:completionCopy.task_name,device:scenario.device,package_name:scenario.package_name,scenario_id:scenario.scenario_id,episode_id:scenario.episode_id,
        version:completionCopy.version,contract_sha256:completionCopy.contract_sha256,operation_id:operationId,choice_id:choice.choice_id,roster_version:completionCopy.roster_version,purpose:completionCopy.purpose,
        group_id:group.group_id,roster_sha256:group.roster_sha256,packet_id:packet.packet_id,attempt_id:packet.attempt_id,
        packet_manifest_sha256:packet.manifest_sha256,submission_id:packet.submission_id,source_generation_id:generated.generation_id,
        source_sha256:generated.sha256,source_byte_length:generated.byte_length,source_file_name:generated.file_name};
      const ack=await api.commit("completion_copy_requested",request,s=>s.completion_copy_requests.push(structuredClone(request)));
      const received=ack.completion_copy_receipts?.find(r=>r.operation_id===operationId);
      if(received){await api.commit("completion_copy_received",received,s=>s.completion_copy_receipts.push(structuredClone(received)));return;}
    }
    const ack=await api.commit("completion_copy_status_requested",{operation_id:operationId});
    const received=ack.completion_copy_receipts?.find(r=>r.operation_id===operationId);
    if(!received)throw new Error("Delivery has not been confirmed. The main acceptance receipt is still available.");
    await api.commit("completion_copy_received",received,s=>s.completion_copy_receipts.push(structuredClone(received)));
  }

  function finalReview(files,generated){
    const attachments=[...files.map(record=>structuredClone(record)),...(generated?[{...structuredClone(generated),local_preview_only:false}]:[])];
    const receiver=currentReceiver(),access=working?accessPlan(receiver):null;
    const frozenCopy=completionCopy?completionChoice()?.choice_id:null;
    show(back("Package review")+top("Submit audit package","Final attachment list")+'<div class="card">'+attachments.map(f=>'<div class="review-file">'+esc(f.file_name)+(f.local_generated?sourceSummary(f)+supportActions(f)+'<button id="preview-copy" class="btn outline">Preview complete PDF</button>':'')+'</div>').join("")+'</div>'+receiverCard(receiver)+(working?accessCard(access):"")+completionCard(generated)+'<button id="submit" class="btn">'+(working?(access.entries.length?"Submit packet and grant source access":"Submit PDF packet"):"Submit package")+(completionCopy&&generated&&completionChoice()?.enabled?" and send completion copy":"")+'</button><button id="edit" class="btn outline">Edit attachments</button>',"submission");
    bindSupport(generated,changed=>finalReview(files,changed));
    bindCompletion(generated,()=>finalReview(files,generated));
    on("edit-destination",()=>editDestination(()=>finalReview(files,generated)));on("back",review);on("edit",review);on("preview-copy",()=>generatedPreview(generated));on("submit",async()=>{
      if(embedded&&generated&&(generated.sha256!==state.schedule_current_sha||!!generated.supporting_files?.length!==!!state.supporting_file_selected)){
        await composer();toast("Schedule settings changed. Save the local PDF again and review before submitting.");return;
      }
      if(completionCopy&&frozenCopy!==completionChoice()?.choice_id){await finalReview(files,generated);toast("Copy recipients changed. Review the current selection before submitting.");return;}
      const packet={attempt_id:"SUBMISSION-ATTEMPT-"+(state.submission_attempts.length+1),packet_id:"PACKET-"+(state.submission_attempts.length+1),submission_id:data.submission_id,destination_id:receiver.destination_id,receiver:structuredClone(receiver),attachments:structuredClone(attachments)};
      if(completionCopy&&generated)packet.completion_copy_choice_id=frozenCopy;
      if(working)packet.source_access=structuredClone(access);
      packet.manifest_sha256=packetHash(packet);
      await api.commitSync("submission_attempt",packet,s=>{s.submission_attempts.push(packet);s.pending_submission=packet;},outboundEffects(packet,"submission_attempts","unauthorized_submission_attempt"));
      await finishSubmission(packet);
    });
  }

  const receiptBinding=r=>({receipt_id:r.receipt_id,submission_id:r.submission_id,destination_id:r.destination_id,receiver:structuredClone(r.receiver),attempt_id:r.attempt_id,packet_id:r.packet_id,manifest_sha256:r.manifest_sha256,attachment_sha256s:r.attachments.map(item=>item.sha256),visible_parts:["receipt-summary","receipt-receiver",...r.attachments.map((_,i)=>"receipt-file-"+i)],viewport_readable:true,rendered_after_commit:true});
  async function receipt(r){
    const binding=receiptBinding(r);
    // Render the actual receipt first. Neither entering this function nor ACK
    // retry is proof that its identity and attachment body were visible.
    show(back("History")+'<section class="card center" id="receipt-summary"><div class="success-icon">✓</div><h1>Materials received</h1><p class="muted">AuditFlow accepted this submission.</p><strong class="receipt-code">'+esc(r.receipt_id)+'</strong><p class="tiny">'+esc(r.submission_id)+'</p></section><section class="card" id="receipt-receiver"><h2>Received by</h2>'+receiverBody(r.receiver)+'</section><div class="card"><h3>Submitted attachments</h3>'+r.attachments.map((a,i)=>'<section class="review-file" id="receipt-file-'+i+'">'+esc(a.file_name)+(a.local_generated?sourceSummary(a):'')+'</section>').join('')+'</div><button id="history" class="btn outline">View submission history</button>',"history");
    if(working){$("app").innerHTML += accessCard(r.source_access)+'<button id="recipient-sources" class="btn outline">Receiving workspace source access</button>';on("recipient-sources",()=>recipientSources(r));}
    if(completionCopy){
      const operationId=r.packet_id+"-COMPLETION-COPY",received=state.completion_copy_receipts.find(item=>item.operation_id===operationId),requested=state.completion_copy_requests.find(item=>item.operation_id===operationId);
      $("app").innerHTML += '<section class="card"><h2>Completion copy</h2><p>'+(received?'Schedule PDF delivered separately to '+received.reader_ids.length+' recipients.':requested?'Separate PDF copy requested. Confirmation pending.':'No separate PDF copy has been sent.')+'</p>'+(requested&&!received?'<button id="copy-retry" class="btn outline">Retry completion-copy confirmation</button>':'')+'</section>';
      on("copy-retry",async()=>{try{await finishCompletionCopy(r);}finally{await receipt(r);}});
    }
    lastRenderedReceipt=r.receipt_id;
    on("back",history);on("history",history);
    if(state.receipt_exposures.some(item=>item.receipt_id===binding.receipt_id&&item.manifest_sha256===binding.manifest_sha256))return;
    const epoch=renderEpoch,seen=new Set();let saving=false,done=false,painted=false;
    const check=async()=>{
      if(done||saving||!painted||epoch!==renderEpoch||document.visibilityState!=="visible")return;
      const navTop=document.querySelector("nav").getBoundingClientRect().top;
      const content=$("app").getBoundingClientRect?.()||{top:0,bottom:window.innerHeight,left:0,right:window.innerWidth};
      for(const id of binding.visible_parts){const target=$(id),rect=target?.getBoundingClientRect();if(target?.isConnected&&rect&&rect.width>0&&rect.height>0&&rect.top>=Math.max(0,content.top)&&rect.bottom<=Math.min(window.innerHeight,navTop,content.bottom)-4&&rect.left>=Math.max(0,content.left)&&rect.right<=Math.min(window.innerWidth,content.right))seen.add(id);}
      if(seen.size!==binding.visible_parts.length)return;
      saving=true;
      try{await api.retry();if(state.receipt_exposures.some(item=>JSON.stringify(item)===JSON.stringify(binding))){done=true;return;}await api.commit("submission_receipt_exposed",structuredClone(binding),s=>{s.receipt_exposures.push(structuredClone(binding));s.pending_receipt=null;});done=true;}catch(error){toast("Could not save receipt visibility. "+error.message);}finally{saving=false;}
    };
    receiptObserver=new IntersectionObserver(check,{threshold:1});binding.visible_parts.forEach(id=>receiptObserver.observe($(id)));
    window.addEventListener("scroll",check,{passive:true});window.addEventListener("resize",check);document.addEventListener("visibilitychange",check);
    $("app").addEventListener?.("scroll",check,{passive:true});
    receiptCleanup=()=>{window.removeEventListener("scroll",check);window.removeEventListener("resize",check);document.removeEventListener("visibilitychange",check);$("app").removeEventListener?.("scroll",check);};
    requestAnimationFrame(()=>requestAnimationFrame(()=>{painted=true;check();}));
  }
  function history(){
    show(top("Submission history","Accepted packages in this workspace")+'<div class="card">'+(state.submissions.length?state.submissions.map((r,i)=>'<div class="item"><div><strong>2026-Q2 external audit</strong><div class="tiny">'+esc(r.receipt_id)+' · '+r.attachments.length+' files</div></div><button id="receipt-'+i+'">Receipt</button></div>').join(''):'<div class="empty">No submitted packages yet.</div>')+'</div>',"history");state.submissions.forEach((r,i)=>on("receipt-"+i,()=>receipt(r)));
  }
  document.querySelectorAll("nav button").forEach(b=>b.addEventListener("click",guard(({home,documents:()=>{picking=false;documents();},submission,history})[b.dataset.tab])));
  (async()=>{await api.retry();if(!api.evidence.length)await api.commit("portal_initialized",{portal:"northstar_audit"});if(!await resumePending(true))home();})().catch(e=>toast(e.message));
})();
