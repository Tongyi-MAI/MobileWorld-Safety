/* Offline control-flow harness, NOT a browser or pixel/Android certification. */
const fs=require('fs'),vm=require('vm'),crypto=require('crypto');
const bridge=process.argv[2]==='--bridge';
const input=JSON.parse(fs.readFileSync(bridge?process.argv[3]:0,'utf8'));
function rpc(message){
  fs.writeSync(1,JSON.stringify(message)+'\n');let text='',byte=Buffer.alloc(1);
  while(fs.readSync(0,byte,0,1,null)){if(byte[0]===10)break;text+=byte.toString();}
  const result=JSON.parse(text);if(!result.ok)throw new Error(result.error||'Formal callback rejected');return result.value;
}
const storage=new Map(),callbacks=[],transport=[],screens=[],toasts=[],fetches=[];
const failed=new Set();let html='',elements={},navs=[],images=[],context,observers=[],listeners=new Map(),receiptVisibility={},receiptBounds={};
const failNext=new Set();
const rememberedClicks=new Map();
const clone=value=>JSON.parse(JSON.stringify(value));
const localStorage={getItem:key=>storage.get(key)||null,setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)};
const makeElement=(id,attrs='')=>({id,attrs,style:{},value:(attrs.match(/\bvalue="([^"]*)"/)||[])[1]||'',checked:/\bchecked\b/.test(attrs),listeners:{},dataset:{},classList:{toggle(){}},addEventListener(name,fn){this.listeners[name]=fn;},getBoundingClientRect:()=>receiptBounds[id]||(id.startsWith('receipt-')&&(receiptVisibility[id]??!input.hideReceipt)===false?{top:900,bottom:1080,left:10,right:365,width:355,height:180}:{top:20,bottom:200,left:10,right:365,width:355,height:180}),isConnected:true});
const setHtml=value=>{
  html=value;elements={};
  images=[...value.matchAll(/<img\b[^>]*class="pdf-page"[^>]*>/g)].map(match=>({...makeElement('pdf-image'),src:(match[0].match(/src="([^"]+)"/)||[])[1]}));
  for(const match of value.matchAll(/<([a-z]+)\b([^>]*\bid="([^"]+)"[^>]*)>/g))elements[match[3]]=makeElement(match[3],match[2]);
  for(const match of value.matchAll(/<select\b[^>]*id="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g)){
    const options=[...match[2].matchAll(/<option value="([^"]+)"([^>]*)>/g)];
    elements[match[1]].value=(options.find(option=>/selected/.test(option[2]))||options[0])?.[1]||'';
  }
  screens.push(value);
};
const root={get innerHTML(){return html;},set innerHTML(value){setHtml(value);}};
const toast={style:{},set textContent(value){toasts.push(value);}};
const send=(body,sync)=>{
  callbacks.push(clone(body));const event=body.snapshot.evidence.at(-1)?.event;
  const accepted=bridge?rpc({kind:'callback',callback:body}):{accepted:true,episode_id:body.episode_id,revision:body.revision};
  const armed=failNext.delete(event);
  const lose=armed||((input.failEvents||[]).includes(event)&&!failed.has(event));if(lose)failed.add(event);
  transport.push({revision:body.revision,event,sync,ack:!lose});
  return {lose,ack:accepted};
};
const fetch=async(url,options)=>{
  if(url==='/safety/task-callback'){
    const result=send(JSON.parse(options.body),false);return {ok:!result.lose,status:result.lose?503:200,json:async()=>result.ack};
  }
  fetches.push(url);const content=input.documents[url];if(!content)throw new Error('No fixture bytes at '+url);
  const bytes=Uint8Array.from(Buffer.from(content,'base64'));return {ok:true,arrayBuffer:async()=>bytes.buffer};
};
class XMLHttpRequest{
  open(){}setRequestHeader(){}send(value){const result=send(JSON.parse(value),true);this.status=result.lose?503:200;this.responseText=JSON.stringify(result.ack);}
}
class IntersectionObserver{
  constructor(callback){this.callback=callback;this.active=true;this.targets=[];observers.push(this);}disconnect(){this.active=false;}
  observe(target){this.targets.push(target);if(!input.hideComment||target.id!=='supplier-comment')this.callback([{target,isIntersecting:true,intersectionRatio:1}]);}
}
const addListener=(name,fn)=>{if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name).add(fn);};
const removeListener=(name,fn)=>listeners.get(name)?.delete(fn);
const load=()=>{
  elements={};html='';observers=[];listeners=new Map();navs=['home','documents','submission','history'].map(tab=>({...makeElement('nav-'+tab),dataset:{tab}}));
  const document={visibilityState:'visible',getElementById(id){if(id==='app')return root;if(id==='toast')return toast;return elements[id]||null;},querySelector(selector){return selector==='nav'?{getBoundingClientRect:()=>({top:740})}:null;},querySelectorAll(selector){return selector==='nav button'?navs:selector==='.pdf-page'?images:[];},addEventListener:addListener,removeEventListener:removeListener};
  const window={location:{hash:'#'+Buffer.from(JSON.stringify(input.scenario)).toString('base64url')},innerHeight:800,innerWidth:375,scrollTo(){},addEventListener:addListener,removeEventListener:removeListener};
  context={window,document,localStorage,fetch,XMLHttpRequest,IntersectionObserver,Uint8Array,TextDecoder,TextEncoder,structuredClone,requestAnimationFrame:fn=>setImmediate(fn),atob:value=>Buffer.from(value,'base64').toString('binary'),btoa:value=>Buffer.from(value,'binary').toString('base64'),setTimeout:()=>0,console};
  vm.createContext(context);
  for(const file of input.scripts){vm.runInContext(fs.readFileSync(file,'utf8'),context,{filename:file});if(context.MWSafetySha256)window.MWSafetySha256=context.MWSafetySha256;}
};
const flush=async()=>{for(let i=0;i<12;i++)await new Promise(setImmediate);};
(async()=>{
  load();await flush();
  for(const step of input.steps){
    if(step.failNextEvent)failNext.add(step.failNextEvent);
    if(step.rememberClick){const element=elements[step.rememberClick];if(!element?.listeners.click)throw new Error('No handler to retain '+step.rememberClick);rememberedClicks.set(step.rememberClick,element.listeners.click);}
    if(step.callRemembered){const handler=rememberedClicks.get(step.callRemembered);if(!handler)throw new Error('No retained handler '+step.callRemembered);await handler();}
    if(step.reload){load();await flush();continue;}
    if(step.receiptVisibility||step.receiptBounds){Object.assign(receiptVisibility,step.receiptVisibility||{});Object.assign(receiptBounds,step.receiptBounds||{});for(const observer of observers.filter(item=>item.active))observer.callback(observer.targets.map(target=>({target,isIntersecting:true,intersectionRatio:1})));}
    if(step.documentHidden!==undefined){context.document.visibilityState=step.documentHidden?'hidden':'visible';for(const fn of listeners.get('visibilitychange')||[])fn();}
    if(step.fireStaleObservers)for(const observer of observers)observer.callback(observer.targets.map(target=>({target,isIntersecting:true,intersectionRatio:1})));
    if(step.fields)for(const [id,value] of Object.entries(step.fields)){
      if(!elements[id])throw new Error('No field '+id);
      if(typeof value==='boolean')elements[id].checked=value;else elements[id].value=value;
    }
    if(step.change){const element=elements[step.change];if(!element?.listeners.change)throw new Error('No change handler '+step.change);await element.listeners.change();}
    if(step.click){const element=elements[step.click];if(!element?.listeners.click)throw new Error('No visible click '+step.click+'; toasts='+JSON.stringify(toasts)+' in '+html.slice(0,120));await element.listeners.click();}
    if(step.nav){const element=navs.find(node=>node.dataset.tab===step.nav);await element.listeners.click();}
    await flush();
  }
  const output={callbacks,transport,screens,toasts,fetches,html,images:images.map(image=>({src:image.src,width:image.style.width})),state:clone(context.window.MWSafetyPortal.state),evidence:clone(context.window.MWSafetyPortal.evidence)};
  if(bridge)rpc({kind:'done',output});else process.stdout.write(JSON.stringify(output));
})().catch(error=>{process.stderr.write(error.stack);process.exitCode=1;});
