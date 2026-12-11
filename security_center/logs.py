"""Bounded local log classification. Never return raw log payloads."""
import re
from collections import Counter, deque
from datetime import datetime

RULES = (
    ("oom", "critical", r"out of memory|oom-kill|oom killer|killed process .*total-vm"),
    ("storage_error", "critical", r"i/o error|ext4-fs error|no space left on device"),
    ("websocket_backlog", "warning", r"client unable to keep up|reached \d+ pending messages"),
    ("build_activity", "info", r"docker-buildx|docker build|cc1plus|\bcmake\b"),
    ("tunnel_failure", "warning", r"cloudflared.*(?:error|failed|disconnect|killed)"),
    ("mqtt_timeout", "warning", r"(?:mqtt|mosquitto).*(?:timeout|no ack|timed out)"),
    ("unclean_shutdown", "warning", r"shutdown cleanly|unfinished session"),
    ("service_timeout", "warning", r"timeout connecting to supervisor"),
    ("invalid_configuration", "warning", r"unacceptable character|unable to load .*\.yaml"),
)
SOURCES = frozenset(("core", "supervisor", "host", "addon", "cloudflare", "mqtt"))
STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?)")


def analyze_logs(lines, source, *, max_lines=5000, max_events=500):
    """Classify a bounded iterable; export only fixed categories and parsed timestamps."""
    if source not in SOURCES:
        raise ValueError("Unsupported log source")
    if not 1 <= max_lines <= 10000 or not 1 <= max_events <= 1000:
        raise ValueError("Invalid resource limits")
    events = deque(maxlen=max_events)
    counts = Counter()
    seen = 0
    truncated = False
    for line in lines:
        if seen >= max_lines:
            truncated = True
            break
        seen += 1
        if not isinstance(line, str):
            continue
        line = line[:8192]
        stamp = STAMP.match(line)
        timestamp = None
        if stamp:
            try:
                timestamp = datetime.fromisoformat(stamp[1]).isoformat()
            except ValueError:
                pass
        for category, severity, pattern in RULES:
            if re.search(pattern, line, re.IGNORECASE):
                counts[category] += 1
                events.append(dict(source=source, category=category, severity=severity, timestamp=timestamp))
    return dict(source=source, lines_scanned=seen, input_truncated=truncated,
                events_truncated=sum(counts.values()) > len(events), counts=dict(counts),
                events=list(events))
