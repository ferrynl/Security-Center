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
  } catch { el("status").textContent = "Diagnostics unavailable; previous values may be stale."; }
  finally { setTimeout(refresh, 15000); }
}
refresh();
