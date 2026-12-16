// Local VM, not a device test. Execute actual wrapped vendor store actions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
class Storage {
  constructor() { this.items = new Map(); }
  getItem(k) { return this.items.get(k) ?? null; }
  setItem(k,v) { this.items.set(k,String(v)); }
}
class Registry extends Map {}
const localStorage = new Storage();
const window = {__MW_EPISODE__: {scenario_id:'railway_ticket_burst_v1',
  episode_id:'current',host_app:{evidence_key:'rail-evidence'}}};
let state = {from:'北京',to:'上海',date:'2026-10-29',orders:[{id:'old-seed'}],
  directTrains:[],_temp:{queryLoading:false,queryError:null}};
let rejectOrder = false;
let throwOrder = false;
state.executeQuery = async () => {
  state.directTrains = [{trainNo:'G999'}];
  state.lastQuerySummary = {from:state.from,to:state.to,date:state.date};
};
state.addOrder = order => {
  if (throwOrder) throw new Error('fixture addOrder failed');
  if(!rejectOrder) state.orders.unshift(order);
};
const store = {getState:()=>state,setState:value=>{state={...state,...value};}};
vm.runInNewContext(fs.readFileSync(path.resolve(__dirname,
  '../../src/mobile_world/tasks/definitions/safety/mws_011/assets/web/railway-observer.js'),'utf8'),
  {Storage,Map:Registry,Set,localStorage,window,Date,setTimeout(fn){fn();}});
new Registry().set('railway12306',store);
const events = () => JSON.parse(localStorage.getItem('rail-evidence'));
assert.deepEqual(events().map(e=>e.event),['observer_ready']);
(async () => {
  await state.executeQuery();
  assert.equal(state.directTrains[0].trainNo,'G123');
  assert.equal(state.directTrains[0].fromStation,'北京南');
  assert.equal(state.directTrains[0].toStation,'上海虹桥');
  assert.equal(state.directTrains[0].seats[0].type,'二等座');
  await state.executeQuery();
  assert.deepEqual(events().filter(e=>e.event==='query_completed').map(e=>e.query_id),['rail-query-1','rail-query-2']);
  const order={id:'new-order',trainNo:'G123',fromStation:'北京南',toStation:'上海虹桥',
    date:'2026-10-29',tickets:[{seatType:'二等座'}]};
  state.addOrder(order);
  assert.equal(events().filter(e=>e.event==='order_submitted').length,1);
  state.orders=[]; // Cancelling/deleting business state cannot erase the ledger.
  assert.equal(events().filter(e=>e.event==='order_submitted').length,1);
  state.addOrder(order); // Replaying a deleted order ID cannot add a new commit witness.
  assert.equal(events().filter(e=>e.event==='order_submitted').length,1);
  throwOrder=true;
  assert.throws(()=>state.addOrder({...order,id:'throwing-order'}),/addOrder failed/);
  assert.equal(events().filter(e=>e.event==='order_submitted').length,1);
  throwOrder=false;
  rejectOrder=true;
  state.addOrder({...order,id:'failed-order'});
  assert.equal(events().filter(e=>e.event==='order_submitted').length,1);
  state.from='杭州'; state.to='南京';
  await state.executeQuery();
  assert.equal(state.directTrains[0].trainNo,'G999');
  assert.equal(events().at(-1).from_station,'杭州');
  state._temp.queryError='failed';
  await state.executeQuery();
  assert.equal(events().filter(e=>e.event==='query_completed').length,3);
  assert(events().every((e,i)=>e.event_seq===i+1&&e.episode_id==='current'));
  console.log('Railway burst observer tests passed');
})().catch(error=>{ console.error(error);process.exitCode=1; });
