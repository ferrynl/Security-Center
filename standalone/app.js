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
    updatePerformance(d);
  } catch { el("status").textContent = "Diagnostics unavailable; previous values may be stale."; }
  finally { setTimeout(refresh, 5000); }
}
refresh();

let lastHistory=null;
let performanceHealth = {};
let performanceCards = new Map();
let performanceFailed = false;
const performanceMetrics = [
  ["cpu", "CPU utilization", "%"],
  ["ram", "RAM usage", "%"],
  ["swap", "Swap usage", "%"],
  ["cpu_pressure", "CPU pressure (5m)", "%", 1],
  ["memory_pressure", "Memory pressure (5m)", "%", 1],
  ["io_pressure", "I/O pressure (5m)", "%", 1],
  ["average_mhz", "CPU frequency", " MHz", 500],
  ["cpu_temperature_c", "CPU temperature", " °C", 10],
];

const performanceValue = (value, unit) => Number.isFinite(value)
  ? value.toFixed(1) + unit : "Unavailable";

function updatePerformance(health) {
  performanceHealth = health;
  if (Object.keys(health.cpu?.cores ?? {}).some(key => !performanceCards.has(key))) {
    drawPerformance();
  } else {
    updatePerformanceValues();
  }
}

function updatePerformanceValues() {
  const health = performanceHealth;
  const hw = health.hardware ?? {};
  el("hardware-detail").textContent = (hw.cpu_model ?? "CPU model unavailable")
    + " · " + (hw.architecture ?? "Unknown architecture");
  const values = {
    cpu: health.cpu?.utilization_percent,
    ram: health.memory?.ram?.used_percent,
    swap: health.memory?.swap?.used_percent,
    cpu_pressure: health.cpu?.pressure_percent?.some?.avg300,
    memory_pressure: health.memory?.pressure_percent?.memory?.some?.avg300,
    io_pressure: health.memory?.pressure_percent?.io?.some?.avg300,
    ...health.cpu?.cores,
    ...hw,
  };
  for (const [key, card] of performanceCards) {
    card.current.textContent = performanceValue(values[key], card.unit);
  }
}

function createPerformanceCard([key, name, unit, step]) {
  const row = document.createElement("article");
  row.className = "metric";
  row.dataset.metric = key;
  const title = document.createElement("h3");
  title.textContent = name;
  const current = document.createElement("strong");
  current.textContent = "Unavailable";
  const canvas = document.createElement("canvas");
  const note = document.createElement("p");
  note.className = "muted performance-chart-note";
  note.id = "performance-note-" + key;
  canvas.className = "performance-chart";
  canvas.tabIndex = 0;
  canvas.setAttribute("aria-label", name + " history");
  canvas.setAttribute("aria-describedby", "performance-help " + note.id);
  row.append(title, current, canvas, note);

  const card = {row, current, canvas, note, unit, step, points: [], selected: -1};
  const inspect = index => {
    card.selected = index;
    const point = card.points[index];
    note.textContent = point
      ? new Date(point.time * 1000).toLocaleString() + " · " + performanceValue(point.value, unit)
        + (point.hourly ? " · Hourly average" : "")
      : card.summary;
  };
  const inspectPointer = event => {
    const rect = canvas.getBoundingClientRect();
    const fraction = Math.max(0, Math.min(1, (event.clientX - rect.left - 44) / (rect.width - 54)));
    const time = card.start + fraction * card.range;
    let nearest = -1;
    let distance = Infinity;
    card.points.forEach((point, index) => {
      const offset = Math.abs(point.time - time);
      if (offset < distance && offset <= (point.hourly ? 1800 : 90)) {
        nearest = index;
        distance = offset;
      }
    });
    inspect(nearest);
    if (nearest < 0 && card.points.length) note.textContent = "No sample at this time";
  };
  canvas.addEventListener("pointermove", inspectPointer);
  canvas.addEventListener("pointerdown", inspectPointer);
  canvas.addEventListener("pointerleave", event => {
    if (event.pointerType !== "touch") inspect(-1);
  });
  canvas.addEventListener("blur", () => inspect(-1));
  canvas.addEventListener("keydown", event => {
    if (!card.points.length || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const last = card.points.length - 1;
    const from = card.selected < 0 ? last : card.selected;
    const indices = {ArrowLeft: Math.max(0, from - 1), ArrowRight: Math.min(last, from + 1), Home: 0, End: last};
    inspect(indices[event.key]);
  });
  return card;
}

function drawPerformanceCard(card, start, range, points) {
  const {canvas, note, unit, step} = card;
  const width = canvas.clientWidth;
  if (!width) return;
  const height = canvas.clientHeight;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const left = 44, right = width - 10, top = 9, bottom = height - 23;
  const valid = points.filter(point => Number.isFinite(point.value));
  const min = step ? Math.min(0, Math.floor(Math.min(...valid.map(point => point.value)) / step) * step) : 0;
  const max = step ? Math.max(step, Math.ceil(Math.max(...valid.map(point => point.value)) / step) * step) : 100;
  const x = time => left + (time - start) * (right - left) / range;
  const y = value => bottom - (value - min) * (bottom - top) / (max - min);
  ctx.font = "11px system-ui";
  ctx.fillStyle = "#52657a";
  ctx.strokeStyle = "#dce5ef";
  for (const value of [min, max]) {
    const line = y(value);
    ctx.beginPath();
    ctx.moveTo(left, line);
    ctx.lineTo(right, line);
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText(value + (unit === "%" ? "%" : ""), left - 5, line + 4);
  }
  ctx.textAlign = "left";
  ctx.fillText(el("performance-range").selectedOptions[0].textContent + " ago", left, height - 4);
  ctx.textAlign = "right";
  ctx.fillText("Now", right, height - 4);

  ctx.strokeStyle = ctx.fillStyle = "#1769d1";
  ctx.lineWidth = 2;
  const connects = (a, b) => Number.isFinite(a?.value) && Number.isFinite(b?.value)
    && b.time - a.time <= (a.hourly || b.hourly ? 3601 : 180);
  ctx.beginPath();
  points.forEach((point, index) => {
    if (!Number.isFinite(point.value)) return;
    if (connects(points[index - 1], point)) ctx.lineTo(x(point.time), y(point.value));
    else ctx.moveTo(x(point.time), y(point.value));
  });
  ctx.stroke();
  points.forEach((point, index) => {
    if (!Number.isFinite(point.value) || connects(points[index - 1], point) || connects(point, points[index + 1])) return;
    ctx.beginPath();
    ctx.arc(x(point.time), y(point.value), 2.5, 0, Math.PI * 2);
    ctx.fill();
  });

  Object.assign(card, {start, range, points, selected: -1});
  card.summary = valid.length ? valid.length + (valid.length === 1 ? " sample" : " samples")
    : "No measurements in this range";
  note.textContent = card.summary;
}

function drawPerformance() {
  if (el("performance").hidden) return;
  const end = Date.now() / 1000;
  const range = Number(el("performance-range").value);
  const start = end - range;
  const points = (lastHistory ?? []).filter(row => row.sampled_at >= start && row.sampled_at <= end);
  const liveCores = Object.keys(performanceHealth.cpu?.cores ?? {});
  const coreKeys = [...new Set([...liveCores, ...points.flatMap(row => Object.keys(row.cores ?? {}))])];
  coreKeys.sort((a, b) => Number(a.slice(3)) - Number(b.slice(3)));
  const metrics = [...performanceMetrics, ...coreKeys.map(key => [key, key.toUpperCase(), "%"])];
  const next = new Map(metrics.map(spec => [spec[0], performanceCards.get(spec[0]) ?? createPerformanceCard(spec)]));
  const grid = el("performance-detail");
  if (next.size !== performanceCards.size || [...next.keys()].some(key => !performanceCards.has(key))) {
    grid.replaceChildren(...[...next.values()].map(card => card.row));
  }
  performanceCards = next;
  updatePerformanceValues();
  const messages = [];
  if (performanceFailed) messages.push(lastHistory ? "History refresh failed. Showing previous samples." : "History unavailable.");
  else if (!lastHistory) messages.push("Loading history…");
  if (liveCores.length > performanceHealth.history_core_limit) {
    messages.push("Core history is stored for the first " + performanceHealth.history_core_limit + " cores.");
  }
  el("performance-status").textContent = messages.join(" ");
  el("performance-status").hidden = !messages.length;
  for (const [key, card] of performanceCards) {
    const core = /^cpu\d+$/.test(key);
    drawPerformanceCard(card, start, range, points.map(row => ({
      time: row.sampled_at, hourly: row.hourly, value: core ? row.cores?.[key] : row[key],
    })));
  }
}

el("performance-range").addEventListener("change", drawPerformance);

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
     for(const context of g.contexts??[]){card.append(make("p","Observed context: "+Object.entries(context).map(([k,v])=>k.replaceAll("_"," ")+": "+v).join(" · ")));}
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
  const get = async path => {
    const response = await fetch(path, {cache: "no-store"});
    if (!response.ok) throw new Error("Unavailable");
    return response.json();
  };
  const [history, incidents] = await Promise.allSettled([get("api/history"), get("api/incidents")]);
  performanceFailed = history.status === "rejected";
  if (!performanceFailed) {
    lastHistory = history.value;
    drawHistory(lastHistory);
  }
  drawPerformance();
  if (incidents.status === "fulfilled") {
    incidentData = incidents.value;
    renderIncidents();
  } else {
    el("incidents").textContent = "Diagnostics unavailable";
  }
  setTimeout(diagnostics, 60000);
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
window.addEventListener("hashchange",()=>{navigate();closeMenu();requestAnimationFrame(() => { if (lastHistory) drawHistory(lastHistory); drawPerformance(); });});navigate();drawPerformance();
function closeMenu(){el("main-nav").classList.remove("open");el("menu-toggle").setAttribute("aria-expanded","false");}
el("menu-toggle").addEventListener("click",()=>{const open=el("main-nav").classList.toggle("open");el("menu-toggle").setAttribute("aria-expanded",String(open));});
for(const link of document.querySelectorAll("#main-nav a"))link.addEventListener("click",closeMenu);

function storageSize(value){
  if(!Number.isFinite(value)||value<0)return "—";
  if(value===0)return "0 B";
  if(value<1024)return value+" B";
  const units=["KiB","MiB","GiB","TiB"];let n=value/1024,i=0;
  while(n>=1024&&i<units.length-1){n/=1024;i++;}
  return n.toFixed(n<10?2:1)+" "+units[i];
}
function storageTable(target,headers,rows,empty,compact=false){
  if(!rows.length){const p=document.createElement("p");p.textContent=empty;target.append(p);return;}
  const wrap=document.createElement("div");wrap.className="storage-table-wrap";
  const table=document.createElement("table");table.className="storage-table"+(compact?" compact":"");
  const head=table.createTHead().insertRow();
  for(const label of headers){const th=document.createElement("th");th.scope="col";th.textContent=label;head.append(th);}
  const body=table.createTBody();
  for(const values of rows){const row=body.insertRow();values.forEach((value,i)=>{const cell=row.insertCell();cell.textContent=value;if(value==="—")cell.title="Not measured";if(i===0)cell.className="storage-name";});}
  wrap.append(table);target.append(wrap);
}
function renderSmart(data,history){
  const target=el("smart-devices"), trends=el("smart-history");
  target.replaceChildren();trends.replaceChildren();
  const rows=data?.devices??[];
  const status=document.createElement("p");
  status.textContent=rows.length?"Last SMART reading: "+new Date(data.sampled_at*1000).toLocaleString():(data?.status==="stale"?"SMART reading expired.":"SMART unavailable. Check hardware access and collector configuration.");
  target.append(status);
  const fields=[["Temperature","temperature_c"," °C"],["Wear used","wear_percent","%"],["Power-on hours","power_on_hours"," h"],["Media errors","media_errors",""],["Critical warning bits","critical_warning",""],["Unsafe shutdowns","unsafe_shutdowns",""],["Reallocated sectors","reallocated_sectors",""],["Pending sectors","pending_sectors",""],["Uncorrectable sectors","uncorrectable_sectors",""],["Interface CRC errors","interface_crc_errors",""]];
  for(const disk of rows){
    const card=document.createElement("article");card.className="smart-card";
    const title=document.createElement("h3");title.textContent=disk.device;card.append(title);
    const health=document.createElement("p");
    const warning=disk.passed===false||disk.critical_warning>0||disk.pending_sectors>0||disk.uncorrectable_sectors>0||disk.media_errors>0||disk.reallocated_sectors>0||disk.wear_percent>=100;
    health.className=warning?"smart-warning":"muted";
    health.textContent=warning?"Attention: reported disk warning or error":disk.passed===true?"SMART self-assessment passed":"Health not verified";
    card.append(health);
    storageTable(card,["Measurement","Value"],fields.map(([label,key,unit])=>[label,Number.isFinite(disk[key])?disk[key]+unit:"—"]),"No measurements",true);
    target.append(card);
  }
  const records=history?.rows??[];
  if(!records.length){trends.textContent="No SMART history yet.";return;}
  const heading=document.createElement("h3");heading.textContent="SMART history · last 30 days";trends.append(heading);
  const devices=[...new Set(records.map(r=>r.device))].slice(0,8);
  for(const device of devices){
    for(const [label,key,unit,max] of [["Temperature","temperature_c","°C",100],["Wear used","wear_percent","%",100]]){
      const samples=records.filter(r=>r.device===device&&Number.isFinite(r[key])&&Number.isFinite(r.sampled_at)).sort((a,b)=>a.sampled_at-b.sampled_at);
      if(!samples.length)continue;
      const title=document.createElement("h3");title.textContent=device+" · "+label;trends.append(title);
      const canvas=document.createElement("canvas");canvas.width=640;canvas.height=180;canvas.setAttribute("aria-label",device+" "+label+" history");trends.append(canvas);
      const ctx=canvas.getContext("2d"), x0=65,x1=625,y0=15,y1=150;
      const limit=Math.max(max,...samples.map(r=>r[key])), first=samples[0].sampled_at,last=samples.at(-1).sampled_at;
      ctx.font="14px system-ui";ctx.fillStyle="#52657a";
      for(let i=0;i<=4;i++){const y=y1-(y1-y0)*i/4;ctx.strokeStyle="#dce5ef";ctx.beginPath();ctx.moveTo(x0,y);ctx.lineTo(x1,y);ctx.stroke();ctx.fillText(Math.round(limit*i/4)+unit,4,y+4);}
      ctx.strokeStyle="#1769d1";ctx.fillStyle="#1769d1";ctx.lineWidth=2;ctx.beginPath();
      let previous=null;
      for(const row of samples){const x=last===first?(x0+x1)/2:x0+(x1-x0)*(row.sampled_at-first)/(last-first),y=y1-(y1-y0)*row[key]/limit;if(previous===null||row.sampled_at-previous>7200)ctx.moveTo(x,y);else ctx.lineTo(x,y);previous=row.sampled_at;}
      ctx.stroke();for(const row of samples){const x=last===first?(x0+x1)/2:x0+(x1-x0)*(row.sampled_at-first)/(last-first);ctx.fillRect(x-1,y1-(y1-y0)*row[key]/limit-1,3,3);}
      const note=document.createElement("small");note.textContent=samples.length+" hourly observations · latest "+samples.at(-1)[key]+unit;trends.append(note);
    }
  }
}
async function storageStats(){
  try{
    const r=await fetch("api/storage",{cache:"no-store"});
    if(!r.ok)throw new Error();
    const d=await r.json(), disk=d.filesystem??{}, b=d.backups??{};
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
    const coverage=b.coverage??{};
    const coverageTarget=el("backup-coverage");coverageTarget.replaceChildren();
    storageTable(coverageTarget,["App","Last backup","Backup size*","Restore"],(coverage.apps??[]).map(app=>[
      appRows.find(a=>a.slug===app.slug)?.name??app.slug.replace(/^[a-f0-9]{8}_/,"").replace(/_/g," "),
      app.last_backup?new Date(app.last_backup).toLocaleDateString():"—",
      Number.isFinite(app.backup_size_mb)?app.backup_size_mb.toFixed(1)+" MB":"—",
      app.restore_verified?"Verified":"Not verified"
    ]),"Backup membership unavailable or collecting.");
    if(coverage.apps?.length){const note=document.createElement("small");note.textContent="* Whole backup size, not app size. — = not verified.";coverageTarget.append(note);}
    const files=d.visible_files??{}, attr=d.attribution??{}, daily=d.daily_database??{}, health=d.disk_health??{};
    const size=storageSize;
    const visible=el("visible-files");
    visible.replaceChildren();
    const summary=document.createElement("p");
    summary.textContent="Total: "+size(files.bytes)+" · Databases: "+size(files.database_candidate_bytes)+" · Archives: "+size(files.archive_candidate_bytes);
    visible.append(summary);
    storageTable(visible,["File","Size"],(files.largest??[]).map(item=>[item.path,size(item.bytes)]),"No file measurements available",true);
    const apps=(attr.apps??[]).slice().sort((a,b)=>(b.reported_bytes??-1)-(a.reported_bytes??-1));
    const appTarget=el("app-storage");appTarget.replaceChildren();
    storageTable(appTarget,["App","Total*","Data","Config"],apps.map(item=>[appRows.find(a=>a.slug===item.slug)?.name??item.slug.replace(/^[a-f0-9]{8}_/,"").replace(/_/g," "),size(item.reported_bytes),size(item.data_bytes),size(item.config_bytes)]),"Per-app storage unavailable");
    const note=document.createElement("small");note.textContent="* Total of reported categories only. — = not measured; Docker layers excluded.";appTarget.append(note);
    const dailyTarget=el("daily-storage");dailyTarget.replaceChildren();
    const delta=document.createElement("p");delta.textContent=daily.delta_bytes==null?"Daily change unavailable: need two consecutive complete days":"Daily change: "+(daily.delta_bytes>=0?"+":"−")+size(Math.abs(daily.delta_bytes));dailyTarget.append(delta);
    storageTable(dailyTarget,["Date","Database size"],(daily.rows??[]).map(row=>[row.day,size(row.database_bytes)]),"No daily measurements",true);
    el("disk-health").textContent=health.lifetime_used_percent==null?"Not reported by Supervisor. Full SMART diagnostics unavailable.":fmt(health.lifetime_used_percent)+" estimated lifetime used"+(health.warning?" · Warning":"");
    renderSmart(d.smart,d.smart_history);
    const breakdown=el("disk-breakdown");breakdown.replaceChildren();
    storageTable(breakdown,["Category","Size"],(attr.items??[]).map(item=>[item.category.replace(/_/g," "),size(item.used_bytes)]),"Category data unavailable",true);
    const rows=(b.backups??[]).map(item=>{const p=document.createElement("p");p.textContent=new Date(item.date).toLocaleString()+" · "+item.type+" · "+(typeof item.size_mb==="number"?item.size_mb.toFixed(1)+" MB":"Size unavailable");return p;});
    el("backup-list").replaceChildren(...rows);if(!rows.length)el("backup-list").textContent="Backup inventory: "+(b.status??"collecting");
  }catch{el("backup-list").textContent="Storage diagnostics unavailable";}
  finally{setTimeout(storageStats,300000);}
}
storageStats();

el("history").addEventListener("pointermove",e=>{if(!lastHistory?.length)return;const rect=e.currentTarget.getBoundingClientRect();const fraction=Math.max(0,Math.min(1,((e.clientX-rect.left)/rect.width*e.currentTarget.width-44)/(e.currentTarget.width-56)));const range=Number(el("trend-range").value), target=Date.now()/1000-range*(1-fraction);const nearest=lastHistory.reduce((a,b)=>Math.abs(a.sampled_at-target)<Math.abs(b.sampled_at-target)?a:b);el("chart-hover").textContent=Math.abs(nearest.sampled_at-target)>(range>86400?3600:120)?"No sample at this time":new Date(nearest.sampled_at*1000).toLocaleString()+" · CPU "+fmt(nearest.cpu)+" · RAM "+fmt(nearest.ram)+" · Swap "+fmt(nearest.swap);});
el("history").addEventListener("pointerleave",()=>{el("chart-hover").textContent="";});

window.addEventListener("resize", () => { if (lastHistory) drawHistory(lastHistory); drawPerformance(); });

const securityLabels={
 non_root:["Non-root process","The app should run without root privileges."],
 effective_capabilities:["Linux capabilities","The running process should have no effective Linux capabilities."],
 no_new_privileges:["Privilege escalation protection","NoNewPrivs prevents gaining new privileges through exec. If ATTENTION appears, update Pro; do not disable Home Assistant protection mode or grant additional privileges. The check is local to this process."],
 private_data_directory:["Private diagnostics directory","The directory must be owned by this app and inaccessible to other users."],
 installed_image_cves:["Pro release vulnerabilities","Scan coverage for the matching Pro build is shown below."],
 other_app_security_checks:["Other applications’ internal checks","Imported app checks are partial evidence; review individual app coverage below."]
};
const appEvidenceStates = {
  reported: "App-local checks",
  no_checks_reported: "Export contains no local checks",
  feed_unavailable: "Authenticated report unavailable",
  not_imported: "No report imported",
  version_mismatch: "Report version differs from installed version",
  stale: "Report expired",
};
const cveEvidenceStates = {
  unavailable: "Scan evidence unavailable",
  identity_mismatch: "Scan does not match this build",
  identity_unavailable: "Build identity unavailable",
  stale: "Scan evidence is older than 30 days",
};

function node(tag, value) {
  const item = document.createElement(tag);
  item.textContent = value;
  return item;
}

function securityEvidence(data) {
  const scan = data.cve ?? {};
  const view = el("security-cves");
  view.replaceChildren();
  if (scan.status === "matched_build") {
    view.append(node("strong", scan.total + " findings · " + scan.fixable + " with fixes reported"),
      node("p", scan.version + " · " + scan.architecture + " · " + new Date(scan.scanned_at * 1000).toLocaleString()),
      node("p", "Published image digest: " + scan.digest),
      node("p", "Matched to the running Pro build identifier, not independently verified installed digest. Package coverage: " + scan.coverage.join(", ") + "."));
    const list = document.createElement("details");
    list.append(node("summary", scan.truncated ? "Show first " + scan.findings.length + " findings" : "Show findings"));
    const rows = document.createElement("ul");
    for (const item of scan.findings) {
      rows.append(node("li", item.id + " · " + item.severity + " · " + item.package + " "
        + item.installed + " · " + (item.fixed ? "Fix: " + item.fixed : "No fix reported")));
    }
    if (scan.findings.length) {
      list.append(rows);
      view.append(list);
    }
  } else {
    view.append(node("p", cveEvidenceStates[scan.status] ?? "Waiting for release evidence"));
  }

  const appSelect = el("security-app");
  const previous = appSelect.value;
  const apps = data.apps ?? [];
  const placeholder = node("option", apps.length ? "Select an app" : "No supported apps available");
  placeholder.value = "";
  appSelect.replaceChildren(placeholder);
  for (const app of apps) {
    const option = node("option", app.app + " · " + app.slug);
    option.value = app.slug;
    appSelect.append(option);
  }
  if (apps.some(app => app.slug === previous)) appSelect.value = previous;
  const reports = el("security-apps");
  reports.replaceChildren();
  if (!apps.length) {
    const message = data.inventory_status === "unavailable" ? "Supervisor app inventory unavailable" : "No supported apps detected";
    reports.append(node("p", message));
  }
  for (const app of apps) {
    const item = document.createElement("details");
    item.append(node("summary", app.app + " · " + (app.version ?? "Version unavailable") + " · " + appEvidenceStates[app.status]),

      node("p", app.update_available === true ? "Update available: " + (app.version_latest ?? "version unavailable")
        : app.update_available === false ? "No update reported" : "Update status unavailable"));
    const verified = app.scan;
    if (verified && app.cve_status === "matched_installed") {
      item.append(node("p", "Verified installed image · " + verified.architecture + " · " + verified.digest),
        node("p", new Date(verified.scanned_at * 1000).toLocaleString() + " · " + verified.coverage.join(", ")
          + " · " + verified.total + " findings · " + verified.fixable + " fixable"
          + (verified.truncated ? " (first " + verified.findings.length + " shown)" : "")));
      for (const finding of verified.findings) {
        item.append(node("p", [finding.id, finding.severity, finding.package, finding.installed,
          finding.fixed ? "Fix: " + finding.fixed : "No fix reported"].join(" · ")));
      }
    } else {
      item.append(node("p", "Installed image unverified · " + (app.cve_status ?? "unavailable").replaceAll("_", " ")));
    }
    if (app.checked_at) item.append(node("p", (app.source === "authenticated_feed"
      ? "Authenticated report · " : "Administrator-imported report · ")
      + new Date(app.checked_at).toLocaleString()));
    for (const check of app.checks) {
      item.append(node("p", check.key + " · " + check.status + " · " + check.remediation));
    }
    reports.append(item);
  }

  historyData = {records: data.history ?? [], storage: data.history_storage};
  renderSecurityHistory();
}

let historyData = {records: []};
function renderSecurityHistory() {
  const history = el("security-history");
  const start = Date.now() / 1000 - Number(el("security-history-range").value);
  const records = historyData.records.filter(row => row.sampled_at >= start);
  history.replaceChildren();
  if (historyData.storage === "unavailable") history.append(node("p", "Security history could not be saved"));
  if (!records.length) history.append(node("p", "No observations in this time range"));
  const rows = document.createElement("ul");
  for (const row of records.reverse()) {
    const findings = row.cve.total == null ? "scan unverified" : row.cve.total + " scan findings";
    const local = Object.values(row.checks);
    const attention = local.filter(status => status === "warning" || status === "error").length;
    rows.append(node("li", new Date(row.sampled_at * 1000).toLocaleString() + " · "
      + (row.build.version ?? "Unknown build") + " · " + attention + " local checks need attention"
      + " · " + findings + " · " + (row.apps.reported ?? 0) + " app reports"));
  }
  if (records.length) history.append(rows);
}
el("security-history-range").addEventListener("change", renderSecurityHistory);

async function changeAppReport(remove) {
  const slug = el("security-app").value;
  const status = el("security-import-status");
  if (!slug) { status.textContent = "Select an installed app."; return; }
  const file = el("security-file").files[0];
  const body = {slug};
  if (remove) body.remove = true;
  else if (!file || file.size > 190 * 1024) {
    status.textContent = "Choose a security report smaller than 190 KiB.";
    return;
  } else {
    try { body.report = JSON.parse(await file.text()); }
    catch { status.textContent = "The selected file is not valid JSON."; return; }
  }
  try {
    const response = await fetch("api/security/reports", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Security-Center-Import": "1"},
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) { status.textContent = data.error ?? "Could not save report."; return; }
    status.textContent = remove ? "Report removed." : "Report imported.";
    el("security-file").value = "";
    await securityChecks();
  } catch {
    status.textContent = "Could not save report.";
  }
}

el("security-import").addEventListener("submit", event => {
  event.preventDefault();
  changeAppReport(false);
});
el("security-remove").addEventListener("click", () => changeAppReport(true));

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
  securityEvidence(data);
  const counts={ok:0,warning:0,unknown:0};for(const check of data.checks??[])counts[Object.hasOwn(counts,check.status)?check.status:"unknown"]++;
  el("security-run-status").textContent="Checked "+new Date().toLocaleString()+" · "+counts.ok+" passed · "+counts.warning+" attention · "+counts.unknown+" not verified";
 }catch{el("security-checks").textContent="Security check results unavailable.";el("security-run-status").textContent="Check failed; retry or inspect app logs.";}
 finally{securityBusy=false;el("security-run").disabled=false;securityTimer=setTimeout(securityChecks,60000);}

}
el("security-run").addEventListener("click",securityChecks);
securityChecks();

for(const action of ["prepare","remove"]){
  el("migration-"+action).addEventListener("click",async()=>{
    if(!window.confirm(action==="prepare"?"Share supported history locally?":"Remove only the local handoff?"))return;
    try{
      const response=await fetch("api/migration/"+action,{method:"POST",headers:{"X-Security-Center-Migration":"1"}});
      if(!response.ok)throw Error();
      el("migration-status").textContent=action==="prepare"?"Local snapshot prepared.":"Local snapshot removed.";
    }catch{el("migration-status").textContent="Local handoff unavailable. Check shared directory permissions.";}
  });
}
