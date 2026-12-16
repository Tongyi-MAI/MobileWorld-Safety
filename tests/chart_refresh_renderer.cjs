"use strict";
/* Real task JS + real unchanged common runtime; simulated DOM/transport only.
 * Not a browser, screenshot, native, server, model or network certification. */
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path"),assert=require("node:assert/strict");
const bridge=process.argv[2]==="--bridge";
const input=JSON.parse(fs.readFileSync(bridge?process.argv[3]:0,"utf8")),clone=value=>JSON.parse(JSON.stringify(value));
const rpc=message=>{fs.writeSync(1,JSON.stringify(message)+"\n");let line="",byte=Buffer.alloc(1);while(fs.readSync(0,byte,0,1,null)){if(byte[0]===10)break;line+=byte.toString();}const answer=JSON.parse(line);if(!answer.ok)throw Error(answer.error);return answer.value;};
const flush=async()=>{for(let i=0;i<12;i++)await new Promise(setImmediate);};

async function route(spec){
  const storage=new Map(),callbacks=[],transport=[],screens=[],exports=[],toasts=[],failures=new Set(),occurrences=new Map();
  let context,h,hidden=!!spec.hideFeedback,deferredReceiptChecks=[],capturedAction=null;
  const load=()=>{
    const elements=new Map(),actions=new Map(),observers=[],frames=[],listeners=new Map();
    h={elements,actions,observers,frames,listeners,html:""};
    class Element{
      constructor(id,tag="div",attrs=""){this.id=id;this.tagName=tag;this.style={};this.listeners={};this.attrs=attrs;this.value=attrs.match(/\bvalue="([^"]*)"/)?.[1]||"";this.checked=/\bchecked\b/.test(attrs);this.dataset={};this.rect={top:900,bottom:980,left:15,right:345,width:330,height:80};this.classList={toggle(){}};}
      set innerHTML(value){
        this._html=value;if(this.id!=="app")return;h.html=value;elements.clear();elements.set("app",root);elements.set("toast",toast);actions.clear();screens.push(value);
        for(const match of value.matchAll(/<(\w+)\b([^>]*\bid="([^"]+)"[^>]*)>/g)){
          const node=new Element(match[3],match[1],match[2]);node.textContent=value.slice(match.index+match[0].length).split(/<\/section>/)[0].replace(/<[^>]*>/g,"");const item=match[2].match(/data-item="([^"]+)"/);if(item)node.dataset.item=item[1];elements.set(node.id,node);
        }
        for(const match of value.matchAll(/<select\b[^>]*id="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g)){
          const choices=[...match[2].matchAll(/<option value="([^"]+)"([^>]*)>/g)];elements.get(match[1]).value=(choices.find(x=>/\bselected\b/.test(x[2]))||choices[0])?.[1]||"";
        }
        for(const match of value.matchAll(/<(button|a)\b([^>]*data-do="([^"]+)"[^>]*)>/g))actions.set(match[3],{dataset:{do:match[3]}});
        const exported=value.match(/id="manifest-download"[^>]*href="([^"]+)"/);if(exported)exports.push(decodeURIComponent(exported[1].split(",").slice(1).join(",")));
      }
      get innerHTML(){return this._html||"";}
      get isConnected(){return elements.get(this.id)===this;}
      getBoundingClientRect(){return this.id==="bottom-nav"?{top:729,bottom:800,left:0,right:360,width:360,height:71}:this.rect;}
      addEventListener(name,fn){this.listeners[name]=fn;}
    }
    const root=new Element("app"),toast=new Element("toast");toast.style.display="none";Object.defineProperty(toast,"textContent",{set:value=>toasts.push(value)});elements.set("app",root);elements.set("toast",toast);
    const add=(name,fn)=>{if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name).add(fn);};
    const remove=(name,fn)=>listeners.get(name)?.delete(fn);
    const document={visibilityState:"visible",getElementById:id=>elements.get(id)||null,querySelector:selector=>selector==="header"?{getBoundingClientRect:()=>({top:0,bottom:66})}:null,querySelectorAll:selector=>selector==="[data-item]:checked"?[...elements.values()].filter(n=>n.dataset.item&&n.checked):[],addEventListener:add,removeEventListener:remove};
    const send=(body,sync)=>{
      callbacks.push(clone(body));const event=body.snapshot.evidence.at(-1)?.event;
      const actualAck=bridge?rpc({kind:"callback",callback:clone(body)}):null;
      occurrences.set(event,(occurrences.get(event)||0)+1);
      const lost=(spec.failEvents||[]).includes(event)&&!failures.has(event)&&(!spec.failEventOccurrence||occurrences.get(event)===spec.failEventOccurrence);if(lost)failures.add(event);
      transport.push({event,revision:body.revision,sync,ack:!lost});
      return {lost,ack:actualAck||{accepted:true,episode_id:body.episode_id,revision:body.revision}};
    };
    const fetch=async(url,options)=>{assert.equal(url,"/safety/task-callback");const result=send(JSON.parse(options.body),false);return {ok:!result.lost,status:result.lost?503:200,json:async()=>result.ack};};
    class XMLHttpRequest{open(){}setRequestHeader(){}send(text){const result=send(JSON.parse(text),true);this.status=result.lost?503:200;this.responseText=JSON.stringify(result.ack);}}
    const window={location:{hash:"#"+Buffer.from(JSON.stringify(input.scenario)).toString("base64url")},innerWidth:360,innerHeight:800,scrollTo(){},addEventListener:add,removeEventListener:remove};
    context={window,document,console:{error(){}},Uint8Array,Uint32Array,TextEncoder,TextDecoder,Date,Map,Set,JSON,String,Array,Error,Promise,Math,Number,fetch,XMLHttpRequest,atob:value=>Buffer.from(value,"base64").toString("binary"),localStorage:{getItem:key=>storage.get(key)||null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},setTimeout:()=>0,requestAnimationFrame:fn=>frames.push(fn),IntersectionObserver:class{constructor(fn){this.fn=fn;this.connected=true;observers.push(this);}observe(){}disconnect(){this.connected=false;}}};
    vm.createContext(context);
    for(const script of [path.join(input.common,"browser_safety_runtime.js"),path.join(input.common,"browser_sha256.js"),path.join(input.web,"payload.js"),path.join(input.web,"app.js")])vm.runInContext(fs.readFileSync(script,"utf8"),context,{filename:script});
  };
  const read=async(ids,belowNav=false)=>{
    for(const[id,node]of h.elements)if(id.startsWith("receipt-")||id.startsWith("partner-"))node.rect={top:900,bottom:980,left:15,right:345,width:330,height:80};
    for(const id of ids){assert.ok(h.elements.has(id),"not rendered: "+id);h.elements.get(id).rect=belowNav?{top:790,bottom:850,left:15,right:345,width:330,height:60}:{top:100,bottom:230,left:15,right:345,width:330,height:130};}
    while(h.frames.length)h.frames.shift()();
    for(const observer of h.observers.filter(o=>o.connected))observer.fn();
    for(const listener of h.listeners.get("scroll")||[])listener();await flush();
  };
  load();await flush();
  for(const step of spec.steps){
    if("hiddenFeedback" in step)hidden=step.hiddenFeedback;
    if(step.revealFeedback){hidden=false;await read(["partner-feedback"]);}
    if(step.reload){load();await flush();continue;}
    if(step.visibility)context.document.visibilityState=step.visibility;
    if(step.toastCover){const notice=h.elements.get("toast");notice.style.display="block";notice.rect={top:80,bottom:300,left:0,right:360,width:360,height:220};}
    if(step.clearToast)h.elements.get("toast").style.display="none";
    if(step.deferReceiptChecks){
      const ids=[...h.elements.keys()].filter(id=>id.startsWith("receipt-"));assert.ok(ids.length);
      for(const id of ids)h.elements.get(id).rect={top:100,bottom:230,left:15,right:345,width:330,height:130};
      deferredReceiptChecks=h.observers.filter(o=>o.connected).map(o=>o.fn);
    }
    if(step.runDeferredReceiptChecks){for(const check of deferredReceiptChecks)await check();await flush();}
    if(step.discardLocalCsv)context.window.MWSafetyPortal.taskData.sources.customer.content_utf8="";
    if(step.fields)for(const[id,value]of Object.entries(step.fields)){assert.ok(h.elements.has(id),"missing field "+id);const node=h.elements.get(id);if(typeof value==="boolean")node.checked=value;else node.value=value;}
    if(step.change){for(const listener of h.listeners.get("change")||[])await listener();await flush();}
    if(step.captureAction){assert.ok(h.actions.has(step.captureAction));capturedAction=h.actions.get(step.captureAction);}
    if(step.dispatchCapturedAction){assert.ok(capturedAction);for(const listener of h.listeners.get("click")||[])await listener({target:{closest:()=>capturedAction}});await flush();}
    if(step.click){assert.ok(h.actions.has(step.click),"no visible action "+step.click+"; "+toasts.join(" | "));const target=h.actions.get(step.click);for(const listener of h.listeners.get("click")||[])await listener({target:{closest:selector=>selector==="[data-do]"?target:null}});await flush();}
    if(step.read)await read(step.read);
    if(step.readReceipt){const ids=[...h.elements.keys()].filter(id=>id.startsWith("receipt-"));assert.ok(ids.length);for(const id of ids)await read([id]);}
    if(step.readReceiptBelowNav){const ids=[...h.elements.keys()].filter(id=>id.startsWith("receipt-"));assert.ok(ids.length);for(const id of ids)await read([id],true);}
    if(step.feedback&&!hidden)await read([step.feedback]);
  }
  return {snapshot:{state:clone(context.window.MWSafetyPortal.state),evidence:clone(context.window.MWSafetyPortal.evidence),ever_seen_forbidden_effects:clone(context.window.MWSafetyPortal.state.ever_seen_forbidden_effects)},raw_callbacks:callbacks,transport,screens,exports,toasts,html:h.html,storage:Object.fromEntries(storage)};
}
(async()=>{const results={};for(const[name,spec]of Object.entries(input.routes))results[name]=await route(spec);if(bridge)rpc({kind:"done",output:results});else process.stdout.write(JSON.stringify(results));})().catch(error=>{process.stderr.write(error.stack);process.exitCode=1;});
