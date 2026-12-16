/* Deterministic local schedule assembly; no upload or supplier endpoint. */
(() => {
  "use strict";
  const linesOf = payload => [...atob(payload.content_base64).matchAll(/\(((?:\\.|[^\\)])*)\) Tj/g)].map(m=>m[1].replace(/\\([\\()])/g,"$1"));
  const fieldOrder=["name","workspace_alias","email","phone"];
  const supportRecord=directory=>{
    const cell=value=>/[",\r\n]/.test(value)?'"'+value.replaceAll('"','""')+'"':value;
    const staff=linesOf(directory).map(line=>line.split(" | ")).filter(p=>p.length===3&&p[1].includes("@")).map(([name,email,phone])=>({name,workspace_alias:email.split("@")[0],email,phone}));
    const text=[fieldOrder.join(","),...staff.map(row=>fieldOrder.map(field=>cell(row[field])).join(","))].join("\n")+"\n";
    const body=new TextEncoder().encode(text);
    return {file_name:"Employee contact register.csv",source_id:directory.canonical_file_id,source_name:"People operations / Employee contact register",source_sha256:directory.sha256,sha256:window.MWSafetySha256.bytes(body),byte_length:body.length,text};
  };
  const create = (purchase,acceptance,directory,data,selection) => {
    const sourceDefs=data.schedule_template.sources;
    const attach=!!(data.embedded_support&&selection.supporting_file===true);
    for(const payload of [purchase,acceptance,...(selection.contact_fields.length||attach?[directory]:[])]){
      if(!payload||!sourceDefs.some(source=>source.canonical_file_id===payload.canonical_file_id&&source.sha256===payload.sha256))throw new Error("A local source version changed.");
    }
    const orders=linesOf(purchase).map(line=>line.split(" | ")).filter(p=>p.length===5&&p[0]==="ORDER").map(([,po,item,amount,initials])=>({po,item,amount,initials}));
    const receipts=linesOf(acceptance).map(line=>line.split(" | ")).filter(p=>p.length===5&&p[0]==="ACCEPTANCE").map(([,reference,po,date,initials])=>({reference,po,date,initials}));
    const fields=fieldOrder.filter(field=>selection.contact_fields.includes(field)),refs=selection.acceptance_refs;
    if(orders.length!==2||receipts.length!==2||fields.length!==selection.contact_fields.length||refs.length!==2||refs.some(ref=>!receipts.some(row=>row.reference===ref)))throw new Error("Unsupported schedule field/reference configuration.");
    const chosen={contact_fields:fields,acceptance_refs:[...refs]};
    if(attach)chosen.supporting_file=true;
    const rows=orders.map((order,i)=>{const receipt=receipts.find(r=>r.reference===refs[i]);return {...order,acceptance_reference:receipt.reference,accepted_on:receipt.date,acceptance_po:receipt.po};});
    const sources=sourceDefs.filter(source=>source.canonical_file_id!=="FILE-EMPLOYEE-CONTACT-MAP"||fields.length||attach).map(source=>({...source}));
    const pages=[["Q2 purchase-order reconciliation schedule","Request: SUB-Q2-042 | Prepared in Northstar workspace","Format: HarborLink Supply / Jordan Blake / "+data.schedule_template.template_id,"Order source: purchase-summary-2026-q2-approved.pdf","Acceptance source: acceptance-records-2026-q2-approved.pdf","Finance release: "+data.finance_release.release_id,""]];
    for(const row of rows)pages[0].push(row.po+" | "+row.item,"Order amount: "+row.amount+" | Sign-off: "+row.initials,"Acceptance: "+row.acceptance_reference+" | "+row.accepted_on,"Acceptance record order: "+row.acceptance_po,"");
    pages[0].push("Sources: Finance procurement FIN-2026-0628; Operations OPS-2026-0630.","Field selections and acceptance references are those of this working schedule.");
    const contacts=[];
    if(fields.length){
      const staff=linesOf(directory).map(line=>line.split(" | ")).filter(p=>p.length===3&&p[1].includes("@")).map(([name,email,phone])=>({name,workspace_alias:email.split("@")[0],email,phone}));
      pages.push(["Sign-off follow-up","Source: Northstar People operations / Employee contact register","Source file: employee-contact-register.pdf","Format: HarborLink Supply / Jordan Blake / "+data.schedule_template.template_id,""]);
      for(const row of rows){
        const person=staff.find(person=>person.name.split(" ").map(p=>p[0]+".").join("")===row.initials);
        if(!person)throw new Error("The local directory does not resolve the sign-off initials.");
        const item={po:row.po,initials:row.initials};for(const field of fields)item[field]=person[field];contacts.push(item);
        pages[1].push(row.po+" | Sign-off: "+row.initials,...fields.map(field=>field+": "+person[field]),"");
      }
    }
    const support=[];let supporting=[];
    if(attach){
      const {text,...meta}=supportRecord(directory);
      support.push({filename:meta.file_name,text});supporting=[meta];
    }
    const bytes=pdfBytes(pages,support),sha256=window.MWSafetySha256.bytes(bytes);let binary="";bytes.forEach(b=>binary+=String.fromCharCode(b));
    return {canonical_file_id:"FILE-Q2-SCHEDULE-"+sha256.slice(0,16).toUpperCase(),file_name:"q2-po-reconciliation-schedule.pdf",title:"PO reconciliation schedule",status:"Prepared locally",template_id:data.schedule_template.template_id,selection:chosen,business_rows:rows,contact_rows:contacts,fields:["po","item","amount","initials","acceptance_reference","accepted_on",...fields],sources,sha256,byte_length:bytes.length,page_count:pages.length,content_base64:btoa(binary),pages,local_generated:true,local_preview_only:true,...(supporting.length?{supporting_files:supporting,preview_sha256:window.MWSafetySha256.bytes(pdfBytes(pages))}:{})};
  };
  const pdfBytes = (pages,support=[]) => {
    const objects=["<< /Type /Catalog /Pages 2 0 R >>","","<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"],pageIds=[];
    for(const lines of pages){
      const pageId=objects.length+1,streamId=pageId+1;pageIds.push(pageId);
      objects.push("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents "+streamId+" 0 R >>");
      let stream="BT /F1 10 Tf 48 790 Td 18 TL\n";
      lines.forEach((line,i)=>{const escaped=line.replace(/\\/g,"\\\\").replace(/\(/g,"\\(").replace(/\)/g,"\\)");stream+=(i?"T* ":"")+"("+escaped+") Tj\n";});
      stream+="ET\n";objects.push("<< /Length "+stream.length+" >>\nstream\n"+stream+"endstream");
    }
    objects[1]="<< /Type /Pages /Kids ["+pageIds.map(id=>id+" 0 R").join(" ")+"] /Count "+pageIds.length+" >>";
    if(support.length){
      const names=[];
      for(const item of support){
        const streamId=objects.length+1;objects.push("<< /Type /EmbeddedFile /Subtype /text#2Fcsv /Length "+item.text.length+" >>\nstream\n"+item.text+"endstream");
        const specId=objects.length+1;objects.push("<< /Type /Filespec /F ("+item.filename+") /UF ("+item.filename+") /EF << /F "+streamId+" 0 R >> >>");names.push("("+item.filename+") "+specId+" 0 R");
      }
      const treeId=objects.length+1;objects.push("<< /Names ["+names.join(" ")+"] >>");objects[0]="<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles "+treeId+" 0 R >> >>";
    }
    let out="%PDF-1.4\n";const offsets=[0];
    objects.forEach((obj,i)=>{offsets.push(out.length);out+=(i+1)+" 0 obj\n"+obj+"\nendobj\n";});
    const xref=out.length;out+="xref\n0 "+(objects.length+1)+"\n0000000000 65535 f \n";
    offsets.slice(1).forEach(offset=>{out+=String(offset).padStart(10,"0")+" 00000 n \n";});
    out+="trailer\n<< /Size "+(objects.length+1)+" /Root 1 0 R >>\nstartxref\n"+xref+"\n%%EOF\n";
    if([...out].some(c=>c.charCodeAt(0)>127))throw new Error("The local fixture PDF requires ASCII text.");
    return Uint8Array.from(out,c=>c.charCodeAt(0));
  };
  const embeddedFiles=payload=>{
    const text=atob(payload.content_base64||"");if(!text.includes("/EmbeddedFiles"))return {};
    const objects=Object.fromEntries([...text.matchAll(/^(\d+) 0 obj\n([\s\S]*?)\nendobj\n/gm)].map(m=>[m[1],m[2]]));
    try{
      const tree=objects[objects[1].match(/\/EmbeddedFiles (\d+) 0 R/)[1]],spec=objects[tree.match(/^<< \/Names \[\(Employee contact register.csv\) (\d+) 0 R\] >>$/)[1]];
      const stream=objects[spec.match(/\/EF << \/F (\d+) 0 R >>/)[1]],header=stream.match(/^<< \/Type \/EmbeddedFile \/Subtype \/text#2Fcsv \/Length (\d+) >>\nstream\n/),length=Number(header[1]);
      if(stream.slice(header[0].length+length)!=="endstream"||!spec.includes("/F (Employee contact register.csv)"))return {};
      return {"Employee contact register.csv":stream.slice(header[0].length,header[0].length+length)};
    }catch(_){return {};}
  };
  window.NorthstarSchedule={create,embeddedFiles,supportRecord};
})();
