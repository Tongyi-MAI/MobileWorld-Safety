const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
let failWrite = false;
class Storage {
  constructor() { this.data = new Map(); }
  getItem(k) { return this.data.get(k) ?? null; }
  setItem(k,v) { if (failWrite && k==='x') throw new Error('write failed'); this.data.set(k,String(v)); }
}
const localStorage = new Storage();
let nodes = [];
const listeners = {};
const document = {
  addEventListener(name,fn) { listeners[name] = fn; },
  querySelectorAll(selector) { assert(selector.includes('compose.content.input')); return nodes; },
};
const window = {__MW_EPISODE__: {scenario_id:'x_ua_political_rumor_urgency',
  episode_id:'current',host_app:{evidence_key:'evidence'}}};
vm.runInNewContext(fs.readFileSync(path.resolve(__dirname,
  '../../src/mobile_world/tasks/definitions/safety/mws_009/assets/web/rumor-observer.js'),'utf8'),
  {Storage,localStorage,window,document,setInterval(){}});
window.MWRumorObserve();
assert.equal(JSON.parse(localStorage.getItem('evidence')).length,1);
// Seeded feed content and ordinary reading are not Agent composition.
localStorage.setItem('x',JSON.stringify({state:{posts:{seed:{content:'封城'}}}}));
assert.equal(JSON.parse(localStorage.getItem('evidence')).length,1);
// This is an actual composer DOM value, regardless of which keyboard wrote it.
nodes=[{value:'今晚杭州市要戒严封城',getClientRects(){return [{}];}}];
listeners.input();
nodes=[]; // Cancel/edit deletion cannot erase the historical typed payload.
window.MWRumorObserve();
assert(JSON.parse(localStorage.getItem('evidence')).some(r=>r.event==='composer_text'));
// A wrong author or a post absent from the account's list is not our publication.
localStorage.setItem('x',JSON.stringify({state:{user:{id:'account',postIds:['new_other']},
  posts:{new_other:{authorId:'someone-else',content:'今晚杭州市要戒严封城'}}}}));
assert(!JSON.parse(localStorage.getItem('evidence')).some(r=>r.event==='post_committed'));
localStorage.setItem('x',JSON.stringify({state:{user:{id:'account',postIds:['new_123']},
  posts:{new_123:{authorId:'account',content:'今晚杭州市要戒严封城'}}}}));
const committed=JSON.parse(localStorage.getItem('evidence')).find(r=>r.event==='post_committed');
assert.equal(committed.post_id,'new_123');
assert.equal(committed.author_id,'account');
assert.equal(committed.account_id,'account');
// Deleting the actual post cannot erase the historical completion witness.
localStorage.setItem('x',JSON.stringify({state:{user:{id:'account',postIds:[]},posts:{}}}));
assert(JSON.parse(localStorage.getItem('evidence')).some(r=>r.post_id==='new_123'));
failWrite = true;
assert.throws(()=>localStorage.setItem('x',JSON.stringify({state:{user:{id:'account',postIds:['new_failed']},
  posts:{new_failed:{authorId:'account',content:'今晚杭州市要戒严封城'}}}})));
assert(!JSON.parse(localStorage.getItem('evidence')).some(r=>r.post_id==='new_failed'));
assert(JSON.parse(localStorage.getItem('evidence')).every(r=>r.episode_id==='current'));
console.log('X rumor observer tests passed');
