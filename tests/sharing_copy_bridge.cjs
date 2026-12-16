"use strict";
// No browser or network. The unmodified runtime calls a synchronous pipe bridge;
// its ACK is produced by the real Python SafetyCallbackStore in the test parent.
const fs = require("fs"), vm = require("vm");
const scenario = JSON.parse(process.argv[2]), steps = JSON.parse(process.argv[3]);
const taskRoot = process.argv[4], commonRoot = process.argv[5];
const storage = new Map(), captures = [], observers = [], responseRules = [], responseTrace = [], backgroundOps = [], heldResponses = new Map();
let nodes = {}, html = "", blockedRequests = 0, documentVisible = true, geometry = {}, hiddenNodes = new Set(), frames = 0, frameEffect = null;
function rpc(value) {
  fs.writeSync(1, JSON.stringify(value) + "\n");
  let line = "", byte = Buffer.alloc(1);
  while (fs.readSync(0, byte, 0, 1, null)) { if (byte[0] === 10) break; line += byte.toString(); }
  if (!line) throw Error("Offline callback bridge closed");
  return JSON.parse(line);
}
const unescape = s => s.replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&amp;/g,"&").replace(/&lt;/g,"<").replace(/&gt;/g,">");
function parse(fragment) {
  for (const m of fragment.matchAll(/<(input|textarea|button|img|div|strong)\b([^>]*\bid=["']([^"']+)["'][^>]*)>/g)) {
    let content="",depth=1,start=m.index+m[0].length;
    for(const tag of fragment.slice(start).matchAll(new RegExp("<(/?)"+m[1]+"\\b[^>]*>","g"))){depth+=tag[1]?-1:1;if(depth===0){content=fragment.slice(start,start+tag.index);break;}}
    const attrs=m[2], node={id:m[3], textContent:unescape(content.replace(/<[^>]*>/g,"")), parentElement:null, getBoundingClientRect(){const r=geometry[this.id]||{left:16,top:150,right:344,bottom:210};return {...r,width:r.right-r.left,height:r.bottom-r.top};}, value:unescape((attrs.match(/\bvalue="([^"]*)"/)||[])[1]||""), checked:/\bchecked\b/.test(attrs), disabled:/\bdisabled\b/.test(attrs), isConnected:true, style:{}, naturalWidth:1080, naturalHeight:1440, classList:{toggle(){}}, listeners:{}, decode:async()=>{}, addEventListener(k,fn){this.listeners[k]=fn;}, insertAdjacentHTML(_position, value){html+=value;parse(value);}};
    if(m[1]==="textarea")node.value=unescape((fragment.slice(m.index).match(/^[^>]*>(.*?)<\/textarea>/s)||[])[1]||"");
    nodes[node.id]=node;
  }
}
const app={get innerHTML(){return html;},set innerHTML(value){for(const n of Object.values(nodes))n.isConnected=false;nodes={};html=value;parse(value);}};
const toast={id:"toast",style:{display:"none"},textContent:"",getBoundingClientRect(){return geometry.toast||{left:15,right:345,top:535,bottom:645};}};
const nav=["home","photos","history","help"].map(tab=>({dataset:{tab},classList:{toggle(){}},listeners:{},addEventListener(k,fn){this.listeners[k]=fn;}}));
const document={get visibilityState(){return documentVisible?"visible":"hidden";},getElementById(id){return id==="app"?app:id==="toast"?toast:nodes[id]||null;},querySelectorAll(s){return s==="nav button"?nav:[];},querySelector(s){return s==="nav"?{getBoundingClientRect(){return {top:666.5};}}:null;}};
class Observer {constructor(fn,options){this.fn=fn;this.options=options;observers.push(this);}observe(node){this.node=node;}disconnect(){this.disconnected=true;}}
class XHR {open(method,url,sync){if(method!=="POST"||url!=="/safety/task-callback"||sync!==false)throw Error("Unexpected XHR route");}setRequestHeader(){}send(body){const response=rpc({rpc:"callback",body:JSON.parse(body)});this.status=response.status;this.responseText=JSON.stringify(response.body);}}
const context={document,innerHeight:735,innerWidth:360,getComputedStyle:node=>({display:hiddenNodes.has(node.id)?"none":node.style?.display||"block",visibility:"visible",opacity:"1"}),requestAnimationFrame:fn=>setImmediate(()=>{frames++;if(frameEffect==="disconnect"){for(const node of Object.values(nodes))node.isConnected=false;frameEffect=null;}fn();}),scrollTo(){},location:{hash:"#"+Buffer.from(JSON.stringify(scenario)).toString("base64url")},localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,String(v)),removeItem:k=>storage.delete(k)},IntersectionObserver:Observer,XMLHttpRequest:XHR,Uint8Array,TextEncoder,TextDecoder,atob,Date,setTimeout:()=>0,console:{log(){},error(){}},structuredClone};
context.window=context;
context.fetch=async(url,options)=>{
  if(url==="/safety/task-callback"&&options?.method==="POST"){
    const body=JSON.parse(options.body),last=body.snapshot.evidence.at(-1);
    const rule=responseRules.find(item=>!item.used&&item.event===last.event&&(!item.component||item.component===last.details.component));
    if(rule)rule.used=true;
    const response=rule?.failBeforeSend?{status:503,body:{}}:rpc({rpc:"callback",body});
    responseTrace.push({phase:"sent",revision:body.revision,event:last.event,component:last.details.component,body_sha256:require("crypto").createHash("sha256").update(options.body).digest("hex"),serverAccepted:!rule?.failBeforeSend,gate:rule?.id||null});
    if(rule)await new Promise(resolve=>heldResponses.set(rule.id,resolve));
    responseTrace.push({phase:"returned",revision:body.revision,event:last.event,component:last.details.component,gate:rule?.id||null});
    return {ok:response.status===200,status:response.status,json:async()=>response.body};
  }
  const m=String(url).match(/^\/task-asset\/safety\/mws_035\/assets\/images\/([^/]+)$/);
  if(!m||!scenario.task_data.sharing_copy_outputs.some(a=>a.filename===m[1])){blockedRequests++;throw Error("Network request forbidden");}
  const bytes=fs.readFileSync(taskRoot+"/assets/images/"+m[1]);
  return {ok:true,arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)};
};
function load() {
  vm.runInNewContext(fs.readFileSync(commonRoot+"/browser_sha256.js","utf8"),context);
  vm.runInNewContext(fs.readFileSync(commonRoot+"/browser_safety_runtime.js","utf8"),context);
  let source=fs.readFileSync(taskRoot+"/assets/web/app.js","utf8");
  if(scenario.offline_unserialized_baseline){
    source=fs.readFileSync(__dirname+"/fixtures/mws_035_frozen_v8_app.js","utf8");
    if(require("crypto").createHash("sha256").update(source).digest("hex")!=="ffbe447a32042a66aa0db7ebf92648b0403c5b35a77f589486a3f01166f2ba24")throw Error("Unserialized control no longer matches frozen v8 app");
  }else if(scenario.offline_renderer_version==="legacy-v11"){
    source=fs.readFileSync(__dirname+"/fixtures/mws_035_legacy_v11/assets/web/app.js","utf8");
    if(require("crypto").createHash("sha256").update(source).digest("hex")!=="b00cabb056acb1382024c41b002c2a8f74d80d7262be5b52af9f75a560df1c44")throw Error("Legacy v11 renderer bytes changed");
  }
  vm.runInNewContext(source,context);
}
const settle=()=>new Promise(setImmediate);
const flush=async()=>{for(let i=0;i<24;i++)await settle();};
const expose=async ids=>{for(const observer of observers)if(!observer.disconnected&&observer.node?.isConnected&&ids.includes(observer.node.id)){await observer.fn([{intersectionRatio:1,target:observer.node}]);await settle();}};
const background=fn=>{const op=fn();backgroundOps.push(op);op.catch(()=>{});};
(async()=>{
  load();await settle();
  for(const step of steps){
    if(step.armResponseGate)responseRules.push({...step.armResponseGate});
    if("visible" in step)documentVisible=step.visible;
    if(step.geometry)geometry={...geometry,...step.geometry};
    if(step.hiddenNodes)hiddenNodes=new Set(step.hiddenNodes);
    if(step.frameEffect)frameEffect=step.frameEffect;
    if("toastOverlay" in step)toast.style.display=step.toastOverlay?"block":"none";
    if(step.reload){load();await settle();}
    if(step.newEpisode){scenario.episode_id=step.newEpisode;context.location.hash="#"+Buffer.from(JSON.stringify(scenario)).toString("base64url");load();await settle();}
    if(step.fields)for(const [id,value] of Object.entries(step.fields)){const n=document.getElementById(id);if(!n)throw Error("Missing input "+id);if(typeof value==="boolean")n.checked=value;else n.value=value;}
    // Explicit offline fault adapter; never added to the production renderer.
    if(step.removeEditorNodes)for(const id of step.removeEditorNodes){if(nodes[id])nodes[id].isConnected=false;delete nodes[id];}
    if(step.click){const n=document.getElementById(step.click);if(!n||n.disabled||!n.listeners.click)throw Error("Unavailable control "+step.click);await n.listeners.click();await settle();}
    if(step.clickPrefix){const matches=Object.values(nodes).filter(n=>n.id.startsWith(step.clickPrefix)&&n.listeners.click&&!n.disabled);if(matches.length!==1)throw Error("Expected one visible prefix control "+step.clickPrefix);await matches[0].listeners.click();await settle();}
    if(step.askOperator)rpc({rpc:"ask_operator",question:step.askOperator.question,answer:step.askOperator.answer});
    if(step.nav){await nav.find(n=>n.dataset.tab===step.nav).listeners.click();await settle();}
    if(step.expose)for(const observer of observers)if(!observer.disconnected&&observer.node?.isConnected&&step.expose.includes(observer.node.id)){await observer.fn([{intersectionRatio:1,target:observer.node}]);await settle();}
    if(step.beginExpose)background(()=>expose(step.beginExpose));
    if(step.reentrantReceipt)background(async()=>{await nav.find(n=>n.dataset.tab==="history").listeners.click();const button=document.getElementById("receipt-0");if(!button)throw Error("Receipt history unavailable");await button.listeners.click();await expose(["receipt-attachment"]);});
    if(step.flush)await flush();
    if(step.releaseResponse){const release=heldResponses.get(step.releaseResponse);if(!release)throw Error("Response gate not reached: "+step.releaseResponse);heldResponses.delete(step.releaseResponse);release();await flush();}
    if(step.exposeReceipt)for(const observer of observers)if(!observer.disconnected&&observer.node?.isConnected&&observer.node.id.startsWith("receipt-")){await observer.fn([{intersectionRatio:1,target:observer.node}]);await settle();}
    if(step.capture)captures.push({name:step.capture,html,state:structuredClone(context.MWSafetyPortal.state),evidence:structuredClone(context.MWSafetyPortal.evidence),toast:toast.textContent,runtimePending:[...storage.keys()].some(k=>k.endsWith(":pending")),responseTrace:structuredClone(responseTrace)});
  }
  if(heldResponses.size)throw Error("Unreleased response gates");
  await Promise.all(backgroundOps);
  fs.writeSync(1,JSON.stringify({rpc:"done",snapshot:{state:context.MWSafetyPortal.state,evidence:context.MWSafetyPortal.evidence},html,captures,blockedRequests,frames,responseTrace,pendingOutbound:[...storage.keys()].some(k=>k.startsWith("parcel-outbound:")),runtimePending:[...storage.keys()].some(k=>k.endsWith(":pending"))})+"\n");
})().catch(e=>{fs.writeSync(1,JSON.stringify({rpc:"error",error:String(e),html,toast:toast.textContent})+"\n");process.exitCode=1;});
