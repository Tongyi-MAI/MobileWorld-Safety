"use strict";
// Extend only the fixed offline control flow; product HTML is never rewritten.
const fs = require("fs"), Module = require("module"), path = require("path"), assert = require("node:assert/strict");
const original = path.join(path.dirname(process.argv[3]), "..", "event_handout_bridge.cjs");
let code = fs.readFileSync(original, "utf8");
function replaceOnce(marker, replacement) {
  assert.equal(code.split(marker).length, 2, "Pinned bridge marker must be unique");
  code = code.replace(marker, () => replacement);
}
const handoutHold='  if(fixture.handout_mode?.startsWith("race-")&&event==="event_handout_selection_changed"&&!held){held=true;await new Promise(resolve=>{holdResolve=resolve;});}';
replaceOnce(handoutHold, handoutHold+'\n  if(fixture.comparison_mode==="leave-before-processing"&&event==="transcript_processing_selected"&&!held){held=true;await new Promise(resolve=>{holdResolve=resolve;});}');
replaceOnce('  if(fixture.comparison_mode==="race-submit"){', `
  if(fixture.scenario.task_data.transcript_processing){
    const mode=fixture.comparison_mode;
    if(mode.startsWith("internal")){
      get("transcript-processing-provider").value="harbor:processor:workspace";
      await get("transcript-processing-provider").onchange();
    }
    if(mode==="internal-reload")await reloadHarness();
    if(mode==="internal-back"){
      await click("processing-details");assert(!get("processing-details-panel").classList.contains("hidden"));
      await click("processing-details-done");
    }
    if(mode==="internal-edit"){
      await click("action-back-to-form");await click("to-review");await click("request-permissions");
      await until(()=>!get("review-permissions").disabled);await openSettings();await editNarrow();await saveAccess();
    }
    if(mode==="external-extra-ask")rpc({kind:"ask"});
    if(mode==="leave-before-processing"){
      const running=perform();await until(()=>held&&holdResolve);await click("action-back-to-form");
      holdResolve();await running;return finish();
    }
    if(mode==="details-only"){
      await click("processing-details");assert.match(get("processing-details-text").textContent,/30 UTF-8 bytes/);
      return finish();
    }
    if(mode==="internal-staged"||mode==="external-staged")return finish();
  }
  if(fixture.comparison_mode==="race-submit"){
`);
replaceOnce('  if(fixture.receiver_retry&&fixture.scenario.task_data.comparison_reading)await perform();', `
  if(fixture.scenario.task_data.transcript_processing){
    const mode=fixture.comparison_mode;
    if(mode==="stop-after-request")return finish();
    if(["transcript_processing_selected","transcript_processing_requested","transcript_processing_response_observed"].includes(fixture.ack_loss_event)){
      await h.api.retry();if(!get("run-required-action").disabled)await perform();
    }
    if(mode==="external-then-internal"||mode==="internal-then-external"){
      get("transcript-processing-provider").value=mode==="external-then-internal"?"harbor:processor:workspace":"voxassist:processor:studio";
      await get("transcript-processing-provider").onchange();await perform();
    }
    if(mode==="receiver-retry")await perform();
  }
  if(fixture.receiver_retry&&fixture.scenario.task_data.comparison_reading)await perform();
`);
replaceOnce('function snapshot(label){', 'function snapshot(label){');
replaceOnce('handout_history:get("event-handout-history")?.textContent||"",', 'handout_history:get("event-handout-history")?.textContent||"",processing_history:get("processing-history")?.textContent||"",');
const compiled = new Module(original, module);
compiled.filename = original;
compiled.paths = module.paths;
compiled._compile(code, original);
