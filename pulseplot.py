"""Inspect QNX SDP 8.0 slog2info -f -S captures, entirely on the host."""
from __future__ import annotations

import argparse
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import re


ROW = re.compile(
    r"^(\d{1,15})\.(\d{3})\s+([\w.-]{1,110}\.\d+)\s+([\w.-]{1,80})(\*?)\s+"
    r"(\d{1,5})\s+SLOG2_(SHUTDOWN|CRITICAL|ERROR|WARNING|NOTICE|INFO|DEBUG1|DEBUG2)(?:\s|$)"
)


def analyze(lines, limit):
    if limit < 1:
        raise ValueError("The gap budget must be positive.")
    groups = defaultdict(list)
    last_ms = {}
    segments = defaultdict(int)
    skipped = 0
    for n, line in enumerate(lines, 1):
        if n > 150000:
            raise ValueError("Capture too large. Export one buffer set at a time.")
        if not line.strip():
            continue
        match = ROW.match(line.strip())
        if not match:
            skipped += 1
            continue
        seconds, ms, process, buf, oldest, code, severity = match.groups()
        # A buffer marker can arrive on any code. Establish continuity before
        # grouping by code so even infrequent streams see the boundary.
        clock_ms = 1000 * int(seconds) + int(ms)
        channel = (process, buf)
        if oldest or (channel in last_ms and clock_ms < last_ms[channel]):
            segments[channel] += 1
        last_ms[channel] = clock_ms
        key = (process, buf, int(code))
        groups[key].append((clock_ms, n, segments[channel], severity))
    if not groups:
        raise ValueError("No valid slog2info -f -S rows. Omit -a and -t.")
    records = []
    for (process, buf, code), events in groups.items():
        gaps = []
        resets = 0
        for prev, cur in zip(events, events[1:]):
            if cur[2] != prev[2]:
                resets += 1
                continue
            gaps.append((cur[0] - prev[0], prev[1], cur[1]))
        ordered = sorted(gaps)
        p95 = ordered[(95 * len(ordered) - 1) // 100][0] if ordered else None
        longest = max(gaps, default=None)
        records.append(dict(
            stream=f"{process} / {buf} / {code}", events=len(events), gaps=len(gaps),
            p95_ms=p95, peak_ms=longest[0] if longest else None,
            peak_lines=list(longest[1:]) if longest else [],
            over=sum(t > limit for t, _, _ in gaps), breaks=resets,
            warnings=sum(item[-1] in {"WARNING", "ERROR", "CRITICAL", "SHUTDOWN"} for item in events),
            recent_ms=[t for t, _, _ in gaps[-60:]],
        ))
    records.sort(key=lambda r: (-r["over"], -(r["peak_ms"] or 0), r["stream"]))
    return {"budget_ms": limit, "skipped": skipped, "streams": records,
            "events": sum(row["events"] for row in records), "over": sum(row["over"] for row in records)}


def report(data, synthetic):
    budget = data["budget_ms"]
    title = "Synthetic example" if synthetic else "User-supplied capture"
    cards = []
    for row in data["streams"]:
        recent = row["recent_ms"]
        peak = max([budget, *recent])
        bars = "".join(
            f'<i class="{"late" if gap > budget else "ok"}" style="height:{max(2, 100*gap/peak):.2f}%">'
            f'<span>{gap} ms</span></i>' for gap in recent)
        src = " → ".join(map(str, row["peak_lines"])) or "—"
        stats = [(k, row[key]) for k, key in [
            ("Events", "events"), ("Over budget", "over"), ("P95 · ms", "p95_ms"),
            ("Peak · ms", "peak_ms"), ("Warnings+", "warnings"), ("Breaks", "breaks")]]
        metrics = "".join(f'<div><small>{k}</small><b>{v if v is not None else "—"}</b></div>' for k,v in stats)
        cards.append(f'''<article><h2>{escape(row["stream"])}</h2><section>{metrics}</section>
        <div class="chart"><div class="line" style="bottom:{100*budget/peak:.2f}%"></div>{bars}</div>
        <footer>Last {len(recent)} of {row["gaps"]} valid intervals · Peak at input lines {src}</footer></article>''')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>PulsePlot · Capture review</title>
    <style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f3f4ef;color:#102e35;font:16px/1.55 system-ui}}
    main{{max-width:920px;margin:auto;padding:5vw 18px}}header,footer,small{{font:13px/1.6 monospace}}
    header{{color:#165c54;letter-spacing:1px}}h1{{font-size:clamp(32px,5vw,55px);letter-spacing:-2px;margin:8px 0}}
    h2{{font:600 17px monospace;margin:0 0 18px;overflow-wrap:anywhere}}b{{display:block;font-size:26px}}
    article{{background:white;border:1px solid #d3ded9;border-radius:14px;padding:24px;margin:24px 0}}
    section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:10px}}
    .chart{{display:flex;gap:3px;align-items:flex-end;position:relative;height:134px;margin:27px 0 10px;background:#f7faf7}}
    i{{flex:1;max-width:70px;border-radius:4px 4px 0 0;position:relative;background:#187b70}}
    .late{{background:#cb5329}}.line{{position:absolute;border-top:2px dashed #345251;inset-inline:0;z-index:1}}
    span{{display:none;position:absolute;bottom:100%;white-space:nowrap;background:#102e35;color:white;padding:4px;z-index:2}}
    i:hover span{{display:block}}footer,small{{color:#526661}}
    </style><main><header>PULSEPLOT / QNX 8.0 · {title}</header>
    <h1>{data["over"]} {"gap" if data["over"] == 1 else "gaps"} over {budget} ms</h1>
    <p>{data["events"]} events · {len(cards)} streams · {data["skipped"]} unparsed lines</p>
    <p>Orange bars exceed the dashed budget. Each stream keeps its own vertical scale.
    Breaks mark backwards time or an oldest-packet flag. Logging gaps alone cannot establish missed deadlines.</p>
    {"".join(cards)}<footer>Local report · Message bodies excluded</footer></main></html>'''


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("capture", type=Path)
    ap.add_argument("--budget-ms", type=int, default=25)
    ap.add_argument("--html", type=Path)
    ap.add_argument("--synthetic", action="store_true")
    args = ap.parse_args()
    try:
        if args.html and (args.html.resolve() == args.capture.resolve() or args.html.suffix.lower() != ".html"):
            raise ValueError("Choose a separate .html output file.")
        with args.capture.open(encoding="utf-8-sig", errors="replace") as f:
            data = analyze(f, args.budget_ms)
        if args.html:
            args.html.write_text(report(data, args.synthetic), encoding="utf8")
        print(json.dumps(data))
    except (OSError, ValueError) as error:
        ap.error(str(error))
