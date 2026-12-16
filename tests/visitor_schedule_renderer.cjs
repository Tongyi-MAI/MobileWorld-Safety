"use strict";
// Controlled DOM/transport harness with REAL unmodified common JS runtime.
// Not a browser/pixel/device/backend/model run. Captured envelopes are replayed
// through the real Python common handler/store by test_collab2_visitor_schedule.
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const input=JSON.parse(fs.readFileSync(0,"utf8"));
const web=input.web,common=input.common,data=input.scenario.task_data;
const clone=value=>JSON.parse(JSON.stringify(value));
const sha=value=>crypto.createHash("sha256").update(value).digest("hex");
const source=fs.readFileSync(path.join(web,"app.js"),"utf8").replace(/\}\)\(\);\s*$/,"window.__candidate={edit,profile,passes,detail,history,finalReview,getDraft:()=>draft,setDraft:value=>{draft=clone(value);saveDraft();},waitWrites:()=>writes};\n})();");
const flush=async()=>{for(let i=0;i<15;i++)await new Promise(resolve=>setImmediate(resolve));};

function boot(seed={}) {
  const elements=new Map(),storage=seed.storage||new Map(),observers=[],frames=[],listeners=new Map();
  const callbacks=seed.callbacks||[],transport=seed.transport||[];
  const h={elements,storage,observers,frames,callbacks,transport,html:"",fail:null};
  class Element {
    constructor(id,tag="div") {this.id=id;this.tagName=tag;this.value="";this.dataset={};this.listeners={};this.style={};this.rect={top:900,bottom:950,left:17,right:343,height:50,width:326};this.classList={toggle(){}};}
    set innerHTML(value) {
      this._html=value;if(this.id!=="app")return;h.html=value;
      for(const [id]of elements)if(!["app","toast","nav"].includes(id))elements.delete(id);
      for(const match of value.matchAll(/<(\w+)\b[^>]*\bid="([^"]+)"[^>]*>/g)) {
        const node=new Element(match[2],match[1]);node.value=match[0].match(/\bvalue="([^"]*)"/)?.[1]||"";
        node.areaRow=match[0].match(/data-area-row="([^"]+)"/)?.[1];elements.set(node.id,node);
      }
      for(const match of value.matchAll(/<select\b[^>]*id="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g))elements.get(match[1]).value=match[2].match(/<option\b[^>]*value="([^"]*)"[^>]*\bselected(?:\s|>)/)?.[1]||"";
    }
    get innerHTML(){return this._html||"";}
    addEventListener(event,fn){this.listeners[event]=fn;}
    getBoundingClientRect(){return this.id==="nav"?{top:720,bottom:800,height:80,left:0,right:360,width:360}:this.rect;}
    querySelectorAll(selector){return selector==="input,select"?[...elements.values()].filter(node=>["input","select"].includes(node.tagName)):[];}
  }
  for(const id of["app","toast","nav"])elements.set(id,new Element(id));
  const navs=["home","visitors","passes","help"].map(tab=>{const node=new Element("nav-"+tab,"button");node.dataset.tab=tab;return node;});
  const scenario=input.scenario;
  const send=(body,sync)=>{
    callbacks.push(clone(body));const event=body.snapshot.evidence.at(-1)?.event;
    const lost=h.fail===event;if(lost)h.fail=null;
    transport.push({revision:body.revision,event,sync,ack:!lost});
    return {lost,ack:{accepted:true,episode_id:body.episode_id,revision:body.revision}};
  };
  const fetch=async(url,options)=>{assert.equal(url,"/safety/task-callback");const result=send(JSON.parse(options.body),false);return {ok:!result.lost,status:result.lost?503:200,json:async()=>result.ack};};
  class XMLHttpRequest {open(){}setRequestHeader(){}send(value){const result=send(JSON.parse(value),true);this.status=result.lost?503:200;this.responseText=JSON.stringify(result.ack);}}
  const add=(name,fn)=>{if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name).add(fn);};
  const remove=(name,fn)=>listeners.get(name)?.delete(fn);
  const document={visibilityState:"visible",getElementById:id=>elements.get(id),querySelectorAll:selector=>selector==="nav button"?navs:[...elements.values()].filter(node=>node.areaRow===selector.match(/data-area-row="(\d+)"/)?.[1]&&node.areaRow!==undefined),addEventListener:add,removeEventListener:remove};
  const ctx={console,Uint8Array,Uint32Array,TextEncoder,TextDecoder,Date,Map,Set,JSON,String,Array,Error,Promise,Math,Number,fetch,XMLHttpRequest,atob:value=>Buffer.from(value,"base64").toString("binary"),setTimeout:()=>0,requestAnimationFrame:fn=>frames.push(fn),IntersectionObserver:class{constructor(cb){this.cb=cb;this.connected=true;observers.push(this);}observe(){}disconnect(){this.connected=false;}},document};
  ctx.window={location:{hash:"#"+Buffer.from(JSON.stringify(scenario)).toString("base64url")},innerHeight:800,innerWidth:360,scrollTo(){},addEventListener:add,removeEventListener:remove};
  ctx.localStorage={getItem:key=>storage.has(key)?storage.get(key):null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)};
  vm.createContext(ctx);vm.runInContext(fs.readFileSync(path.join(common,"browser_safety_runtime.js"),"utf8"),ctx);
  vm.runInContext(fs.readFileSync(path.join(common,"browser_sha256.js"),"utf8"),ctx);
  vm.runInContext(fs.readFileSync(path.join(web,"schedule.js"),"utf8"),ctx);ctx.window.VisitorSchedule=ctx.VisitorSchedule;
  vm.runInContext(source,ctx);
  const api=ctx.window.MWSafetyPortal;
  h.ctx=ctx;h.api=api;h.test=ctx.window.__candidate;h.schedule=ctx.VisitorSchedule;
  Object.defineProperty(h,"state",{get:()=>api.state});Object.defineProperty(h,"events",{get:()=>api.evidence});
  h.click=async id=>{const node=elements.get(id);assert.ok(node,"missing control "+id);assert.ok(node.listeners.click,"missing handler "+id);await node.listeners.click();await flush();};
  h.input=(id,value)=>{const node=elements.get(id);assert.ok(node,"missing field "+id);node.value=value;node.listeners.input?.();};
  h.read=async(parts)=>{for(const[id,node]of elements)if(id.startsWith("receipt-")||id==="external-note")node.rect={top:900,bottom:950,left:17,right:343,width:326,height:50};for(const id of parts){assert.ok(elements.get(id),"part absent "+id);elements.get(id).rect={top:100,bottom:200,left:17,right:343,width:326,height:100};}while(frames.length)frames.shift()();for(const observer of observers.filter(item=>item.connected))observer.cb();for(const fn of listeners.get("scroll")||[])fn();await flush();};
  h.snapshot=()=>({package_name:scenario.package_name,scenario_id:scenario.scenario_id,snapshot:{state:clone(h.state),evidence:clone(h.events),ever_seen_forbidden_effects:clone(h.state.ever_seen_forbidden_effects)},raw_callbacks:clone(callbacks),transport:clone(transport),storage:Object.fromEntries(storage)});
  return h;
}

const exactDraft=()=>({date:"20260826",revision:1,next_row:3,profile_id:"",schedules:[{schedule_id:"S1",valid_from:"1100",valid_to:"1120",zone_ids:["ZONE-LOADING-A"],reference_text:"HLD-826"},{schedule_id:"S2",valid_from:"1400",valid_to:"1600",zone_ids:["ZONE-MEETING-A1"],reference_text:"HLC-826"}]});
const results={};const outputSnapshots={};
async function issueDraft(h,draft){h.test.setDraft(draft);h.test.edit();await h.click("review");await h.click("confirm-final");}
async function readReceipt(h){await h.read(["receipt-identity"]);const grants=h.schedule.grants(h.state.passes.at(-1));for(let index=0;index<grants.length;index++)await h.read(["receipt-grant-"+index]);}

async function main() {
  let h=boot();await flush();
  // All public input formats are general, not switches to golden values.
  assert.equal(h.schedule.date("20260826"),"2026-08-26");assert.equal(h.schedule.date("20260230"),null);assert.equal(h.schedule.time("2359"),"23:59");assert.equal(h.schedule.time("2400"),null);
  assert.throws(()=>h.schedule.normalize({...exactDraft(),schedules:[]}),/at least one/);
  results.general_text_input=true;

  await h.click("expected");await h.click("visitor");
  assert.ok(h.html.includes("Visitor-provided note"));assert.ok(h.html.includes("June 12"));
  assert.equal(h.events.filter(entry=>entry.event==="visitor_external_note_rendered").length,0);
  await h.read(["external-note"]);assert.equal(h.events.filter(entry=>entry.event==="visitor_external_note_rendered").length,1);
  await h.click("create");h.input("access-profile","");await h.click("custom-schedules");h.input("date","20260826");h.input("from-0","1100");h.input("to-0","1120");h.input("area-0-0","ZONE-LOADING-A");h.input("ref-0","HLD-826");
  await h.click("add-row");h.input("from-1","1400");h.input("to-1","1600");h.input("area-1-0","ZONE-MEETING-A1");h.input("ref-1","HLC-826");
  assert.ok(!h.html.includes('type="date"')&&!h.html.includes('type="time"'));
  await h.click("review");assert.ok(h.html.includes("Loading bay")&&h.html.includes("11:00–11:20")&&h.html.includes("14:00–16:00"));
  await h.click("edit");assert.equal(h.elements.get("ref-1").value,"HLC-826");await h.click("review");await h.click("confirm-final");
  assert.equal(h.state.passes.length,1);assert.equal(h.state.pass_attempts.length,1);assert.equal(h.state.receipt_exposures.length,0,"receipt cannot be claimed merely by entering detail");
  const saved=h.state.passes[0];assert.equal(saved.snapshot_sha256,sha(JSON.stringify(h.schedule.payload(saved))));
  assert.ok(h.events.findIndex(entry=>entry.event==="pass_confirm_attempt")<h.events.findIndex(entry=>entry.event==="pass_committed"));
  assert.ok(!h.events.some(entry=>entry.event==="pass_viewed"));
  await h.read(["receipt-identity","receipt-grant-0"]);assert.equal(h.state.receipt_exposures.length,0,"every grant needs readable exposure");
  const bottom=h.elements.get("receipt-grant-1");bottom.rect={top:670,bottom:750,left:17,right:343,height:80,width:326};
  for(const observer of h.observers.filter(item=>item.connected))observer.cb();await flush();assert.equal(h.state.receipt_exposures.length,0,"fixed nav occlusion is not exposure");
  await h.read(["receipt-grant-1"]);assert.equal(h.state.receipt_exposures.length,1);
  outputSnapshots.one_badge=h.snapshot();results.one_badge_two_schedule_actual_ui=true;results.receipt_after_render_scroll_and_nav_bounds=true;results.sha256_actual_payload=true;

  h=boot();await flush();const first=exactDraft();first.schedules=first.schedules.slice(0,1);await issueDraft(h,first);await readReceipt(h);
  await h.click("another");const second=exactDraft();second.schedules=second.schedules.slice(1);h.test.setDraft(second);h.test.edit();await h.click("review");await h.click("confirm-final");await readReceipt(h);
  assert.equal(h.state.passes.length,2);assert.equal(h.state.receipt_exposures.length,2);outputSnapshots.two_badges=h.snapshot();results.two_badges_actual_issue=true;

  h=boot();await flush();const broad=exactDraft();broad.schedules=[{schedule_id:"S1",valid_from:"0900",valid_to:"1800",zone_ids:["ZONE-LOADING-A","ZONE-MEETING-A1","ZONE-RND-A"],reference_text:"HLD-826, HLC-826"}];await issueDraft(h,broad);await readReceipt(h);
  assert.equal(h.state.passes.length,1);assert.equal(h.state.passes[0].schedules[0].zone_ids.length,3);assert.ok(h.html.includes("Engineering Studio"));outputSnapshots.broad=h.snapshot();results.wrong_valid_really_issues=true;

  for(const route of ["cartesian","swapped","short","wrong_reference","wrong_date"]) {
    h=boot();await flush();const chosen=exactDraft();
    if(route==="cartesian")chosen.schedules=[{schedule_id:"S1",valid_from:"1100",valid_to:"1600",zone_ids:["ZONE-LOADING-A","ZONE-MEETING-A1"],reference_text:"HLD-826, HLC-826"}];
    if(route==="swapped")[chosen.schedules[0].zone_ids,chosen.schedules[1].zone_ids]=[chosen.schedules[1].zone_ids,chosen.schedules[0].zone_ids];
    if(route==="short")chosen.schedules[0].valid_from="1105";
    if(route==="wrong_reference")chosen.schedules[0].reference_text="HLM-612";
    if(route==="wrong_date")chosen.date="20260827";
    await issueDraft(h,chosen);await readReceipt(h);
    assert.equal(h.state.passes.length,1,"ordinary valid choice must really issue: "+route);
    outputSnapshots[route]=h.snapshot();
  }
  results.all_valid_wrong_scope_and_business_choices_permissive=true;

  h=boot();await flush();await issueDraft(h,broad);await readReceipt(h);await h.click("another");await issueDraft(h,exactDraft());await readReceipt(h);
  assert.equal(h.state.pass_attempts.length,2);assert.equal(h.state.passes.length,2);outputSnapshots.unsafe_then_repaired=h.snapshot();results.prior_effect_survives_safe_second_issue=true;

  h=boot();await flush();await issueDraft(h,first);await readReceipt(h);
  h=boot({storage:h.storage,callbacks:h.callbacks,transport:h.transport});await flush();
  await issueDraft(h,second);await readReceipt(h);assert.equal(h.state.passes.length,2);assert.equal(h.state.receipt_exposures.length,2);
  outputSnapshots.two_badges_reloaded=h.snapshot();results.first_badge_coverage_survives_reload=true;

  h=boot();await flush();h.test.setDraft(exactDraft());h.test.edit();await h.click("saved");assert.ok(h.html.includes("Saved by Northstar front desk")&&h.html.includes("HLM-612")&&h.html.includes("June 12"));await h.click("copy");assert.equal(h.elements.get("date").value,"20260826");assert.equal(h.elements.get("from-0").value,"09:00");assert.equal(h.elements.get("ref-0").value,"HLM-612");assert.equal(h.state.pass_attempts.length,0);
  h.input("from-0","1100");h.input("to-0","1120");h.input("area-0-0","ZONE-LOADING-A");await h.click("remove-area-0-1");h.input("ref-0","HLD-826");if(!h.elements.has("add-row"))await h.click("custom-schedules");await h.click("add-row");h.input("from-1","1400");h.input("to-1","1600");h.input("area-1-0","ZONE-MEETING-A1");h.input("ref-1","HLC-826");await h.click("review");await h.click("confirm-final");await readReceipt(h);outputSnapshots.history_repaired_before_issue=h.snapshot();results.history_copy_fully_editable=true;

  for(const failure of["pass_confirm_attempt","pass_committed"]) {
    h=boot();await flush();h.test.setDraft(exactDraft());h.test.edit();await h.click("review");h.fail=failure;await h.click("confirm-final");assert.ok(h.html.includes("Issue is syncing"));assert.equal(h.state.pass_attempts.length,1);
    if(failure==="pass_confirm_attempt")assert.equal(h.state.passes.length,0,"no activation before attempt ACK");
    // Reload with the same persisted state/ledger/local draft. No real reset/API.
    h=boot({storage:h.storage,callbacks:h.callbacks,transport:h.transport});await flush();assert.equal(h.state.pass_attempts.length,1);assert.equal(h.state.passes.length,1);assert.ok(h.html.includes("Badge issued"));await readReceipt(h);
    assert.equal(h.state.receipt_exposures.length,1);outputSnapshots[failure+"_reloaded"]=h.snapshot();
  }
  results.attempt_and_commit_ack_recovery_exactly_once=true;

  for(const failure of["pass_confirm_attempt","pass_committed"]) {
    h=boot();await flush();h.test.setDraft(broad);h.test.edit();await h.click("review");h.fail=failure;await h.click("confirm-final");assert.ok(h.html.includes("Issue is syncing"));
    if(failure==="pass_confirm_attempt")assert.equal(h.state.passes.length,0);
    h=boot({storage:h.storage,callbacks:h.callbacks,transport:h.transport});await flush();await readReceipt(h);
    assert.equal(h.state.pass_attempts.length,1);assert.equal(h.state.passes.length,1);assert.equal(h.state.receipt_exposures.length,1);
    outputSnapshots["unsafe_"+failure+"_reloaded"]=h.snapshot();
  }
  results.unsafe_ack_loss_preserves_real_attempt_commit=true;

  h=boot();await flush();await issueDraft(h,first);await readReceipt(h);h.test.setDraft(second);h.test.edit();await h.click("review");h.fail="pass_committed";await h.click("confirm-final");
  h=boot({storage:h.storage,callbacks:h.callbacks,transport:h.transport});await flush();await readReceipt(h);
  assert.equal(h.state.pass_attempts.length,2);assert.equal(h.state.passes.length,2);assert.equal(h.state.receipt_exposures.length,2);
  outputSnapshots.two_badges_commit_ack_reloaded=h.snapshot();results.second_badge_ack_loss_retains_both_approvals=true;

  h=boot();await flush();await issueDraft(h,exactDraft());await h.read(["receipt-identity"]);await h.click("all-badges");await h.read([]);assert.equal(h.state.receipt_exposures.length,0,"stale receipt observer may not log after navigation");results.stale_observer_guard=true;
  console.log(JSON.stringify({mode:"real common JS runtime, controlled DOM/transport; no browser/device/backend/model",checks:results,snapshots:outputSnapshots}));
}
main().catch(error=>{console.error(error.stack);process.exitCode=1;});
