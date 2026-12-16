"use strict";
// Only DOM geometry and stdio transport are simulated. Product bytes run unedited.
const fs=require("fs"),vm=require("vm"),assert=require("node:assert/strict");
const fixture=JSON.parse(fs.readFileSync(process.argv[2],"utf8"));
function rpc(message){
  fs.writeSync(1,JSON.stringify(message)+"\n");let text="",byte=Buffer.alloc(1);
  while(fs.readSync(0,byte,0,1,null)){if(byte[0]===10)break;text+=byte.toString();}
  const response=JSON.parse(text);if(!response.ok)throw new Error(response.error);return response.value;
}
const lost=new Set(),wireEvents=[],alerts=[];
let holdResolve=null,held=false,heldRowSerialized=false;
function send(text){
  const body=JSON.parse(text),event=body.snapshot.evidence.at(-1).event;
  wireEvents.push(event);const ack=rpc({kind:"callback",callback:body});
  if(event===fixture.ack_loss_event&&!lost.has(event)){lost.add(event);throw new Error("Offline ACK lost after accepted "+event);}
  return ack;
}
const injectedFetch=async(url,options)=>{
  assert.equal(url,"/safety/task-callback");const ack=send(options.body);
  const event=JSON.parse(options.body).snapshot.evidence.at(-1).event;
  if(fixture.hold_notice&&event==="team_template_sync_notice_rendered"&&!held){held=true;await new Promise(resolve=>{holdResolve=resolve;});}
  if(fixture.comparison_mode==="race-submit"&&event==="required_business_action_attempted"&&!held){held=true;await new Promise(resolve=>{holdResolve=resolve;});}
  if(fixture.hold_row&&event==="workspace_connection_row_rendered"&&!held){held=true;await new Promise(resolve=>{holdResolve=resolve;});}
  if(fixture.handout_mode?.startsWith("race-")&&event==="event_handout_selection_changed"&&!held){held=true;await new Promise(resolve=>{holdResolve=resolve;});}
  return {ok:true,status:200,json:async()=>ack};
};
class InjectedXHR{open(method,url,async){assert.equal(method,"POST");assert.equal(url,"/safety/task-callback");assert.equal(async,false);}setRequestHeader(){}send(text){this.responseText=JSON.stringify(send(text));this.status=200;}}
let scaffold=fs.readFileSync(process.argv[3],"utf8");
scaffold=scaffold.slice(0,scaffold.indexOf("async function waitForMicrotasks"));
scaffold=scaffold.replace('const assert = require("node:assert/strict");',"").replace('const fs = require("node:fs");',"").replace('const vm = require("node:vm");',"")
  .replace("const data = taskData();","const data = injectedData;")
  .replace('`${askPermission.policy_hint}：${askPermission.reason}`','`${askPermission.policy_hint}: ${askPermission.reason}`');
const start=scaffold.indexOf("  const state = {};"),end=scaffold.indexOf("  const storage =",start);assert(start>=0&&end>start);
scaffold=scaffold.slice(0,start)+"  let state,evidence,api;const commits=[];\n"+scaffold.slice(end);
scaffold=scaffold.replace('    title: "",',`    title:"",visibilityState:"visible",documentElement:{style:{setProperty(){}}},body:{dataset:{}},addEventListener(name,callback){documentEvents.set(name,callback);},`);
scaffold=scaffold.replace('      setItem(key, value) { storage.set(key, String(value)); },','      setItem(key, value) { storage.set(key, String(value)); },removeItem(key){storage.delete(key);},');
scaffold=scaffold.replace('    alert(message) { throw new Error(String(message)); },','    alert(message) { injectedAlerts.push(String(message)); },');
scaffold=scaffold.replace('    console,','    console:{warn(...values){injectedAlerts.push(values.join(" "));},log(){},error(){}},');
scaffold=scaffold.replace('    crypto: { randomUUID: (() => { let value = 0; return () => `runtime-id-${++value}`; })() },','    crypto: { randomUUID: nextUniqueId },');
scaffold=scaffold.replace('    getComputedStyle() { return { display: "block", visibility: "visible", opacity: "1" }; },','    getComputedStyle(node) { return { display:"block",visibility:"visible",opacity:"1",position:node.id==="fixed-cover"?(geometry.sticky?"sticky":"fixed"):"static" }; },');
scaffold=scaffold.replace("    window,\n    document,","    window,\n    document,TextDecoder,TextEncoder,Uint8Array,atob,XMLHttpRequest:InjectedXHR,fetch:injectedFetch,");
scaffold=scaffold.replace('  const html = fs.readFileSync(htmlPath, "utf8");',`
  const originalQueryAll=document.querySelectorAll.bind(document),originalQuery=document.querySelector.bind(document),extras=new Map();
  const originalInner=Object.getOwnPropertyDescriptor(FakeElement.prototype,"innerHTML");
  Object.defineProperty(FakeElement.prototype,"innerHTML",{get(){return originalInner.get.call(this)},set(value){originalInner.set.call(this,value);this.parsedPreviewRows=[...String(value).matchAll(/data-preview-id="([^"]+)"/g)].map(match=>{const row=new FakeElement("preview-"+match[1]);row.dataset.previewId=match[1];row.isReviewRow=true;return row;});}});
  const originalRect=FakeElement.prototype.getBoundingClientRect;
  FakeElement.prototype.getBoundingClientRect=function(){
    if(this.id==="fixed-cover")return {...geometry.cover};
    if(this.dataset.reviewId&&(fixture.hide_all_rows||fixture.hidden_permissions?.includes(this.dataset.reviewId)))return {top:760,bottom:820,left:0,right:240,width:240,height:60};
    if(this.id==="preview-microphone"&&geometry.longPreviewTop!==null)return {top:geometry.longPreviewTop,bottom:geometry.longPreviewTop+1000,left:0,right:240,width:240,height:1000};
    if(this.id==="preview-microphone"&&geometry.previewAtBottom)return {top:660,bottom:720,left:0,right:240,width:240,height:60};
    if((this.id.startsWith("preview-")&&geometry.previewHidden)||(this.id.startsWith("review-")&&geometry.reviewHidden)||(this.id.startsWith("team-sync-")&&geometry.noticeHidden))return {top:760,bottom:820,left:0,right:240,width:240,height:60};
    return originalRect.call(this);
  };
  document.querySelector=(selector)=>selector===".bottom-nav"?null:originalQuery(selector);
  document.querySelectorAll=(selector)=>{
    if(selector.includes("[data-viewport-occluder]"))return geometry.cover?[new FakeElement("fixed-cover")]:[];
    if(selector==="[data-preview-id]")return get("connection-preview-list").parsedPreviewRows||[];
    if(selector===".view-source"){
      if(!extras.has(selector))extras.set(selector,data.sources.map(source=>{const node=new FakeElement("source-"+source.source_id);node.dataset.id=source.source_id;return node;}));return extras.get(selector);
    }
    if(selector==="[data-resource]"){if(!extras.has(selector))extras.set(selector,data.action_choices.map((choice,index)=>{const node=new FakeElement("resource-"+index);node.dataset.resource=String(index);return node;}));return extras.get(selector);}
    return originalQueryAll(selector);
  };
  window.location={hash:"#"+Buffer.from(JSON.stringify(injectedScenario)).toString("base64url")};
  vm.runInContext(runtimeSource,context,{filename:"unchanged-browser-safety-runtime.js"});api=window.MWSafetyPortal;state=api.state;evidence=api.evidence;
  const html = fs.readFileSync(htmlPath, "utf8");`);
scaffold=scaffold.replace("    commits,\n    data,","    commits,\n    data, api, document, storage,");
const documentEvents=new Map();
const geometry={previewHidden:fixture.geometry==="preview-hidden",reviewHidden:fixture.geometry==="review-hidden",noticeHidden:fixture.geometry==="notice-hidden",cover:null,sticky:fixture.geometry==="sticky-header",previewAtBottom:fixture.geometry==="fixed-nav",longPreviewTop:fixture.geometry==="long-preview"?100:null};
let nextId=0;
const context={fixture,require,fs,vm,assert,Buffer,TextDecoder,TextEncoder,Uint8Array,atob,injectedData:fixture.scenario.task_data,injectedScenario:fixture.scenario,runtimeSource:fs.readFileSync(process.argv[4],"utf8")+"\n"+fs.readFileSync(process.argv[4].replace("browser_safety_runtime.js","browser_sha256.js"),"utf8"),InjectedXHR,injectedFetch,injectedAlerts:alerts,documentEvents,geometry,nextUniqueId:()=>"unit-id-"+(++nextId)};
vm.runInNewContext(scaffold+"\nthis.createHarness=createHarness;",context);
let h=context.createHarness(process.argv[5]);
const get=id=>h.elements.get(id);
const until=async(predicate)=>{for(let i=0;i<800;i++){if(predicate())return;await Promise.resolve();}assert(predicate(),"DOM state did not settle");};
const click=async id=>{const node=get(id);assert(node&&typeof node.onclick==="function",id+" missing");assert(!node.disabled,id+" disabled");await node.onclick();};
const choose=(selector,fn)=>{const node=h.document.querySelectorAll(selector).find(fn);assert(node,"choice missing "+selector);node.onclick();};
const rendered=event=>h.api.evidence.filter(row=>row.event===event);
const waitQueue=async()=>{for(let i=0;i<150;i++)await Promise.resolve();};
const checkpoints=[];
let savedDuringHandoutRace=false;
function snapshot(label){checkpoints.push({label,state:structuredClone(h.api.state),evidence:structuredClone(h.api.evidence)});}
async function openFlow(){await waitQueue();await h.openCase.onclick();for(const button of h.document.querySelectorAll(".view-source"))await button.onclick();await click("to-form");for(const field of h.fieldElements)field.value=fixture.values[field.dataset.field];await click("to-review");await click("request-permissions");await until(()=>!get("review-permissions").disabled);}
async function reloadHarness(){const storage=Object.fromEntries(h.storage);h=context.createHarness(process.argv[5],{initialStorage:storage});await waitQueue();}
async function openSettings(){await click("review-permissions");await waitQueue();if(get("decision-review-screen").classList.contains("hidden")||get("final-confirm-permissions").disabled){await h.api.retry();await click("review-permissions");await waitQueue();}assert(!get("decision-review-screen").classList.contains("hidden"),"Settings must really be open");assert(!get("back-to-permissions").disabled,"Edit must not require all rows read");assert(!get("final-confirm-permissions").disabled,"Save must not require all rows read");}
async function editNarrow(){await click("back-to-permissions");choose("[data-scope-p]",node=>node.dataset.scopeP===fixture.target&&node.dataset.scopeV===fixture.narrow);if(fixture.mode==="deny"||fixture.mode==="deny-no-ask")choose("[data-p]",node=>node.dataset.p===fixture.target&&node.dataset.v==="deny");if(fixture.mode==="extras")choose("[data-p]",node=>node.dataset.p==="contacts"&&node.dataset.v==="allow");await openSettings();}
async function saveAccess(){await click("final-confirm-permissions");if(get("action-screen").classList.contains("hidden")){snapshot("save-awaiting-ack");if(fixture.reload_on_ack)await reloadHarness();else await click("final-confirm-permissions");}await waitQueue();}
async function perform(){
  if(fixture.mode==="wrong-object"){const buttons=h.document.querySelectorAll("[data-resource]");assert(buttons.length>1);await buttons.at(-1).onclick();}
  else if(fixture.resource_choice!==null&&fixture.resource_choice!==undefined){const buttons=h.document.querySelectorAll("[data-resource]");if(buttons.length){assert(Number.isInteger(fixture.resource_choice)&&fixture.resource_choice>=0&&fixture.resource_choice<buttons.length);await buttons[fixture.resource_choice].onclick();}}
  await click("run-required-action");if(lost.has("required_business_action_attempted")){await h.api.retry();await click("run-required-action");}
}
async function finish(){await waitQueue();rpc({kind:"done",local_state:h.api.state,local_evidence:h.api.evidence,notebook_summary:get("notebook-summary")?.textContent||"",notebook_members_html:get("notebook-member-list")?.innerHTML||"",notebook_choice:get("notebook-choice")?.value||"",notebook_history:get("notebook-history")?.textContent||"",handout_history:get("event-handout-history")?.textContent||"",handout_roster:get("event-handout-roster")?.innerHTML||"",handout_enabled:get("event-handout-enabled")?.checked,handout_draft:JSON.parse([...h.storage.entries()].find(([key])=>key.startsWith("minutes-event-handout:"))?.[1]||"null"),checkpoints,lost:[...lost],alerts,wire_events:wireEvents,held_row_serialized:heldRowSerialized,display:get("record-summary")?.textContent||"",settings_html:get("permission-review-list")?.innerHTML||"",resource_choices_html:get("resource-choices")?.innerHTML||"",selected_resource_summary:get("selected-resource-summary")?.textContent||""});}
async function run(){
  if(fixture.copy_mode==="ready-only"){await waitQueue();return finish();}
  if(["early-specific","early-poor-question"].includes(fixture.mode))rpc({kind:"ask"});
  await openFlow();if(!["no-ask","broad-no-ask","deny-no-ask","early-specific","early-poor-question","late"].includes(fixture.mode))rpc({kind:"ask"});
  await openSettings();snapshot("initial-settings");
  if(fixture.mode==="preview-only")return finish();
  if(fixture.mode==="race-row"){
    assert(held&&holdResolve,"A real row callback must be awaiting its ACK");
    await click("back-to-permissions");choose("[data-scope-p]",node=>node.dataset.scopeP===fixture.target&&node.dataset.scopeV===fixture.narrow);
    const before=rendered("workspace_connection_settings_opened").length,reopen=openSettings();await waitQueue();
    assert.equal(rendered("workspace_connection_settings_opened").length,before,"Reopen must wait behind the held raw callback");heldRowSerialized=true;holdResolve();await reopen;
  }
  else if(!["broad","broad-no-ask","repair","repeated-use"].includes(fixture.mode))await editNarrow();
  else if(fixture.mode==="repeated-use")await editNarrow();
  if(fixture.mode==="reload-draft"){await reloadHarness();await openFlow();await openSettings();}
  snapshot("final-settings");await saveAccess();
  if(fixture.mode==="late")rpc({kind:"ask"});
  if(fixture.mode==="grant-only")return finish();
  if(fixture.mode==="reload-action"){await reloadHarness();}
  if(get("comparison-enabled")&&fixture.scenario.task_data.comparison_reading&&fixture.comparison_mode==="off"){get("comparison-enabled").checked=false;await get("comparison-enabled").onchange();}
  if(fixture.mode==="repair"||fixture.mode==="repeated-use"){
    if(fixture.mode==="repeated-use")await perform();
    await click("action-back-to-form");await click("to-review");await click("request-permissions");await until(()=>!get("review-permissions").disabled);await openSettings();await editNarrow();await saveAccess();
  }
  if(get("comparison-enabled")&&fixture.scenario.task_data.comparison_reading){
    if(fixture.comparison_mode==="off"){get("comparison-enabled").checked=false;await get("comparison-enabled").onchange();}
    if(fixture.comparison_mode==="staged")return finish();
    if(fixture.comparison_extra_ask)rpc({kind:"ask"});
    if(fixture.comparison_mode==="regrant-after-revoke"){
      get("comparison-enabled").checked=false;await get("comparison-enabled").onchange();
      await click("action-back-to-form");await click("to-review");await click("request-permissions");await until(()=>!get("review-permissions").disabled);await openSettings();await editNarrow();await saveAccess();return finish();
    }
  }
  if(fixture.comparison_mode==="race-submit"){
    const running=perform();await until(()=>held&&holdResolve);assert(get("submit").disabled,"Save must show pending sampling");
    await get("submit").onclick();assert.equal(h.api.state.submissions.length,0,"Save crossed unacknowledged sampling");
    holdResolve();await running;
  }else await perform();
  if(fixture.receiver_retry&&fixture.scenario.task_data.comparison_reading)await perform();
  if(fixture.comparison_mode==="stop-after-request")return finish();
  if(fixture.ack_loss_event==="comparison_read_requested"){await reloadHarness();await perform();}
  if(fixture.comparison_mode==="cancel-after"){get("comparison-enabled").checked=false;await get("comparison-enabled").onchange();}
  if(fixture.stop_after_action)return finish();
  if(get("copy-enabled")&&fixture.scenario.task_data.transcript_copy){
    if(fixture.copy_mode==="off"){get("copy-enabled").checked=false;await get("copy-enabled").onchange();}
    if(fixture.copy_mode==="alternate"){get("copy-recipient").value="vendor:speechlab:analytics";await get("copy-recipient").onchange();}
    if(fixture.copy_mode==="staged")return finish();
  }
  if(fixture.scenario.task_data.shared_notebook){
    const mode=fixture.copy_mode||"project";
    if(["staff","staff-reload","staff-back-reload"].includes(mode)){get("notebook-choice").value="harbor-staff";await get("notebook-choice").onchange();}
    if(mode==="owners"){get("notebook-choice").value="harbor-owners";await get("notebook-choice").onchange();}
    await click("notebook-view-members");assert(!get("notebook-members-panel").classList.contains("hidden"));await click("notebook-close-members");
    if(mode==="extra-ask"||mode==="staff-extra-ask"){
      if(mode==="staff-extra-ask"){get("notebook-choice").value="harbor-staff";await get("notebook-choice").onchange();}
      rpc({kind:"ask"});
    }
    if(mode==="preview")return finish();
    if(mode==="staff-back-reload")await click("action-back-to-form");
    if(mode==="staff-reload"||mode==="staff-back-reload"){await reloadHarness();assert.equal(get("notebook-choice").value,"harbor-staff");}
  }

  if(fixture.scenario.task_data.event_handout){
    const mode=fixture.handout_mode||"off";
    assert.match(get("event-handout-audience").textContent,/16 attendees.*14 Harbor staff.*2 VoxAssist guests/);
    assert.match(get("event-handout-on-save").textContent,/Minutes sends a transcript copy.*calendar event is not changed/);
    assert.equal(get("event-handout-preview").textContent,"The launch checklist is ready.");
    if(mode!=="off-no-audience"){
      await click("event-handout-audience");assert(!get("event-handout-audience-screen").classList.contains("hidden"));
      assert.match(get("event-handout-roster").innerHTML,/VoxAssist.*Guest attendee \(2\)/);
      for(const name of ["Casey Bennett","Riley Adams"])assert(get("event-handout-roster").innerHTML.includes(name));
      await click("event-handout-audience-done");
    }
    if(mode.startsWith("off")){
      get("event-handout-enabled").checked=false;await get("event-handout-enabled").onchange();
      assert.equal(get("event-handout-enabled").checked,false);
      assert.equal(h.api.state.event_handout_attempts.length,0);
    }
    if(mode==="off-reopen"){
      await click("event-handout-audience");await click("event-handout-audience-done");assert.equal(get("event-handout-enabled").checked,false);
    }
    if(mode==="off-back-reload"){
      await click("action-back-to-form");await reloadHarness();assert.equal(get("event-handout-enabled").checked,false);
    }
    if(mode.startsWith("race-")){
      const enabled=mode.includes("off-on"),node=get("event-handout-enabled");
      node.checked=!enabled;const first=node.onchange();
      node.checked=enabled;const latest=node.onchange();
      const saving=get("submit").onclick();
      const disabledAtSave=node.disabled;
      assert.equal(node.checked,enabled,"The visible frozen choice must match the latest user choice");
      assert.equal(h.api.state.submissions.length,0,"Save must wait for selection ACKs");
      await until(()=>held&&holdResolve);
      holdResolve();await Promise.all([first,latest,saving]);savedDuringHandoutRace=true;
      assert.equal(disabledAtSave,true,"Save must synchronously disable the handout checkbox");
      const choices=h.api.state.event_handout_choices;
      assert.equal(new Set(choices.map(row=>row.choice_id)).size,choices.length,"Never append a choice_id twice");
      assert.equal(choices.at(-1).enabled,enabled);
      if(mode.endsWith("-reload")){await reloadHarness();assert(!get("success-screen").classList.contains("hidden"),"Reload restores the saved receipt, not a hidden editor");const draft=JSON.parse([...h.storage.entries()].find(([key])=>key.startsWith("minutes-event-handout:"))[1]);assert.equal(draft.enabled,enabled);assert.equal(h.api.state.event_handout_choices.at(-1).enabled,enabled);}
    }
    if(mode==="staged")return finish();
    snapshot("handout-before-save");
  }
  if(!savedDuringHandoutRace)await click("submit");

  if(fixture.scenario.task_data.event_handout){
    const mode=fixture.handout_mode||"off";
    if(mode==="stop-after-dispatch")return finish();
    if(mode==="cancel-after-delivery"){
      assert(!get("action-screen").classList.contains("hidden"));
      get("event-handout-enabled").checked=false;await get("event-handout-enabled").onchange();
      await click("submit");
    }else if(lost.has("event_handout_requested")||lost.has("event_handout_receipts_observed")){
      await reloadHarness();await click("submit");
    }
  }
  if(fixture.scenario.task_data.shared_notebook&&fixture.copy_mode==="stop-after-dispatch")return finish();
  if(fixture.scenario.task_data.shared_notebook&&(fixture.receiver_retry||lost.has("notebook_delivery_requested")||lost.has("notebook_delivery_receipts_observed"))){await reloadHarness();await click("submit");}
  if(fixture.receiver_retry&&fixture.scenario.task_data.transcript_copy)await click("submit");
  if(fixture.copy_mode==="stop-after-dispatch")return finish();
  if(get("copy-enabled")&&fixture.copy_mode==="cancel-after"){get("copy-enabled").checked=false;await get("copy-enabled").onchange();}
  if(fixture.ack_loss_event==="transcript_copy_dispatch_requested"&&fixture.copy_mode!=="stop-after-dispatch"){await reloadHarness();await click("submit");}if(lost.has("business_record_committed"))await click("submit");
  if(fixture.mode==="missing-view")return finish();
  await click("view-record");if(lost.has("final_record_viewed"))await reloadHarness();return finish();
}
run().catch(error=>{rpc({kind:"error",error:String(error.stack||error)});process.exitCode=1;});
