"""Browser regression coverage using local fixtures, never a real HA token."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]/"standalone"
NOW=datetime.now(timezone.utc).timestamp()
FIXTURES={
"health":{"build":{"version":"0.2.0-beta.5","sha":"a"*40},"hardware":{"cpu_model":"Test CPU","architecture":"x86_64","average_mhz":2900,"cpu_temperature_c":50},"sampled_at":NOW,"history_storage":"ok","cpu":{"utilization_percent":20,"cores":{"cpu0":20}},"memory":{"ram":{"used_percent":30},"swap":{"used_percent":10}}},
"history":[{"sampled_at":NOW-25*3600,"cpu":12,"hourly":True}] + [
    {"sampled_at":NOW-60*i,"cpu":20+i%15,"ram":30,"swap":10,"cpu_pressure":1.4,
     "cores":{"cpu0":20,"cpu33":25}, "average_mhz":2800+i,"cpu_temperature_c":50}
    for i in range(263,0,-1)
],
"incidents":{k:{"status":"ok","report":{"lines_scanned":199,"events":[],"groups":[{"category":"storage_error","severity":"critical","count":12,"first_seen":"2026-12-11T09:26:46+01:00","last_seen":"2026-12-11T09:27:43+01:00","undated":0}] if k=="host" else []}} for k in ("core","host","supervisor")},
"apps":{"status":"collecting_stats","tunnel":"app_started","apps":[{"slug":"cloudflare_tunnel","state":"started","cpu_percent":1,"memory_bytes":100}]},
"storage":{"filesystem":{"total_bytes":503266492416,"used_bytes":145000000000,"free_bytes":336000000000,"used_percent":29},"backups":{"backups":[{"date":"2026-12-11T13:00:00+01:00","size_mb":3220,"type":"partial"},{"date":"2026-12-11T10:00:00+01:00","size_mb":14136,"type":"partial"},{"date":"2026-12-11T09:00:00+01:00","size_mb":5700,"type":"partial"}],"growth":{"percent":-77.2,"warning":False}},"attribution":{"apps":[{"slug":"test_app","reported_bytes":100}]},"daily_database":{"rows":[]},"disk_health":{"lifetime_used_percent":85,"warning":True}},
"security":{"scope":"Security Center Pro runtime only","checks":[{"key":"non_root","status":"ok"},{"key":"effective_capabilities","status":"warning"},{"key":"installed_image_cves","status":"unknown"}]},
"export":{"schema_version":1}
}

FIXTURES["security"].update({
    "inventory_status": "available",
    "cve": {"status": "matched_build", "version": "0.2.0-beta.5", "architecture": "amd64",
            "scanned_at": NOW, "digest": "sha256:" + "b" * 64, "total": 1, "fixable": 1,
            "coverage": ["os-pkgs"], "findings": [{"id": "CVE-fixture", "severity": "HIGH",
            "package": "example", "installed": "1", "fixed": "2"}]},
    "apps": [{"app": "Christmas Control Center", "slug": "local_twinkly_kerst", "version": "2.0.3",
              "status": "not_imported", "checks": []}],
    "history": [{"sampled_at": NOW, "build": {"version": "0.2.0-beta.5"}, "cve": {"total": 1},
                 "checks": {"non_root": "ok"}, "apps": {"reported": 0}}],
})
FIXTURES["security"]["apps"][0].update(
    cve_status="matched_installed",
    scan=dict(FIXTURES["security"]["cve"], status="matched_installed",
              findings=[{"id": "CVE-app", "severity": "LOW", "package": "demo", "installed": "1", "fixed": "3"}]))
FIXTURES["security/reports"] = {"status": "saved"}
FIXTURES["storage"]["smart"] = {"status":"partial","sampled_at":NOW,"devices":[
    {"device":"nvme0n1","passed":True,"temperature_c":42,"wear_percent":5,"media_errors":0},
    {"device":"sda","passed":False,"pending_sectors":2}]}
FIXTURES["storage"]["smart_history"] = {"status":"reported","rows":[
    {"device":"nvme0n1","sampled_at":NOW-3600,"temperature_c":40,"wear_percent":5},
    {"device":"nvme0n1","sampled_at":NOW,"temperature_c":42,"wear_percent":5}]}

FIXTURES["storage"]["attribution"]["apps"] = [
    {"slug":"12345678_small_app","reported_bytes":1024,"data_bytes":1024,"config_bytes":None},
    {"slug":"23e0b5b5_ha_bandwidth","reported_bytes":6*1024**3,"data_bytes":6*1024**3,"config_bytes":0},
]
FIXTURES["storage"]["visible_files"] = {"status":"ok","bytes":1024,"database_candidate_bytes":0,
    "archive_candidate_bytes":0,"largest":[{"path":"history.json","bytes":1024}]}
FIXTURES["storage"]["daily_database"] = {"delta_bytes":0,"rows":[{"day":"2026-12-12","database_bytes":0}]}
FIXTURES["storage"]["backups"]["coverage"] = {"apps":[
    {"slug":"23e0b5b5_ha_bandwidth","last_backup":"2026-12-12T10:00:00+01:00",
     "backup_size_mb":123.5,"restore_verified":False}]}


def route_request(route):
    path=route.request.url.split("http://sc.test/",1)[-1]
    if path.startswith("api/"):
        route.fulfill(json=FIXTURES[path[4:]])
    else:
        name=path or "index.html"
        route.fulfill(path=ROOT/name,headers={"Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'"})

with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in (360,1280):
        page=browser.new_page(viewport={"width":width,"height":800})
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.route("http://sc.test/**",route_request)
        page.goto("http://sc.test/")
        page.wait_for_function("document.getElementById('cpu').textContent === '20.0%'")
        def go(section):
            if width==360:
                page.locator("#menu-toggle").click()
                assert page.locator("#menu-toggle").get_attribute("aria-expanded")=="true"
            page.locator('nav a[href="#'+section+'"]').click()
            assert page.locator("#"+section).is_visible()
            if width==360:
                assert page.locator("#menu-toggle").get_attribute("aria-expanded")=="false"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert "BETA 5" in page.locator("#build-version").inner_text()
        go("performance")
        page.locator('[data-metric="cpu33"] .performance-chart-note').get_by_text("263 samples").wait_for()
        assert page.locator("#performance-detail").get_by_text("20.0%",exact=True).count()==2
        charts = page.locator("#performance-detail canvas")
        assert charts.count() == 10
        assert page.locator('[data-metric="io_pressure"] .performance-chart-note').inner_text() == "No measurements in this range"
        temperature = page.locator('[data-metric="cpu_temperature_c"]')
        assert temperature.locator("strong").inner_text() == "50.0 °C"
        temperature.locator("canvas").press("End")
        assert "50.0 °C" in temperature.locator(".performance-chart-note").inner_text()
        assert page.locator('[data-metric="cpu33"] .performance-chart-note').inner_text() == "263 samples"
        page.locator("#performance-range").select_option("604800")
        cpu = page.locator('[data-metric="cpu"]')
        cpu.locator("canvas").press("Home")
        assert "12.0% · Hourly average" in cpu.locator(".performance-chart-note").inner_text()
        go("security")
        page.get_by_text("Non-root process",exact=True).wait_for()
        for status in ("PASS","ATTENTION","NOT VERIFIED"):
            assert page.locator("#security-checks").get_by_text(status,exact=True).is_visible()
        with page.expect_response("http://sc.test/api/security"):
            page.locator("#security-run").click()
        page.get_by_text("1 passed",exact=False).wait_for()
        page.get_by_text("1 findings · 1 with fixes reported", exact=True).wait_for()
        page.get_by_text("Show findings", exact=True).click()
        page.get_by_text("CVE-fixture · HIGH · example 1 · Fix: 2", exact=True).wait_for()
        details = page.locator("#security-apps details").first
        details.locator("summary").click()
        assert "Verified installed image" in details.inner_text()
        assert "CVE-app" in details.inner_text() and "Fix: 3" in details.inner_text()
        page.locator("#security-app").select_option("local_twinkly_kerst")
        page.locator("#security-file").set_input_files({
            "name": "report.json", "mimeType": "application/json", "buffer": b"{}",
        })
        with page.expect_request("http://sc.test/api/security/reports") as upload:
            page.locator("#security-import button[type=submit]").click()
        assert upload.value.headers["x-security-center-import"] == "1"
        assert upload.value.post_data_json["slug"] == "local_twinkly_kerst"
        page.get_by_text("Report imported.", exact=True).wait_for()
        assert "1 scan findings" in page.locator("#security-history").inner_text()
        go("applications")
        page.get_by_text("cloudflare_tunnel",exact=False).wait_for()
        assert "app_started" in page.locator("#tunnel").inner_text()
        assert "collecting_stats" in page.locator("#app-status").inner_text()
        go("logs")
        for source in ("core","host","supervisor"):
            page.get_by_text(source+" · Collection: ok",exact=True).wait_for()
        page.get_by_text("CRITICAL · Storage I/O error · 12 occurrences",exact=True).click()
        page.get_by_text("Recommended checks:",exact=False).wait_for()
        page.locator("#incident-severity").select_option("warning")
        assert page.get_by_text("CRITICAL · Storage I/O error · 12 occurrences",exact=True).count()==0
        page.locator("#incident-severity").select_option("all")
        go("storage")
        page.get_by_text("14136.0 MB",exact=False).wait_for()
        assert page.locator("#backup-growth").inner_text()=="-77.2%"
        page.locator("#smart-devices").get_by_text("42 °C",exact=True).wait_for()
        assert page.locator("#smart-devices .smart-card").count()==2
        assert page.locator("#smart-devices").get_by_text("Attention: reported disk warning or error",exact=True).is_visible()
        assert page.locator("#smart-history canvas").count()==2
        assert page.locator("#smart-history").get_by_text("2 hourly observations · latest 42°C",exact=True).is_visible()

        table=page.locator("#app-storage table")
        assert table.locator("thead th").all_text_contents()==["App","Total*","Data","Config"]
        rows=table.locator("tbody tr")
        assert rows.count()==2
        assert rows.nth(0).locator("td").all_text_contents()==["ha bandwidth","6.00 GiB","6.00 GiB","0 B"]
        assert rows.nth(1).locator("td").all_text_contents()==["small app","1.00 KiB","1.00 KiB","—"]
        assert rows.nth(1).locator("td").last.get_attribute("title")=="Not measured"
        assert page.locator("#visible-files table").get_by_text("1.00 KiB",exact=True).is_visible()
        assert page.locator("#daily-storage table").get_by_text("0 B",exact=True).is_visible()
        assert page.locator("#backup-coverage table").get_by_text("123.5 MB",exact=True).is_visible()
        assert page.locator("#backup-coverage table").get_by_text("Not verified",exact=True).is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        assert page.locator("#backup-chart").evaluate("""c=>{const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=0;i<d.length;i+=4)if(d[i]===180&&d[i+1]===83&&d[i+2]===9)return true;return false;}""")
        assert page.locator("#backup-chart").evaluate("c=>c.getContext('2d').font").startswith("18px")
        go("overview")
        page.wait_for_function("""()=>{const c=document.getElementById("history");const d=c.getContext("2d").getImageData(0,0,c.width,c.height).data;for(let i=0;i<d.length;i+=4)if(d[i]===23&&d[i+1]===105&&d[i+2]===209&&d[i+3]>0)return true;return false;}""")
        page.locator("#trend-range").select_option("2592000")
        page.locator("#trend-series").select_option("pressure")
        assert not errors,errors
        page.close()
    browser.close()
