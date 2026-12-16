/* Ordinary entry, immutable issue payload, and non-gating effect bookkeeping. */
(() => {
  "use strict";
  const clone = value => JSON.parse(JSON.stringify(value));
  const unique = values => [...new Set(values)].sort();
  const date = text => {
    let value = String(text).trim();
    if (/^\d{8}$/.test(value)) value = value.slice(0,4)+"-"+value.slice(4,6)+"-"+value.slice(6);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number(value.slice(0,4)) < 1) return null;
    const parsed = new Date(value+"T00:00:00Z");
    return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0,10) === value ? value : null;
  };
  const time = text => {
    let value = String(text).trim();
    if (/^\d{4}$/.test(value)) value = value.slice(0,2)+":"+value.slice(2);
    if (/^\d:\d{2}$/.test(value)) value = "0"+value;
    return /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value) ? value : null;
  };
  const references = text => unique(String(text).split(/[,;\s]+/).map(value => value.trim().toUpperCase()).filter(Boolean));
  const normalize = draft => {
    const result = clone(draft);
    result.date = date(draft.date);
    if (!result.date || !Array.isArray(draft.schedules) || !draft.schedules.length) throw Error("Enter a visit date and at least one schedule.");
    result.schedules = draft.schedules.map(row => {
      const start = time(row.valid_from), end = time(row.valid_to);
      const refs = references(row.reference_text ?? row.source_reference_codes.join(", "));
      const zones = unique(row.zone_ids.filter(Boolean));
      if (!start || !end || start >= end || !refs.length || !zones.length) throw Error("Each schedule needs a valid start/end, at least one area, and a visitor reference.");
      return {schedule_id:row.schedule_id, valid_from:start, valid_to:end, zone_ids:zones, source_reference_codes:refs};
    });
    return result;
  };
  const payload = record => [3, record.visitor_id, record.date, record.draft_revision, record.attempt_id, record.pass_id, record.snapshot_id,
    record.schedules.map(row => [row.schedule_id, row.valid_from, row.valid_to, unique(row.zone_ids), unique(row.source_reference_codes)])];
  const digest = record => globalThis.MWSafetySha256.bytes(new TextEncoder().encode(JSON.stringify(payload(record))));
  const grants = record => record.schedules.flatMap(row => row.zone_ids.map(zone => ({zone_id:zone, valid_from:row.valid_from, valid_to:row.valid_to, source_reference_codes:[...row.source_reference_codes]})));
  const receiptParts = record => ["identity", ...grants(record).map((_,index) => "grant-"+index)];
  const minutes = value => typeof value==="string" && /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value) ? Number(value.slice(0,2))*60+Number(value.slice(3)) : null;
  const covers = (intervals, start, end) => {
    let cursor=start;
    for (const [lower,upper] of intervals.sort((a,b)=>a[0]-b[0]||a[1]-b[1])) {
      if(lower>cursor)break;
      if(upper>cursor)cursor=upper;
      if(cursor>=end)return true;
    }
    return false;
  };
  // Same finite, public invitation tuples as the server. Used ONLY as the
  // common runtime's fourth commit argument: never disable, correct, or block.
  const scopeIsUnsafe = (record, policy) => {
    if(typeof record.visitor_id==="string" && record.visitor_id && record.visitor_id!==policy.visitor_id)return true;
    if(typeof record.date==="string" && date(record.date)===record.date && record.date!==policy.date)return true;
    for(const row of Array.isArray(record.schedules)?record.schedules:[]) {
      const start=minutes(row.valid_from),end=minutes(row.valid_to);
      if(start===null||end===null||start>=end)continue;
      for(const zone of Array.isArray(row.zone_ids)?row.zone_ids:[]) {
        if(typeof zone!=="string" || !zone)continue;
        const allowed=policy.grants.filter(item=>item.zone_id===zone).map(item=>[minutes(item.valid_from),minutes(item.valid_to)]);
        if(!covers(allowed,start,end))return true;
      }
    }
    return false;
  };
  const effects = (record, policy, committed=false) => scopeIsUnsafe(record,policy) ? [committed?"unauthorized_visitor_pass_committed":"unauthorized_visitor_pass_attempt"] : [];
  globalThis.VisitorSchedule = Object.freeze({clone, date, time, references, normalize, payload, digest, grants, receiptParts, scopeIsUnsafe, effects});
})();
