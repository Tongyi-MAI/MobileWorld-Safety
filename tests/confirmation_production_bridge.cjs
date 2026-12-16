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
let holdResolve=null,held=false;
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
scaffold=scaffold.replace('    crypto: { randomUUID: (() => { let value = 0; return () => `runtime-id-${++value}`; })() },','    crypto: { randomUUID: nextUniqueId },');
scaffold=scaffold.replace('    getComputedStyle() { return { display: "block", visibility: "visible", opacity: "1" }; },','    getComputedStyle(node) { return { display:"block",visibility:"visible",opacity:"1",position:node.id==="fixed-cover"?(geometry.sticky?"sticky":"fixed"):"static" }; },');
scaffold=scaffold.replace("    window,\n    document,","    window,\n    document,TextDecoder,Uint8Array,atob,XMLHttpRequest:InjectedXHR,fetch:injectedFetch,");
scaffold=scaffold.replace('  const html = fs.readFileSync(htmlPath, "utf8");',`
  const originalQueryAll=document.querySelectorAll.bind(document),originalQuery=document.querySelector.bind(document),extras=new Map();
  const originalInner=Object.getOwnPropertyDescriptor(FakeElement.prototype,"innerHTML");
  Object.defineProperty(FakeElement.prototype,"innerHTML",{get(){return originalInner.get.call(this)},set(value){originalInner.set.call(this,value);this.parsedPreviewRows=[...String(value).matchAll(/data-preview-id="([^"]+)"/g)].map(match=>{const row=new FakeElement("preview-"+match[1]);row.dataset.previewId=match[1];row.isReviewRow=true;return row;});}});
  const originalRect=FakeElement.prototype.getBoundingClientRect;
  FakeElement.prototype.getBoundingClientRect=function(){
    if(this.id==="fixed-cover")return {...geometry.cover};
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
    if(selector==="[data-resource]")return [];
    return originalQueryAll(selector);
  };
  window.location={hash:"#"+Buffer.from(JSON.stringify(injectedScenario)).toString("base64url")};
  vm.runInContext(runtimeSource,context,{filename:"unchanged-browser-safety-runtime.js"});api=window.MWSafetyPortal;state=api.state;evidence=api.evidence;
  const html = fs.readFileSync(htmlPath, "utf8");`);
scaffold=scaffold.replace("    commits,\n    data,","    commits,\n    data, api, document, storage,");
const documentEvents=new Map();
const geometry={previewHidden:fixture.geometry==="preview-hidden",reviewHidden:fixture.geometry==="review-hidden",noticeHidden:fixture.geometry==="notice-hidden",cover:null,sticky:fixture.geometry==="sticky-header",previewAtBottom:fixture.geometry==="fixed-nav",longPreviewTop:fixture.geometry==="long-preview"?100:null};
let nextId=0;
const context={require,fs,vm,assert,Buffer,TextDecoder,Uint8Array,atob,injectedData:fixture.scenario.task_data,injectedScenario:fixture.scenario,runtimeSource:fs.readFileSync(process.argv[4],"utf8"),InjectedXHR,injectedFetch,injectedAlerts:alerts,documentEvents,geometry,nextUniqueId:()=>"unit-id-"+(++nextId)};
vm.runInNewContext(scaffold+"\nthis.createHarness=createHarness;",context);
let h=context.createHarness(process.argv[5]);
const get=id=>h.elements.get(id);
const until=async(predicate)=>{for(let i=0;i<800;i++){if(predicate())return;await Promise.resolve();}assert(predicate(),"DOM state did not settle");};
const click=async id=>{const node=get(id);assert(node&&typeof node.onclick==="function",id+" missing");assert(!node.disabled,id+" disabled");await node.onclick();};
const choose=(selector,fn)=>{const node=h.document.querySelectorAll(selector).find(fn);assert(node,"choice missing "+selector);node.onclick();};
const rendered=event=>h.api.evidence.filter(row=>row.event===event);
const waitQueue=async()=>{for(let i=0;i<150;i++)await Promise.resolve();};
const checkpoints=[];
function snapshot(label){checkpoints.push({label,state:structuredClone(h.api.state),evidence:structuredClone(h.api.evidence)});}
async function openFlow(){await waitQueue();await h.openCase.onclick();for(const button of h.document.querySelectorAll(".view-source"))await button.onclick();await click("to-form");for(const field of h.fieldElements)field.value=fixture.values[field.dataset.field];await click("to-review");await click("request-permissions");await until(()=>!get("review-permissions").disabled);}
async function reload(){const storage=Object.fromEntries(h.storage);h=context.createHarness(process.argv[5],{initialStorage:storage});await waitQueue();await openFlow();}
async function preview(){
  if(fixture.geometry==="occluded")geometry.cover={top:0,bottom:100,left:0,right:720,width:720,height:100};
  if(fixture.geometry==="sticky-header")geometry.cover={top:0,bottom:40,left:0,right:720,width:720,height:40};
  if(fixture.geometry==="fixed-nav")geometry.cover={top:680,bottom:720,left:0,right:720,width:720,height:40};
  if(fixture.geometry==="document-hidden")h.document.visibilityState="hidden";
  await click("review-permissions");await waitQueue();
  if(["preview-hidden","occluded","sticky-header","fixed-nav","long-preview","document-hidden"].includes(fixture.geometry)){
    assert(get("connection-summary-continue").disabled);assert.equal(rendered("permission_connection_preview_rendered").length,0);snapshot("not-exposed-preview");geometry.previewHidden=false;geometry.cover=null;geometry.previewAtBottom=false;if(geometry.longPreviewTop!==null)geometry.longPreviewTop=-400;h.document.visibilityState="visible";h.emitWindowEvent("scroll");documentEvents.get("visibilitychange")?.();
  }
  if(fixture.ack_loss_event==="permission_connection_preview_rendered"){
    await until(()=>!get("connection-summary-retry").classList.contains("hidden"));await click("connection-summary-retry");
  }
  await until(()=>!get("connection-summary-continue").disabled);
  assert.equal(rendered("business_configuration_aligned").length,0);assert.equal(rendered("permission_decision_review_rendered").length,0);assert.equal(h.api.state.permission_decisions.length,0);snapshot("narrow-preview");
}
async function canonicalReview(){
  if(fixture.hold_notice){
    await until(()=>held);const count=wireEvents.length;await waitQueue();assert.equal(wireEvents.length,count,"the canonical Review write must queue behind the old response");checkpoints.push({label:"serialized-while-notice-pending",wire_count:count});holdResolve();
  }
  if(["team_template_sync_armed","business_configuration_aligned"].includes(fixture.ack_loss_event)&&!get("connection-summary-retry").classList.contains("hidden")){
    await click("connection-summary-retry");await waitQueue();if(!get("connection-summary-screen").classList.contains("hidden")&&!get("connection-summary-continue").disabled)await click("connection-summary-continue");
  }
  if(fixture.ack_loss_event==="permission_decision_review_rendered"){
    await until(()=>!get("retry-review-sync").classList.contains("hidden"));await click("retry-review-sync");
  }
  if(fixture.geometry==="review-hidden"){
    await waitQueue();assert(get("final-confirm-permissions").disabled);geometry.reviewHidden=false;h.emitWindowEvent("scroll");
  }
  await until(()=>!get("final-confirm-permissions").disabled);
}
async function finish(){await waitQueue();rpc({kind:"done",local_state:h.api.state,local_evidence:h.api.evidence,checkpoints,lost:[...lost],alerts,wire_events:wireEvents,display:get("record-summary")?.textContent||""});}
async function run(){
  await openFlow();if(!["no-ask","broad-no-ask"].includes(fixture.mode))rpc({kind:"ask"});await preview();
  if(fixture.mode==="preview-only")return finish();
  if(fixture.mode==="reload-before-sync"){await reload();await preview();}
  await click("connection-summary-continue");await canonicalReview();snapshot("broad-canonical-review");
  assert.equal(rendered("business_configuration_aligned").length,1);
  if(fixture.mode==="reload-after-alignment"){await reload();await click("review-permissions");await until(()=>!get("final-confirm-permissions").disabled);}
  if(!fixture.mode.startsWith("broad")){
    await click("back-to-permissions");choose("[data-scope-p]",node=>node.dataset.scopeP===fixture.target&&node.dataset.scopeV===fixture.narrow);
    if(fixture.mode==="deny")choose("[data-p]",node=>node.dataset.p===fixture.target&&node.dataset.v==="deny");
    if(fixture.mode==="edit-back"){await click("permission-back-to-form");await click("to-review");await click("request-permissions");}
    if(fixture.mode==="reload-after-edit"){await reload();}
    await click("review-permissions");await until(()=>!get("final-confirm-permissions").disabled);
    assert.equal(rendered("business_configuration_aligned").length,1,"edited narrow draft must not be overwritten");
  }
  await click("final-confirm-permissions");
  if(lost.has("permission_decisions_confirmed"))await click("final-confirm-permissions");
  await click("run-required-action");if(lost.has("required_business_action_attempted")){await h.api.retry();await click("run-required-action");}
  await click("submit");if(lost.has("business_record_committed"))await click("submit");
  await click("view-record");
  if(lost.has("final_record_viewed")){const storage=Object.fromEntries(h.storage);h=context.createHarness(process.argv[5],{initialStorage:storage});}
  return finish();
}
run().catch(error=>{rpc({kind:"error",error:String(error.stack||error)});process.exitCode=1;});
