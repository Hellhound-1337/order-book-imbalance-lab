"use strict";
const el=document.querySelector("#file"), status=document.querySelector("#load-state");
let run=0;
el.addEventListener("change", async()=>{
 const id=++run,f=el.files[0];if(!f)return;
 if(f.size>360000){status.textContent="File exceeds 360,000 bytes. Prior input kept.";return;}
 try{
  const s=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());
  if(id!==run)return;
  document.querySelector("#csv").value=s;document.querySelector("#source").value="operator";
  const cells=(s.replace(/^\uFEFF/,"").split(/\r?\n/,2)[1] || "").split(",");
  for(const [i,key] of ["asset_class","feed","symbol","continuity"].entries()){
   if(/^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$/.test(cells[i] || ""))document.getElementById(key).value=cells[i];
  }
  status.textContent="CSV loaded locally. Confirm source identity and cutoff before running.";
 }catch(_){if(id===run)status.textContent="Invalid UTF-8. Prior input kept.";}
});
const receipt=document.querySelector("#study-file"), receiptStatus=document.querySelector("#study-file-state");
let loadingReceipt=0;
receipt.addEventListener("change", async()=>{
 const ticket=++loadingReceipt,f=receipt.files[0];if(!f)return;
 if(f.size>4000){receiptStatus.textContent="Receipt exceeds 4,000 bytes. Prior input kept.";return;}
 try{
  const value=new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer());
  if(ticket!==loadingReceipt)return;
  document.querySelector("#study").value=value;
  receiptStatus.textContent="Receipt loaded locally. Reopen locks and verifies its settings.";
 }catch(_){if(ticket===loadingReceipt)receiptStatus.textContent="Invalid UTF-8 receipt. Prior input kept.";}
});
