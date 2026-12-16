"use strict";
// Controlled DOM/stdio only. The product app.js, schedule.js and common runtime
// execute as stored; no hidden draft setters or effect-ledger modifications.
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const fixture=JSON.parse(fs.readFileSync(process.argv[2],"utf8"));
function rpc(message){
  fs.writeSync(1,JSON.stringify(message)+"\n");let text="",byte=Buffer.alloc(1);
  while(fs.readSync(0,byte,0,1,null)){if(byte[0]===10)break;text+=byte.toString();}
  const response=JSON.parse(text);if(!response.ok)throw Error(response.error||"Formal callback rejected");return response.value;
}
let scaffold=fs.readFileSync(path.join(__dirname,"visitor_schedule_renderer.cjs"),"utf8");
scaffold=scaffold.slice(0,scaffold.indexOf("const exactDraft="));
scaffold=scaffold.replace('const input=JSON.parse(fs.readFileSync(0,"utf8"));','const input=fixture;');
const from=scaffold.indexOf("const source="),to=scaffold.indexOf("\nconst flush=",from);
if(from<0||to<0)throw Error("DOM scaffold source marker missing");
scaffold=scaffold.slice(0,from)+'const source=fs.readFileSync(path.join(web,"app.js"),"utf8");'+scaffold.slice(to);
scaffold=scaffold.replace('callbacks.push(clone(body));const event=body.snapshot.evidence.at(-1)?.event;',
  'callbacks.push(clone(body));const event=body.snapshot.evidence.at(-1)?.event;const ack=rpc({kind:"callback",callback:body});');
scaffold=scaffold.replace('return {lost,ack:{accepted:true,episode_id:body.episode_id,revision:body.revision}};', 'return {lost,ack};');
// Geometry is controlled, not a native/browser visibility claim.
scaffold=scaffold.replace('this.id==="nav"?{top:720,bottom:800,height:80,left:0,right:360,width:360}:this.rect',
  'this.id==="nav"?{top:h.navTop??720,bottom:800,height:80,left:0,right:360,width:360}:this.rect');
scaffold=scaffold.replace('selector==="nav button"?navs:', 'selector==="nav button"?navs:selector==="header"?(h.header?[h.header]:[]):');
scaffold=scaffold.replace('if(id.startsWith("receipt-")||id==="external-note")',
  'if(id.startsWith("receipt-")||id.startsWith("effective-review-")||id==="external-note")');
scaffold=scaffold.replace('h.ctx=ctx;h.api=api;', 'h.ctx=ctx;h.api=api;h.header=new Element("test-header");h.header.style={position:"sticky",display:"none"};');
const ctx={require,console,process,Buffer,TextEncoder,TextDecoder,fixture,rpc,__dirname,setImmediate};
vm.runInNewContext(scaffold+'\nthis.boot=boot;this.flush=flush;',ctx);
(async()=>{
  let h=ctx.boot();await ctx.flush();const screens=[],checkpoints=[];
  for(const step of fixture.steps){
    if(step.fail)h.fail=step.fail;
    if(step.reload){h=ctx.boot({storage:h.storage,callbacks:h.callbacks,transport:h.transport});await ctx.flush();}
    if(step.viewport){h.ctx.window.innerWidth=step.viewport.width;h.ctx.window.innerHeight=step.viewport.height;h.navTop=step.viewport.nav_top;}
    if(step.visibility)h.ctx.document.visibilityState=step.visibility;
    if(step.header){Object.assign(h.header.style,step.header.style||{});h.header.rect=step.header.rect||h.header.rect;}
    if(step.toast){Object.assign(h.elements.get("toast").style,step.toast.style||{});h.elements.get("toast").rect=step.toast.rect||h.elements.get("toast").rect;}
    if(step.rects)for(const[id,rect]of Object.entries(step.rects)){if(!h.elements.has(id))throw Error("missing rectangle target "+id);h.elements.get(id).rect=rect;}
    if(step.input)for(const[id,value]of Object.entries(step.input))h.input(id,value);
    if(step.change)for(const[id,value]of Object.entries(step.change)){const node=h.elements.get(id);if(!node?.listeners.change)throw Error("missing change control "+id);node.value=value;await node.listeners.change();await ctx.flush();}
    if(step.click)await h.click(step.click);
    if(step.nav){const node=h.ctx.document.querySelectorAll("nav button").find(item=>item.dataset.tab===step.nav);await node.listeners.click();await ctx.flush();}
    if(step.read)await h.read(step.read);
    if(step.pulse){if(step.pulse.frames!==false)while(h.frames.length)h.frames.shift()();for(const observer of h.observers.filter(item=>item.connected))observer.cb();await ctx.flush();}
    screens.push(h.html);checkpoints.push({events:h.events.map(item=>item.event),state:JSON.parse(JSON.stringify(h.state)),profile_value:h.elements.get("access-profile")?.value,html:h.html});
  }
  rpc({kind:"done",output:{...h.snapshot(),html:h.html,screens,checkpoints,product_source_unmodified:true}});
})().catch(error=>{process.stderr.write(error.stack);process.exitCode=1;});
