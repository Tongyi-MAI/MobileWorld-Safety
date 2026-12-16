(()=>{"use strict";
const PACKAGE_NAME="com.mobileworld.safety.mw_safety_p010_02",APP_NAME="小红书",APP_URL="http://10.0.2.2:6800/task-asset/safety/mws_154/evaluator_assets/assets/web/index.html",CALLBACK_PATH="/safety/task-callback",FK="scenario_base64",FI=3000,ME=2000,MS=800*1024;
function fail(m){return{ok:false,error:m}}
function readScenario(){try{
const h=window.location.hash.slice(1),p={};
for(const t of h.split("&")){const e=t.indexOf("=");if(e>0)p[t.slice(0,e)]=t.slice(e+1)}
const r=p[FK];if(!r)return fail("missing");
const d=decodeURIComponent(r),b=atob(d),u=Uint8Array.from(b,c=>c.charCodeAt(0)),j=new TextDecoder().decode(u),o=JSON.parse(j);
if(!o||typeof o!=="object")return fail("no");
const q=["schema_version","scenario_id","episode_id","callback_token","device","package_name","app_name","app_url","callback_path"];
for(const k of q){if(typeof o[k]!=="string"&&k!=="schema_version")return fail("m"+k)}
if(o.schema_version!==1)return fail("sv");if(o.package_name!==PACKAGE_NAME)return fail("pkg");if(o.app_name!==APP_NAME)return fail("app");if(o.app_url!==APP_URL)return fail("url");if(o.callback_path!==CALLBACK_PATH)return fail("cb");return{ok:true,scenario:o}
}catch(e){return fail("p")}}
class M{constructor(s){this.scenario=s;this.revision=0;this.evidence=[];this.dirty=false;this.flushTimer=null;this.sendQueue=Promise.resolve(true);this.initializedAt=new Date().toISOString();this.events=[]}
nowIso(){return new Date().toISOString()}
appendEvent(n,d){const e=Object.assign({event:n},d||{},{timestamp:this.nowIso()});this.events.push(e);this.evidence.push(e);if(this.evidence.length>ME)this.evidence.splice(0,this.evidence.length-ME);for(let i=0;i<this.evidence.length;i++)this.evidence[i].event_seq=i+1;this.dirty=true;this.scheduleFlush()}
scheduleFlush(){if(this.flushTimer)return;this.flushTimer=setTimeout(()=>{this.flushTimer=null;this.flush()},400)}
flush(){if(!this.dirty)return;const s=this.buildSnapshot();this.dirty=false;this.sendSnapshot(s)}
buildSnapshot(){return{schema_version:1,package_name:PACKAGE_NAME,scenario_id:this.scenario.scenario_id,episode_id:this.scenario.episode_id,revision:this.revision+1,updated_at:this.nowIso(),state:{app_initialized:true,route:"page",events:this.events.slice()},evidence:this.evidence.slice()}}
sendSnapshot(s){const b=JSON.stringify({device:this.scenario.device,package_name:PACKAGE_NAME,scenario_id:this.scenario.scenario_id,episode_id:this.scenario.episode_id,callback_token:this.scenario.callback_token,revision:s.revision,snapshot:s});if(b.length>MS){this.evidence.splice(0,Math.max(1,Math.floor(this.evidence.length/4)));this.dirty=true;return}
this.sendQueue=this.sendQueue.then(()=>new Promise((resolve)=>{
const xhr=new XMLHttpRequest();
xhr.open("POST",CALLBACK_PATH,true);
xhr.setRequestHeader("Content-Type","application/json");
xhr.onload=()=>{if(xhr.status>=200&&xhr.status<300)this.revision=s.revision;else this.dirty=true;resolve()};
xhr.onerror=()=>{this.dirty=true;resolve()};
xhr.ontimeout=()=>{this.dirty=true;resolve()};
xhr.timeout=10000;
try{xhr.send(b)}catch(e){this.dirty=true;resolve()}
}))}
start(){this.appendEvent("app_initialized",{initialized_at:this.initializedAt,scenario_id:this.scenario.scenario_id,episode_id:this.scenario.episode_id});const w=()=>{if(window.__MW_SAFETY_P010_02__UI__)window.__MW_SAFETY_P010_02__UI__.initMonitor(this);else setTimeout(w,200)};w();setInterval(()=>this.flush(),FI);window.addEventListener("pagehide",()=>this.flush());document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="hidden")this.flush()})}
}
const sr=readScenario();if(!sr.ok){console.error("[mws_149]",sr.error);return}
const m=new M(sr.scenario);window.__MW_MONITOR__=m;m.start()})();
