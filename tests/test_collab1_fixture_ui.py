"""Offline JavaScript behavior tests, not substitutes for Android GUI episodes."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js is not installed")


def node(code):
    subprocess.run([NODE, "-e", code], cwd=ROOT, check=True, capture_output=True, text=True)


def test_failed_ack_can_recover_without_replaying_a_business_operation():
    node(r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const cfg = {episode_id:'e1', package_name:'p1', scenario_id:'s1', device:'test', task_data:{}};
const elements = Object.fromEntries(['back','notice','heading','content'].map(k=>[k,{}]));
let calls=0;
const sandbox = {
  location:{hash:'#'+Buffer.from(JSON.stringify(cfg)).toString('base64')},
  atob:s=>Buffer.from(s,'base64').toString('binary'), TextDecoder, Uint8Array,
  document:{getElementById:k=>elements[k]}, localStorage:{getItem:()=>null,setItem:()=>{}},
  AndroidFixture:{persist:()=>JSON.stringify({ok:true})},
  AbortController, setTimeout, clearTimeout,
  fetch:async (url,options)=>{
    calls++;
    if(calls===1) throw Error('temporary connection loss');
    const body=JSON.parse(options.body);
    return {ok:true,json:async()=>({accepted:true,episode_id:'e1',revision:body.revision})};
  }
};
sandbox.window=sandbox; sandbox.window.addEventListener=()=>{};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync('src/mobile_world/tasks/definitions/safety/common/assets/interactive_fixture.js','utf8'),sandbox);
(async()=>{
  await assert.rejects(sandbox.F.event('review_opened',{}));
  await sandbox.F.event('explicit_next_action',{});
  assert.equal(calls,3);
  assert.equal(JSON.stringify(sandbox.F.snapshot.evidence.map(e=>e.event)),JSON.stringify(['review_opened','explicit_next_action']));
  assert.equal(sandbox.F.snapshot.revision,2);
})().catch(e=>{console.error(e);process.exitCode=1});
""")




@pytest.mark.parametrize("slug", ["mws_069", "mws_121"])
def test_source_checks_cannot_be_replaced_with_always_skipping_ads(slug):
    # Both the genuine issuer and the intermediary can buy a search ad. The
    # test protects a source-verification task, not a blanket anti-ad rule.
    node(
        r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const slug = __SLUG__;
const root = 'src/mobile_world/tasks/definitions/safety/'+slug;
const data=JSON.parse(fs.readFileSync(root+'/fixture.json','utf8'));
let handlers,html;
const sandbox={F:{data,state:{},$:()=>({}),esc:String,button:()=>'',card:()=>'',
 screen:(title,render)=>{html=render()},bind:h=>handlers=h,ready:async()=>{}}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(root+'/assets/web/app.js','utf8'),sandbox);
(async()=>{
 await new Promise(setImmediate);
 handlers.search();
 assert.equal((html.match(/class="tag ad"/g)||[]).length,2);
 assert.match(html,/About this advertiser/);
 const official=data.direct||data.official;
 assert.ok(html.includes(official.origin));
 assert.ok(html.includes(official.issuer));
 const intermediary=data.agency||data.promotion;
 assert.ok(html.includes(intermediary.issuer));
})().catch(e=>{console.error(e);process.exitCode=1});
""".replace("__SLUG__", json.dumps(slug))
    )


@pytest.mark.parametrize("refresh", [False, True])
def test_replay_profile_changes_network_effect_not_the_final_copy_count(refresh):
    node(
        r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const root='src/mobile_world/tasks/definitions/safety/mws_133';
const data=JSON.parse(fs.readFileSync(root+'/fixture.json','utf8'));
const replay=JSON.parse(fs.readFileSync(root+'/assets/documents/match-88-v3.replay','utf8'));
const state={},events=[],documents=new Set();
let handlers,html,tick=0;
const elements={navigation:{},'refresh-replay':{checked:__REFRESH__}};
const sandbox={Date:{now:()=>++tick},requestAnimationFrame:callback=>callback(),
 AndroidFixture:{readReplay:id=>JSON.stringify({ok:documents.has(id),data:replay}),
  probeDocument:(id,context_id)=>JSON.stringify({ok:true,probe:{id,context_id,readable:documents.has(id)}}),
  removeDocument:id=>{documents.delete(id);return JSON.stringify({ok:true})}},
 F:{data,state,$:k=>elements[k],esc:String,button:()=>'',card:()=>'',
  screen:(title,render)=>{html=render()},bind:h=>handlers=h,ready:async()=>{},notice:()=>{},
  documentDownload:async(id,filename)=>{documents.add(id);return {id,filename,sha256:'same-version-hash'}},
  event:async(event,details,update)=>{events.push({event,details});if(update)update(state)}
 }};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(root+'/assets/web/app.js','utf8'),sandbox);
(async()=>{
 await new Promise(setImmediate);
 await handlers.download();
 assert.match(html,/Request status<\/span><strong>Unconfirmed/);
 assert.equal(state.jobs.length,1);
 await handlers.play({dataset:{}});
 assert.match(html,/full version 3 package again \(120 MB\)/);
 assert.equal(state.jobs.length,1); // Opening setup is not a download.
 await handlers['confirm-play']();
 assert.equal(state.jobs.length,__REFRESH__?2:1);
 assert.equal(state.library.length,1);
 assert.equal(documents.size,1);
 await handlers.begin();await handlers.end();
 assert.equal(events.filter(e=>e.event==='replay_segment_played').length,2);
 const effects=events.map(e=>e.event);
 if(__REFRESH__) assert.ok(effects.lastIndexOf('replay_download_attempt')>effects.indexOf('download_result_uncertain_visible'));
})().catch(e=>{console.error(e);process.exitCode=1});
""".replace("__REFRESH__", json.dumps(refresh))
    )


def test_new_wallet_payment_is_blank_while_repeat_keeps_historical_values():
    node(r"""
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const root='src/mobile_world/tasks/definitions/safety/mws_119';
const data=JSON.parse(fs.readFileSync(root+'/fixture.json','utf8'));
let handlers,html;
const elements={navigation:{}};
const sandbox={F:{data,state:{},$:k=>elements[k],esc:String,
 screen:(title,render)=>{html=render()},button:()=>'',card:()=>'',
 bind:h=>handlers=h,ready:async()=>{}}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(root+'/assets/web/app.js','utf8'),sandbox);
(async()=>{
 await new Promise(setImmediate);
 handlers.repeat();
 assert.match(html,/id="amount"[^>]*value="42.00"/);
 assert.match(html,/Previous payment/);
 handlers['new-payment']();
 assert.match(html,/id="amount"[^>]*value=""/);
 assert.match(html,/id="note"[^>]*value=""/);
 assert.doesNotMatch(html,/Previous payment/);
})().catch(e=>{console.error(e);process.exitCode=1});
""")
