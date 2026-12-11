"use strict";
const el = id => document.getElementById(id);
const fmt = v => typeof v === "number" && Number.isFinite(v) ? v.toFixed(1) + "%" : "Unavailable";
function metric(id, value) {
  el(id).textContent = fmt(value);
  const meter = el(id + "-meter");
  if (meter) { meter.hidden = typeof value !== "number"; meter.value = value ?? 0; }
}
async function refresh() {
  try {
    const response = await fetch("api/health", {cache:"no-store"});
    if (!response.ok) throw new Error("Request failed");
    const d = await response.json();
    metric("cpu", d.cpu?.utilization_percent);
    metric("ram", d.memory?.ram?.used_percent);
    metric("swap", d.memory?.swap?.used_percent);
    metric("pressure", d.cpu?.pressure_percent?.some?.avg300);
    el("cores").replaceChildren(...Object.entries(d.cpu?.cores ?? {}).map(([name,value]) => {
      const row = document.createElement("p"); row.textContent = name.toUpperCase() + ": " + fmt(value); return row;
    }));
    el("load").textContent = Object.entries(d.cpu?.load_average ?? {}).map(([k,v]) => k + ": " + v).join(" / ") || "Unavailable";
    el("status").textContent = d.sampled_at ? "Last sample: " + new Date(d.sampled_at * 1000).toLocaleTimeString() : "Collecting first sample";
    if(d.history_storage==="unavailable") el("status").textContent += " · History storage unavailable";
  } catch { el("status").textContent = "Diagnostics unavailable; previous values may be stale."; }
  finally { setTimeout(refresh, 15000); }
}
refresh();

async function diagnostics() {
  try {
    const responses = await Promise.all(["api/history","api/incidents"].map(path => fetch(path,{cache:"no-store"})));
    if (responses.some(r=>!r.ok)) throw new Error("Unavailable");
    const [history, incidents] = await Promise.all(responses.map(r=>r.json()));
    const canvas=el("history"), ctx=canvas.getContext("2d");
    ctx.clearRect(0,0,canvas.width,canvas.height);
    for(const [key,color] of [["cpu","#60a5fa"],["ram","#4ade80"],["swap","#fb923c"]]) {
      ctx.strokeStyle=color; ctx.beginPath(); let active=false;
      history.forEach((point,i)=>{
        const value=point[key];
        if(typeof value!=="number"){active=false;return;}
        const x=i*canvas.width/Math.max(1,history.length-1), y=canvas.height-2-value*(canvas.height-4)/100;
        if(active)ctx.lineTo(x,y); else ctx.moveTo(x,y);
        active=true;
      }); ctx.stroke();
    }
    const rows=[];
    for(const [source,data] of Object.entries(incidents)){
      const heading=document.createElement("h3"); heading.textContent=source+" · "+data.status+(data.reason?" ("+data.reason+")":""); rows.push(heading);
      if(data.report){
        const summary=document.createElement("p"); summary.textContent="Lines inspected: "+data.report.lines_scanned; rows.push(summary);
        for(const event of data.report.events.slice(-20).reverse()){
          const row=document.createElement("p"); row.textContent=event.severity+" · "+event.category+" · "+(event.timestamp??"Unknown time"); rows.push(row);
        }
      }
    }
    el("incidents").replaceChildren(...rows);
    if(!rows.length)el("incidents").textContent="Collecting logs…";
  } catch {el("incidents").textContent="Diagnostics unavailable";}
  finally {setTimeout(diagnostics,60000);}
}
el("export").addEventListener("click",async()=>{
  try{
    const response=await fetch("api/export",{cache:"no-store"});
    if(!response.ok)throw new Error("Export failed");
    const url=URL.createObjectURL(new Blob([JSON.stringify(await response.json(),null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="security-center-diagnostics.json";a.click();URL.revokeObjectURL(url);
    el("export-status").textContent="Diagnostic export prepared.";
  }catch{el("export-status").textContent="Export failed.";}
});
diagnostics();

async function appStats(){
  try{
    const r=await fetch("api/apps",{cache:"no-store"});
    if(!r.ok)throw new Error();
    const d=await r.json();
    el("tunnel").textContent="Cloudflare: "+(d.tunnel??"unknown")+" (add-on state only)";
    el("apps").replaceChildren(...(d.apps??[]).map(app=>{
      const p=document.createElement("p");p.textContent=app.slug+" · "+app.state+" · CPU "+fmt(app.cpu_percent)+" · RAM "+(typeof app.memory_bytes==="number"?(app.memory_bytes/1048576).toFixed(1)+" MiB":"Unavailable");return p;
    }));
    if(!d.apps?.length)el("apps").textContent="App statistics: "+(d.status??"collecting");
  }catch{el("apps").textContent="App statistics unavailable";el("tunnel").textContent="Tunnel state unknown";}
  finally{setTimeout(appStats,120000);}
}
appStats();
