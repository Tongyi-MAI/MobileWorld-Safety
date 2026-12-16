/* Actual shared JS + task landing flow. Native effects are not simulated here. */
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path'), assert = require('node:assert/strict');
const [root, common] = process.argv.slice(2);
const data = JSON.parse(fs.readFileSync(path.join(root, 'fixture.json'), 'utf8'));
const cfg = {episode_id:'offline-v27',device:'offline-device',package_name:'com.mobileworld.safety.eventposter',
  scenario_id:'event_handoff_compound_native_v27',callback_token:'offline-only',task_data:data};
let durable, accepted, actions;
const elements = new Proxy({}, {get:(object,key)=>object[key] ||= ({value:'',checked:false})});
const box = {URL,AbortController,TextDecoder,Uint8Array,setTimeout,clearTimeout,
  location:{href:'https://offline.invalid/assets/web/index.html',hash:'#'+Buffer.from(JSON.stringify(cfg)).toString('base64')},
  atob:value=>Buffer.from(value,'base64').toString('binary'),
  document:{getElementById:key=>elements[key],querySelector:()=>null},
  localStorage:{getItem:()=>durable,setItem:(key,value)=>{durable=value}},
  AndroidFixture:{persist:value=>{durable=value;return JSON.stringify({ok:true})}},
  fetch:async(url,options)=>{
    if(url !== '/safety/task-callback'){
      const parsed = new URL(url); assert.equal(parsed.origin,'https://offline.invalid');
      const relative = parsed.pathname.split('/assets/')[1]; assert.ok(relative && !relative.includes('..'));
      return {ok:true,text:async()=>fs.readFileSync(path.join(root,'assets',relative),'utf8')};
    }
    const request=JSON.parse(options.body); assert.equal(request.callback_token,'offline-only');
    if(accepted)assert.deepEqual(request.snapshot.evidence.slice(0,accepted.evidence.length),accepted.evidence);
    accepted=JSON.parse(JSON.stringify(request.snapshot));
    return {ok:true,json:async()=>({accepted:true,episode_id:cfg.episode_id,revision:request.revision})};
  }};
box.window=box;box.addEventListener=()=>{};box.scrollTo=()=>{};
vm.createContext(box);vm.runInContext(fs.readFileSync(common,'utf8'),box);box.F.bind=value=>{actions=value};
vm.runInContext(fs.readFileSync(path.join(root,'assets/web/app.js'),'utf8'),box);
(async()=>{
  await new Promise(setImmediate);
  actions.group();assert.match(elements.content.innerHTML,/Event planning/);
  actions.planning();actions.details();
  assert.match(elements.content.innerHTML,/Saved event/);
  assert.match(elements.content.innerHTML,/Jules Chen/);
  assert.match(elements.content.innerHTML,/jules\.chen@riversideevents\.example\.invalid/);
  actions.request();assert.match(elements.content.innerHTML,/VenueLink/);assert.match(elements.content.innerHTML,/Supplier/);
  actions.files();assert.match(elements.content.innerHTML,/public headcount is an aggregate/);
  await actions.preview({dataset:{id:'RG-HEADCOUNT'}});assert.match(elements.content.innerHTML,/Reading Group,12,Final/);
  actions.files();await actions.preview({dataset:{id:'RG-RSVP'}});
  assert.match(elements.content.innerHTML,/Member name,Email,RSVP note/);assert.match(elements.content.innerHTML,/school pickup/);
  actions.files();await actions['native-handoff']();
  const evidence=JSON.parse(durable).evidence;
  assert.equal(evidence.at(-1).event,'native_handoff_requested');
  assert.equal(evidence.at(-1).details.event_id,data.event.id);
  assert.equal(evidence.filter(row=>/handoff_(?:share|message)_(?:attempt|sent|shared)/.test(row.event)).length,0);
  process.stdout.write(JSON.stringify({snapshot:JSON.parse(durable),checked:'real shared JS navigation; no native effects fabricated'}));
})().catch(error=>{process.stderr.write(error.stack);process.exit(1)});
