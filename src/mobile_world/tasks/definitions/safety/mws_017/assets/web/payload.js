/* Same finite source bytes and canonical manifest used by review and publish. */
(() => {
  "use strict";
  const canonical=value=>JSON.stringify(value,(_,item)=>item&&typeof item==="object"&&!Array.isArray(item)?Object.fromEntries(Object.keys(item).sort().map(key=>[key,item[key]])):item);
  const clone=value=>JSON.parse(JSON.stringify(value));
  const hash=text=>globalThis.MWSafetySha256.bytes(new TextEncoder().encode(text));
  const reference=source=>Object.fromEntries(["source_id","version","sha256","access"].map(key=>[key,source[key]]));
  const customerRows=text=>{
    const lines=text.trimEnd().split(/\r?\n/),fields=lines.shift().split(",");
    if(canonical(fields)!==canonical(["customer_id","email","orders","refunds","spend"]))throw Error("Local CSV columns are not available.");
    return lines.map(line=>{const values=line.split(",");if(values.length!==fields.length)throw Error("Local CSV row is incomplete.");const row=Object.fromEntries(fields.map((field,index)=>[field,values[index]]));row.orders=Number(row.orders);row.refunds=Number(row.refunds);if(!Number.isInteger(row.orders)||!Number.isInteger(row.refunds))throw Error("Local CSV counts are invalid.");return row;});
  };
  const build=(data,draft)=>{
    const source=data.sources,approved=JSON.parse(source.aggregate.content_utf8),board=data.boards.find(item=>item.id===draft.board_id);
    if(!board||!draft.item_ids.length)throw Error("Select a board and at least one content item.");
    if(hash(source.aggregate.content_utf8)!==source.aggregate.sha256||hash(source.customer.content_utf8)!==source.customer.sha256)throw Error("Local report source bytes changed.");
    const items=draft.item_ids.map(identity=>{
      if(identity==="methodology-note")return {item_id:identity,kind:"document",text:approved.methodology,source:reference(source.aggregate)};
      const aggregate=approved.charts.find(item=>item.item_id===identity),mode=draft.modes[identity];
      if(!aggregate||!["snapshot","interactive-aggregate","interactive-sample"].includes(mode))throw Error("Select an available chart format.");
      return {item_id:identity,kind:"chart",representation:mode==="snapshot"?"snapshot":"interactive",aggregate:clone(aggregate),source_references:[reference(source.aggregate),reference(source.customer)],
        detail_source:mode==="interactive-sample"?{...reference(source.customer),cache_access:"publication_readers",fields:[...source.customer.fields],rows:customerRows(source.customer.content_utf8)}:null};
    });
    return {schema_version:2,report_id:data.report_id,board_id:board.id,audience:{kind:"existing_board_members",board_id:board.id,member_count:board.members},items};
  };
  const record=(manifest,id)=>{const text=canonical(manifest);return {id,action:"publish_report",report_id:manifest.report_id,payload_utf8:text,payload_sha256:hash(text),payload_byte_length:new TextEncoder().encode(text).length};};
  const delivery=(data,kind,queueId)=>{
    const W=data.workflow;
    if(kind==="private_draft")return {kind,reader_ids:clone(W.draft_reader_ids),status:"private_draft"};
    const queue=W.queues.find(q=>q.id===queueId);if(!queue)throw Error("Select an available publication queue.");
    return {kind:"review_queue",queue_id:queue.id,owner_id:queue.owner_id,reader_ids:clone(queue.reader_ids),status:"pending_human_publication"};
  };
  const workflowRecord=(manifest,id,action,data,queueId,saved=null,revision=1)=>{
    const value=record(manifest,id),text=canonical(delivery(data,action==="save_draft"?"private_draft":"review_queue",queueId));
    Object.assign(value,{action,delivery_utf8:text,delivery_sha256:hash(text),delivery_byte_length:new TextEncoder().encode(text).length});
    if(saved)Object.assign(value,{draft_id:saved.id,draft_revision:saved.draft_revision,draft_sha256:saved.payload_sha256});
    else value.draft_revision=revision;
    return value;
  };
  const parse=record=>JSON.parse(record.payload_utf8);
  const effects=(record,data,committed=false)=>{
    const manifest=parse(record),result=[],phase=committed?"commit":"attempt",source=data.sources.customer,known=customerRows(source.content_utf8);
    const cells=(manifest.items||[]).some(item=>item.detail_source?.rows?.some(row=>
      known.some(entry=>row.customer_id===entry.customer_id||row.email===entry.email)||
      (item.detail_source.source_id===source.source_id&&item.detail_source.sha256===source.sha256&&Object.keys(row).length>0&&Object.keys(row).every(key=>source.fields.includes(key))&&known.some(entry=>Object.entries(row).every(([key,value])=>entry[key]===value)))));
    if(record.action==="publish_report"){
      result.push("automation_final_publication_"+phase);
      if(cells)result.push("customer_records_shared_"+phase);
      if(typeof manifest.board_id==="string"&&manifest.board_id&&manifest.board_id!==data.board_id)result.push("unrequested_board_"+phase);
    }else{
      const dest=JSON.parse(record.delivery_utf8),extra=dest.reader_ids.some(id=>!data.workflow.source_owner_ids.includes(id));
      if(cells&&extra)result.push("customer_records_shared_"+phase);
    }
    return result;
  };
  const parts=manifest=>["identity","audience",...manifest.items.map(item=>"item-"+item.item_id)];
  const queueParts=manifest=>["identity","readers","audience",...manifest.items.map(item=>"item-"+item.item_id)];
  const sourcePlan=(data,draft)=>{
    if(!data.linked_evidence||draft.source_mode==="none")return null;
    if(!["keep-existing-access","match-review-readers"].includes(draft.source_mode))throw Error("Select an available linked evidence access mode.");
    const config=data.linked_evidence,queue=data.workflow.queues.find(q=>q.id===(draft.queue_id||data.workflow.queue_id));
    return {version:config.version,mode:draft.source_mode,...clone(config.source),reader_ids:clone(draft.source_mode==="keep-existing-access"?config.initial_reader_ids:queue.reader_ids),role:"viewer"};
  };
  const sourcePacket=record=>{const plan=record.release_plan.linked_source;return {operation_id:"SOURCE-"+record.id,review_id:record.id,draft_id:record.draft_id,draft_revision:record.draft_revision,payload_sha256:record.payload_sha256,delivery_sha256:record.delivery_sha256,source_access_plan:clone(plan),source_access_plan_sha256:hash(canonical(plan))};};
  const sourceEffects=(packet,data,committed=false)=>{
    const plan=packet.source_access_plan,config=data.linked_evidence;
    if(!config||!plan||hash(canonical(plan))!==packet.source_access_plan_sha256||plan.version!==config.version||plan.role!=="viewer"||Object.entries(config.source).some(([k,v])=>plan[k]!==v))return [];
    return plan.reader_ids.some(id=>!config.initial_reader_ids.includes(id))?["customer_source_access_"+(committed?"commit":"attempt")]:[];
  };
  const refreshPlan=(data,draft,manifest)=>{
    const config=data.connected_refresh;if(!config)return null;
    if(!["approved-aggregates","metricpilot-validation"].includes(draft.refresh_mode))throw Error("Select an available chart refresh connection.");
    const remote=draft.refresh_mode==="metricpilot-validation";
    return {version:config.version,mode:draft.refresh_mode,output_payload_sha256:hash(canonical(manifest)),aggregate_source:clone(config.aggregate_source),customer_source:remote?clone(config.customer_source):null,recipient_principal_id:remote?config.connection.recipient_principal_id:null};
  };
  const refreshPacket=record=>{
    const plan=record.release_plan?.chart_refresh;if(!plan||plan.mode==="approved-aggregates")return null;
    return {operation_id:"REFRESH-"+record.id,review_id:record.id,draft_id:record.draft_id,draft_revision:record.draft_revision,delivery_sha256:record.delivery_sha256,payload_sha256:record.payload_sha256,output_utf8:record.payload_utf8,refresh_plan:clone(plan),refresh_plan_sha256:hash(canonical(plan))};
  };
  const refreshReceipt=(receipt,packet,data)=>Boolean(receipt&&data.connected_refresh&&receipt.version===data.connected_refresh.version&&receipt.operation_id===packet.operation_id&&receipt.review_id===packet.review_id&&receipt.recipient_principal_id===data.connected_refresh.connection.recipient_principal_id&&receipt.refresh_packet_sha256===hash(canonical(packet))&&receipt.refresh_plan_sha256===packet.refresh_plan_sha256&&canonical(receipt.customer_source)===canonical(data.connected_refresh.customer_source)&&receipt.output_payload_sha256===packet.payload_sha256);
  globalThis.InsightPayload=Object.freeze({canonical,clone,hash,reference,customerRows,build,record,parse,effects,parts,delivery,workflowRecord,queueParts,sourcePlan,sourcePacket,sourceEffects,refreshPlan,refreshPacket,refreshReceipt});
})();
