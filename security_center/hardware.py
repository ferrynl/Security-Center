"""Read only explicitly named CPU sensor files, never device contents."""
from pathlib import Path
import math
import platform

def hardware_snapshot(proc="/proc", sys="/sys"):
    model = None
    mhz = []
    try:
        for line in (Path(proc)/"cpuinfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "model name" and not model:
                model = value.strip()[:160]
            if key.strip() == "cpu MHz":
                try:
                    v = float(value)
                    if math.isfinite(v) and 0 < v < 20000:
                        mhz.append(v)
                except ValueError:
                    pass
    except OSError:
        pass
    temperatures = []
    for zone in sorted((Path(sys)/"class/thermal").glob("thermal_zone*"))[:64]:
        try:
            kind = (zone/"type").read_text().strip().lower()
            if kind not in ("x86_pkg_temp", "cpu-thermal", "cpu_thermal", "cpu"):
                continue
            value = float((zone/"temp").read_text())/1000
            if math.isfinite(value) and -20 <= value <= 150:
                temperatures.append(value)
        except (OSError, ValueError):
            pass
    return {"architecture": platform.machine(), "cpu_model": model,
            "average_mhz": round(sum(mhz)/len(mhz), 1) if mhz else None,
            "cpu_temperature_c": max(temperatures) if temperatures else None,
            "scope": "container-visible procfs and CPU thermal zones; missing readings are unknown"}
