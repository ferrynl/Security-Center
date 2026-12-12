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
    el("build-version").textContent="PRO · "+(d.build?.version??"Build unknown").replace("-beta."," BETA ");
    el("build-version").title=d.build?.sha??"Unknown commit";
    metric("cpu", d.cpu?.utilization_percent);
    metric("ram", d.memory?.ram?.used_percent);
    metric("swap", d.memory?.swap?.used_percent);
    metric("pressure", d.cpu?.pressure_percent?.some?.avg300);
    el("cores").replaceChildren(...Object.entries(d.cpu?.cores ?? {}).map(([name,value]) => {
      const row=document.createElement("div");row.className="core-row";const label=document.createElement("span");label.textContent=name.toUpperCase();const meter=document.createElement("meter");meter.min=0;meter.max=100;meter.value=value??0;meter.hidden=typeof value!=="number";meter.setAttribute("aria-label",name);const number=document.createElement("span");number.textContent=fmt(value);row.append(label,meter,number);return row;
    }));
    el("load").textContent = Object.entries(d.cpu?.load_average ?? {}).map(([k,v]) => k + ": " + v).join(" / ") || "Unavailable";
    el("status").textContent = d.sampled_at ? "Last sample: " + new Date(d.sampled_at * 1000).toLocaleTimeString() : "Collecting first sample";
    const warning=el("storage-warning");warning.hidden=d.history_storage==="ok";warning.textContent=d.history_storage==="unavailable"?"History cannot be saved. Live monitoring remains available.":"Checking persistent history storage.";
    const gib=v=>typeof v==="number"?(v/1073741824).toFixed(2)+" GiB":"Unavailable";
    for(const key of ["ram","swap"]){const m=d.memory?.[key];el(key+"-detail").textContent=m&&typeof m.total_bytes==="number"&&typeof m.available_bytes==="number"?gib(m.total_bytes-m.available_bytes)+" / "+gib(m.total_bytes):"Capacity unavailable";}
    const performanceRows=[["CPU utilization",fmt(d.cpu?.utilization_percent)],["RAM usage",fmt(d.memory?.ram?.used_percent)],["Swap usage",fmt(d.memory?.swap?.used_percent)],["CPU pressure (5m)",fmt(d.cpu?.pressure_percent?.some?.avg300)],["Memory pressure (5m)",fmt(d.memory?.pressure_percent?.memory?.some?.avg300)],["I/O pressure (5m)",fmt(d.memory?.pressure_percent?.io?.some?.avg300)],...Object.entries(d.cpu?.cores??{}).map(([k,v])=>[k.toUpperCase(),fmt(v)])];
    el("performance-detail").replaceChildren(...performanceRows.map(([name,value])=>{const row=document.createElement("article");row.className="metric";const title=document.createElement("h3"),number=document.createElement("strong");title.textContent=name;number.textContent=value;row.append(title,number);return row;}));
  } catch { el("status").textContent = "Diagnostics unavailable; previous values may be stale."; }
  finally { setTimeout(refresh, 5000); }
}
refresh();

let lastHistory=null;
function drawHistory(history){
    const canvas=el("history"), ctx=canvas.getContext("2d");
    if(!canvas.clientWidth)return;
    canvas.width=Math.max(300,Math.round(canvas.clientWidth));
    canvas.height=250;
    ctx.clearRect(0,0,canvas.width,canvas.height);
    const left=44,right=canvas.width-12,top=12,bottom=canvas.height-32;
    ctx.font="12px system-ui";ctx.fillStyle="#52657a";ctx.strokeStyle="#dce5ef";
    for(let v=0;v<=100;v+=25){const y=bottom-v*(bottom-top)/100;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText(v+"%",8,y+4);}
    const range=Number(el('trend-range').value),end=Date.now()/1000,start=end-range;
    for(let i=0;i<=4;i++){const x=left+(right-left)*i/4;const minutes=Math.round(range*(4-i)/240);ctx.fillText(i===4?'Now':(range>86400?(minutes/1440).toFixed(1)+'d ago':minutes+'m ago'),Math.min(x,right-43),bottom+20);}
    const points=history.filter(p=>p.sampled_at>=start&&p.sampled_at<=end);
    el("chart-note").textContent=points.length<2?"Collecting history. More samples are needed for trend lines.":points.length+" samples · gaps indicate missing measurements.";
    const mode=el("trend-series").value;
    const palette=["#1769d1","#087d65","#c78621","#8338b0","#bd3049","#356b78"];
    const keys=mode==="pressure"?["cpu_pressure","memory_pressure","io_pressure"]:mode==="cores"?[...new Set(points.flatMap(p=>Object.keys(p.cores??{})))].slice(0,32):["cpu","ram","swap"];
    el("trend-legend").textContent=keys.join(" · ");
    const valueOf=(point,key)=>mode==="cores"?point.cores?.[key]:point[key];
    for(const [index,key] of keys.entries()){const color=palette[index%palette.length];
      ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2;ctx.beginPath();let previous=null;
      for(const point of points){const value=valueOf(point,key);if(typeof value!=="number"){previous=null;continue;}const x=left+(point.sampled_at-start)*(right-left)/range,y=bottom-value*(bottom-top)/100;
      if(previous!==null&&point.sampled_at-previous<(range>86400?7200:180))ctx.lineTo(x,y);else ctx.moveTo(x,y);previous=point.sampled_at;}ctx.stroke();
      if(points.length===1&&typeof valueOf(points[0],key)==="number"){const p=points[0];ctx.beginPath();ctx.arc(left+(p.sampled_at-start)*(right-left)/range,bottom-valueOf(p,key)*(bottom-top)/100,3,0,Math.PI*2);ctx.fill();}
    }
}
el('trend-series').addEventListener('change',()=>{if(lastHistory)drawHistory(lastHistory);});
el('trend-range').addEventListener('change',()=>{if(lastHistory)drawHistory(lastHistory);});
const incidentGuide={
 disk_full:["Storage capacity exhausted","A log reports no space left on device. The affected filesystem is not identified by this classification.","Check Backup & Storage, free space and host logs. Verify backups before deleting anything."],
 filesystem_error:["Filesystem error","The host or service reported an EXT4 filesystem error. The affected device and cause are not confirmed.","Check host logs for the device and recent errors. Preserve a verified backup and inspect disk health before repair."],
 storage_error:["Storage I/O error","A log reports an input/output error. This alone does not establish SSD failure.","Inspect the matching original host log and disk health. Verify backups; avoid destructive repair on mounted storage."],
 invalid_configuration:["Invalid configuration","A configuration parser reported invalid content or could not load YAML. The exact file is not identified.","Open Home Assistant configuration validation and inspect the matching Core log before editing."],
 oom:["Memory exhaustion","A log reports an out-of-memory event.","Inspect RAM, swap and application usage around the event; avoid concurrent heavy builds."],
 websocket_backlog:["WebSocket backlog","A client could not process pending messages quickly enough.","Inspect integrations, slow clients and network latency."],
 tunnel_failure:["Tunnel failure","A Cloudflare tunnel failure pattern was observed.","Check the tunnel add-on and connectivity at the reported time."],
 mqtt_timeout:["MQTT timeout","A broker or client timeout was observed.","Check broker availability and network connectivity."],
 unclean_shutdown:["Unclean shutdown","A log indicates a potentially unfinished session or failed clean shutdown.","Check restart history and database health."],
 service_timeout:["Supervisor timeout","A connection to Supervisor timed out.","Check Supervisor responsiveness and resource pressure."],
 build_activity:["Build activity","A build-related log pattern was detected; not necessarily an incident.","Check concurrent builds if resource usage is elevated."]
};
let incidentData={};
const incidentTime=value=>{
 if(!value)return "Unknown";
 const d=new Date(value);if(!Number.isFinite(d.getTime()))return "Unknown";
 const minutes=Math.floor((Date.now()-d.getTime())/60000);
 const age=minutes<0?"Future timestamp":minutes<1?"Just now":minutes<60?minutes+" min ago":minutes<1440?Math.floor(minutes/60)+" h ago":Math.floor(minutes/1440)+" d ago";
 return d.toLocaleString()+" ("+age+")";
};
function renderIncidents(){
 const sourceFilter=el("incident-source").value, severityFilter=el("incident-severity").value;
 const openCards=new Set([...el("incidents").querySelectorAll("details[open]")].map(d=>d.dataset.key));
 const nodes=[];
 const make=(tag,content,cls)=>{const n=document.createElement(tag);n.textContent=content;if(cls)n.className=cls;return n;};
 for(const [source,data] of Object.entries(incidentData)){
   if(sourceFilter!=="all"&&sourceFilter!==source)continue;
   const box=document.createElement("section");box.className="incident-source";
   box.append(make("h3",source+" · Collection: "+data.status+(data.reason?" ("+data.reason+")":"")));
   if(!data.report){box.append(make("p","No log evidence available."));nodes.push(box);continue;}
   box.append(make("small","Lines inspected: "+data.report.lines_scanned+" · Latest sampled window, not lifetime totals"));
   const groups=data.report.groups??[];
   const visible=groups.filter(g=>severityFilter==="all"||g.severity===severityFilter).sort((a,b)=>({critical:0,warning:1,info:2}[a.severity]??3)-({critical:0,warning:1,info:2}[b.severity]??3));
   if(!visible.length)box.append(make("p",groups.length?"No matching incidents.":"No grouped incidents available in this window; health is not proven."));
   for(const g of visible){
     const guide=incidentGuide[g.category]??["Classified event","Cause unknown.","Inspect the original local log."];
     const card=document.createElement("details");card.className="incident-card "+(["critical","warning","info"].includes(g.severity)?g.severity:"info");
     card.dataset.key=source+":"+g.category;card.open=openCards.has(card.dataset.key);
     const summary=make("summary",g.severity.toUpperCase()+" · "+guide[0]+" · "+g.count+" occurrences");
     card.append(summary,make("p", "First: "+incidentTime(g.first_seen)+" | Last: "+incidentTime(g.last_seen)+(g.undated?" | Undated: "+g.undated:"")),make("p",guide[1]),make("p","Recommended checks: "+guide[2]),make("small","Observed in logs; current fault and recovery status unverified."));
     box.append(card);
   }
   if(data.report.input_truncated||data.status==="partial")box.append(make("p","Partial log coverage; counts may be incomplete."));
   nodes.push(box);
 }
 el("incidents").replaceChildren(...nodes);
 if(!nodes.length)el("incidents").textContent="No matching sources available.";
}
el("incident-source").addEventListener("change",renderIncidents);
el("incident-severity").addEventListener("change",renderIncidents);
async function diagnostics(){
  try {
    const responses=await Promise.all(['api/history','api/incidents'].map(path=>fetch(path,{cache:'no-store'})));
    if(responses.some(r=>!r.ok))throw new Error('Unavailable');
    const [history,incidents]=await Promise.all(responses.map(r=>r.json()));
    lastHistory=history;drawHistory(history);
    incidentData=incidents;renderIncidents();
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

let appRows=[];
function renderApps(){
 const key=el("app-sort").value;
 const sorted=[...appRows].sort((a,b)=>key==="slug"?(a.name??a.slug).localeCompare(b.name??b.slug):(b[key]??-1)-(a[key]??-1));
 el("apps").replaceChildren(...sorted.map(app=>{
 const p=document.createElement("p");p.textContent=(app.name??app.slug)+" · "+app.state+(app.state==="started"?" · CPU "+fmt(app.cpu_percent)+" · RAM "+(typeof app.memory_bytes==="number"?(app.memory_bytes/1048576).toFixed(1)+" MiB":"Unavailable")+(app.sampled_at?" · "+new Date(app.sampled_at*1000).toLocaleTimeString():"")+(app.measurement_status==="cached"?" · cached":""):" · not running");return p;
 }));
}
el("app-sort").addEventListener("change",renderApps);
async function appStats(){
  try{
    const r=await fetch("api/apps",{cache:"no-store"});
    if(!r.ok)throw new Error();
    const d=await r.json();
    el("tunnel").textContent="Cloudflare: "+(d.tunnel??"unknown")+" (add-on state only)";
    appRows=d.apps??[];renderApps();el("app-status").textContent="Statistics: "+(d.status??"collecting")+(Number.isInteger(d.running)?" · "+d.measured+"/"+d.running+" measured":"");
    if(!d.apps?.length)el("apps").textContent="App statistics: "+(d.status??"collecting");
  }catch{el("apps").textContent="App statistics unavailable";el("tunnel").textContent="Tunnel state unknown";}
  finally{setTimeout(appStats,10000);}
}
appStats();

function navigate(){const links=[...document.querySelectorAll("nav a")];const active=links.find(a=>a.hash===location.hash)||links[0];for(const link of links){const selected=link===active;el(link.hash.slice(1)).hidden=!selected;if(selected)link.setAttribute("aria-current","page");else link.removeAttribute("aria-current");}el("page-title").textContent=active.textContent;}
window.addEventListener("hashchange",()=>{navigate();closeMenu();if(lastHistory)requestAnimationFrame(()=>drawHistory(lastHistory));});navigate();
function closeMenu(){el("main-nav").classList.remove("open");el("menu-toggle").setAttribute("aria-expanded","false");}
el("menu-toggle").addEventListener("click",()=>{const open=el("main-nav").classList.toggle("open");el("menu-toggle").setAttribute("aria-expanded",String(open));});
for(const link of document.querySelectorAll("#main-nav a"))link.addEventListener("click",closeMenu);

async function storageStats(){
  try{
    const r=await fetch("api/storage",{cache:"no-store"});
    if(!r.ok)throw new Error();
    const d=await r.json(), disk=d.filesystem??{}, b=d.backups??{};
    const hw=d.hardware??{};
    el("hardware-detail").textContent=(hw.cpu_model??"CPU model unavailable")+" · "+(hw.architecture??"Unknown architecture")+" · "+(hw.average_mhz==null?"Frequency unavailable":hw.average_mhz+" MHz")+" · "+(hw.cpu_temperature_c==null?"Temperature unavailable":hw.cpu_temperature_c+" °C");
    const gib=v=>typeof v==="number"?(v/1073741824).toFixed(1)+" GiB":"Unavailable";
    for(const [id,key] of [["disk-total","total_bytes"],["disk-used","used_bytes"],["disk-free","free_bytes"]])el(id).textContent=gib(disk[key]);
    el("disk-meter").hidden=typeof disk.used_percent!=="number";el("disk-meter").value=disk.used_percent??0;
    el("backup-growth").textContent=fmt(b.growth?.percent);
    const warning=el("backup-warning");warning.hidden=!b.growth?.warning;warning.textContent="Reported backup size increased by "+fmt(b.growth?.percent)+". Compare included data before attributing the cause.";
    const chart=el("backup-chart"), ctx=chart.getContext("2d");
    ctx.clearRect(0,0,chart.width,chart.height);
    const points=(b.backups??[]).slice(0,20).reverse();
    const max=Math.max(1,...points.map(p=>p.size_mb??0));
    const top=18,bottom=chart.height-32,left=85,right=chart.width-12;
    ctx.font="18px system-ui";ctx.fillStyle="#52657a";
    for(let i=0;i<=4;i++){const y=bottom-(bottom-top)*i/4;ctx.strokeStyle="#dce5ef";ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText((max*i/4/1000).toFixed(1)+" GB",2,y+4);}
    const width=(right-left)/Math.max(1,points.length);
    points.forEach((p,i)=>{if(typeof p.size_mb!=="number")return;const height=(bottom-top)*p.size_mb/max;ctx.fillStyle=i>0&&typeof points[i-1].size_mb==="number"&&p.size_mb>=1.5*points[i-1].size_mb?"#b45309":"#1769d1";ctx.fillRect(left+i*width+2,bottom-height,Math.max(1,width-4),height);});
    if(!points.length){ctx.fillStyle="#52657a";ctx.fillText("No backup data available",left,top+24);}
    else {ctx.fillStyle="#52657a";ctx.fillText("Older",left,bottom+20);ctx.fillText("Latest",right-55,bottom+20);}
    const files=d.visible_files??{};
    const lines=[files.status??"Unavailable"];
    if(typeof files.bytes==="number"){lines.push("Visible logical size: "+gib(files.bytes),"Database candidates: "+gib(files.database_candidate_bytes),"Archive candidates: "+gib(files.archive_candidate_bytes));for(const item of files.largest??[])lines.push(item.path+" · "+gib(item.bytes));}
    el("visible-files").replaceChildren(...lines.map(line=>{const p=document.createElement("p");p.textContent=line;return p;}));
    const attr=d.attribution??{};
    const appLines=(attr.apps??[]).map(item=>item.slug+" · "+gib(item.reported_bytes)+" · data "+gib(item.data_bytes)+" · config "+gib(item.config_bytes));
    const daily=d.daily_database??{};
    const dailyLines=[daily.delta_bytes==null?"Daily change unavailable: need two consecutive complete days":"Daily change: "+(daily.delta_bytes>=0?"+":"")+(daily.delta_bytes/1048576).toFixed(2)+" MiB",...(daily.rows??[]).map(row=>row.day+" · "+(row.database_bytes/1048576).toFixed(2)+" MiB")];
    const health=d.disk_health??{};
    for(const [id,lines] of [["app-storage",appLines.length?appLines:["Per-app storage unavailable"]],["daily-storage",dailyLines],["disk-health",[health.lifetime_used_percent==null?"Lifetime estimate unavailable on this device":fmt(health.lifetime_used_percent)+" estimated lifetime used"+(health.warning?" · Warning":"")]]]){
      el(id).replaceChildren(...lines.map(line=>{const p=document.createElement("p");p.textContent=line;return p;}));
    }
    el("disk-breakdown").replaceChildren(...(attr.items??[]).map(item=>{const p=document.createElement("p");p.textContent=item.category+" · "+gib(item.used_bytes);return p;}));
    if(!attr.items?.length)el("disk-breakdown").textContent="Category data unavailable. No additional host permissions have been requested.";
    const rows=(b.backups??[]).map(item=>{const p=document.createElement("p");p.textContent=new Date(item.date).toLocaleString()+" · "+item.type+" · "+(typeof item.size_mb==="number"?item.size_mb.toFixed(1)+" MB":"Size unavailable");return p;});
    el("backup-list").replaceChildren(...rows);if(!rows.length)el("backup-list").textContent="Backup inventory: "+(b.status??"collecting");
  }catch{el("backup-list").textContent="Storage diagnostics unavailable";}
  finally{setTimeout(storageStats,300000);}
}
storageStats();

el("history").addEventListener("pointermove",e=>{if(!lastHistory?.length)return;const rect=e.currentTarget.getBoundingClientRect();const fraction=Math.max(0,Math.min(1,((e.clientX-rect.left)/rect.width*e.currentTarget.width-44)/(e.currentTarget.width-56)));const range=Number(el("trend-range").value), target=Date.now()/1000-range*(1-fraction);const nearest=lastHistory.reduce((a,b)=>Math.abs(a.sampled_at-target)<Math.abs(b.sampled_at-target)?a:b);el("chart-hover").textContent=Math.abs(nearest.sampled_at-target)>(range>86400?3600:120)?"No sample at this time":new Date(nearest.sampled_at*1000).toLocaleString()+" · CPU "+fmt(nearest.cpu)+" · RAM "+fmt(nearest.ram)+" · Swap "+fmt(nearest.swap);});
el("history").addEventListener("pointerleave",()=>{el("chart-hover").textContent="";});

window.addEventListener("resize",()=>{if(lastHistory)drawHistory(lastHistory);});

const securityLabels={
 non_root:["Non-root process","The app should run without root privileges."],
 effective_capabilities:["Linux capabilities","The running process should have no effective Linux capabilities."],
 no_new_privileges:["Privilege escalation protection","NoNewPrivs prevents gaining new privileges through exec. If ATTENTION appears, update Pro; do not disable Home Assistant protection mode or grant additional privileges. The check is local to this process."],
 private_data_directory:["Private diagnostics directory","The directory must be owned by this app and inaccessible to other users."],
 installed_image_cves:["Installed image vulnerabilities","Not connected to a verified installed-image scan."],
 other_app_security_checks:["Other applications’ internal checks","Not collected by Pro yet."]
};
let securityTimer, securityBusy=false;
async function securityChecks(){
 if(securityBusy)return;
 clearTimeout(securityTimer);securityBusy=true;
 el("security-run").disabled=true;el("security-run-status").textContent="Running local security checks…";
 try{
  const response=await fetch("api/security",{cache:"no-store"});
  if(!response.ok)throw Error();
  const data=await response.json();
  const rows=(data.checks??[]).map(check=>{
    const row=document.createElement("div");row.className="security-row";
    const title=document.createElement("strong"), badge=document.createElement("span"), detail=document.createElement("p");
    const status=["ok","warning","unknown"].includes(check.status)?check.status:"unknown";
    const label=securityLabels[check.key]??["Unknown check","No explanation available."];
    title.textContent=label[0];badge.textContent={ok:"PASS",warning:"ATTENTION",unknown:"NOT VERIFIED"}[status];badge.className="security-badge "+status;
    detail.textContent=label[1];row.append(title,badge,detail);return row;
  });
  el("security-checks").replaceChildren(...rows);
  const apps=data.applications?.apps??[];
  el("application-security").replaceChildren(...apps.map(app=>{
    const row=document.createElement("div");row.className="security-row";
    const title=document.createElement("strong"),detail=document.createElement("p");
    title.textContent=app.name+" · "+(app.version??"Version unknown");
    const label=s=>({ok:"PASS",warning:"ATTENTION",unknown:"NOT VERIFIED"}[s]??"NOT VERIFIED");
    detail.textContent="Update: "+label(app.update_status)+" · Latest: "+(app.version_latest??"Unknown")+" · Protection: "+label(app.protection_status)+" · CVEs: "+label(app.cve_status)+" · Internal checks: "+label(app.internal_checks);
    row.append(title,detail);return row;
  }));
  if(!apps.length)el("application-security").textContent="Application security inventory unavailable or collecting.";
  const counts={ok:0,warning:0,unknown:0};for(const check of data.checks??[])counts[Object.hasOwn(counts,check.status)?check.status:"unknown"]++;
  el("security-run-status").textContent="Checked "+new Date().toLocaleString()+" · "+counts.ok+" passed · "+counts.warning+" attention · "+counts.unknown+" not verified";
 }catch{el("security-checks").textContent="Security check results unavailable.";el("security-run-status").textContent="Check failed; retry or inspect app logs.";}
 finally{securityBusy=false;el("security-run").disabled=false;securityTimer=setTimeout(securityChecks,60000);}

}
el("security-run").addEventListener("click",securityChecks);
securityChecks();
