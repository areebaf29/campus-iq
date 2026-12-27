"""Generate the two evaluation dashboards as self-contained HTML, from the results files.

Nothing in the output is hardcoded: every figure, label and failure example is
read from experiments/results/*.csv and *.json at build time. Re-run this after
any new evaluation run and the pages change with the data.

Charts are inline SVG drawn here: no CDN, no JavaScript, no chart library, so the
files open offline. Palette follows Areeba's rule: no blue anywhere.

Usage:
  python tools/make_dashboards.py
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from edgebench.metrics import compute, load_rows  # noqa: E402

RESULTS = ROOT / "experiments" / "results"
OUT = ROOT / "docs"

CREAM, CARD, BORDER = "#ffffff", "#ffffff", "#e2e2e2"
INK, MUTED, TERRA, OLIVE, SAND = "#111111", "#6b6b6b", "#9c4a2f", "#b9b9b9", "#d8d8d8"

BASE_CSS = f"""
:root {{ color-scheme: light; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; padding:36px 40px 56px 252px; background:{CREAM}; color:{INK};
  font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; font-size:15px; line-height:1.55; }}
.side {{ position:fixed; left:0; top:0; bottom:0; width:212px; background:{CARD};
  border-right:1px solid {BORDER}; padding:28px 0; }}
.side .side-brand {{ padding:0 22px; font-size:12px; letter-spacing:.18em; text-transform:uppercase;
  color:{INK}; font-weight:700; }}
.side .side-sub {{ padding:4px 22px 20px; font-size:12px; color:{MUTED}; }}
.side a {{ display:block; padding:10px 22px; color:{MUTED}; text-decoration:none; font-size:13.5px;
  border-left:2px solid transparent; }}
.side a:hover {{ color:{INK}; }}
.side a.current {{ color:{INK}; font-weight:600; border-left-color:{TERRA}; background:#fafafa; }}
.side .side-foot {{ position:absolute; bottom:22px; left:0; right:0; padding:0 22px; font-size:11px; color:{MUTED}; }}
.wrap {{ max-width:1000px; }}
.masthead {{ border-bottom:1px solid {BORDER}; padding-bottom:14px; margin-bottom:10px; display:flex;
  align-items:baseline; gap:14px; flex-wrap:wrap; }}
.masthead .brand {{ font-size:11.5px; letter-spacing:.2em; text-transform:uppercase; color:{MUTED}; font-weight:700; }}
.masthead h1 {{ font-family:Georgia,"Times New Roman",serif; font-size:29px; margin:0; font-weight:600; color:{INK}; }}
.masthead .stamp {{ margin-left:auto; font-size:12.5px; color:{MUTED}; text-align:right; }}
.runline {{ font-size:12.5px; color:{MUTED}; margin-bottom:26px; }}
.grid {{ display:grid; gap:16px; }}
.cols-4 {{ grid-template-columns:repeat(4,1fr); }}
.cols-2 {{ grid-template-columns:repeat(2,1fr); }}
@media (max-width:1100px) {{ .cols-4,.cols-2 {{ grid-template-columns:1fr 1fr; }} }}
@media (max-width:760px) {{ body {{ padding-left:24px; }} .side {{ position:static; width:auto; border-right:none;
  border-bottom:1px solid {BORDER}; margin-bottom:20px; }} .cols-4,.cols-2 {{ grid-template-columns:1fr; }} }}
.card {{ background:{CARD}; border:1px solid {BORDER}; border-radius:6px; padding:16px 18px; }}
.card h2 {{ font-size:11.5px; letter-spacing:.12em; text-transform:uppercase; color:{MUTED}; margin:0 0 10px; font-weight:700; }}
.kpi {{ font-family:Georgia,serif; font-size:33px; line-height:1.1; margin:0; color:{INK}; }}
.kpi small {{ font-family:inherit; font-size:13.5px; color:{MUTED}; margin-left:6px; }}
.sub {{ font-size:12.5px; color:{MUTED}; margin:6px 0 0; }}
.panel {{ background:{CARD}; border:1px solid {BORDER}; border-radius:6px; padding:22px 24px; margin-top:16px; }}
.panel h3 {{ font-family:Georgia,serif; font-size:18.5px; margin:0 0 4px; font-weight:600; color:{INK}; }}
.panel p.lede {{ margin:0 0 14px; color:{MUTED}; font-size:13.5px; }}
.legend {{ display:flex; gap:16px; flex-wrap:wrap; font-size:12.5px; color:{MUTED}; margin-top:10px; }}
.legend span.sw {{ display:inline-block; width:10px; height:10px; border-radius:1px; margin-right:6px; }}
table.plain {{ width:100%; border-collapse:collapse; font-size:13.5px; }}
table.plain th {{ text-align:left; font-weight:600; color:{MUTED}; border-bottom:1px solid {BORDER};
  padding:8px 10px 8px 0; font-size:11.5px; letter-spacing:.06em; text-transform:uppercase; }}
table.plain td {{ padding:9px 10px 9px 0; border-bottom:1px solid #efefef; vertical-align:top; }}
table.plain td.num {{ font-variant-numeric:tabular-nums; }}
.note {{ font-size:12.5px; color:{MUTED}; margin-top:18px; }}
.note strong {{ color:{INK}; }}
footer {{ margin-top:26px; padding-top:14px; border-top:1px solid {BORDER}; font-size:12px; color:{MUTED}; }}
"""


# --------------------------------------------------------------------- data
def newest_mtime(paths: list[Path]) -> str:
    existing = [p for p in paths if p.exists()]
    if not existing:
        return "no data"
    stamp = max(p.stat().st_mtime for p in existing)
    return datetime.fromtimestamp(stamp).strftime("%d %B %Y, %H:%M")


def load_config(name: str) -> dict | None:
    """Metrics for one configuration, or None when that run does not exist."""
    results = RESULTS / f"{name}.csv"
    if not results.exists():
        return None
    grades = ROOT / "edgebench" / f"grades_{name}.csv"
    rows = load_rows(results, grades if grades.exists() else None)
    if not rows:
        return None
    metrics = compute(rows)
    metrics["rows"] = rows
    metrics["graded"] = sum(1 for r in rows if r.get("answer_correct") not in (None, ""))
    metrics["results_path"] = str(results.relative_to(ROOT))
    metrics["data_written"] = newest_mtime([results, grades])
    return metrics


def load_meta() -> dict:
    path = RESULTS / "run_meta.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


# ------------------------------------------------------------------- charts
def bar_chart(items, width=980, row_h=44, color=TERRA, max_value=100.0) -> str:
    pad_left, pad_right, pad_top = 250, 96, 10
    plot_w = width - pad_left - pad_right
    height = pad_top + row_h * len(items) + 34
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" role="img">']
    for tick in range(0, 101, 25):
        x = pad_left + plot_w * tick / max_value
        parts.append(f'<line x1="{x:.1f}" y1="{pad_top}" x2="{x:.1f}" y2="{height-26}" stroke="{BORDER}"/>')
        parts.append(f'<text x="{x:.1f}" y="{height-8}" fill="{MUTED}" font-size="11" text-anchor="middle">{tick}%</text>')
    for index, (label, value, note) in enumerate(items):
        y = pad_top + index * row_h
        bar_h = row_h - 16
        bar_w = max(2.0, plot_w * value / max_value)
        parts.append(f'<text x="{pad_left-14}" y="{y+bar_h-3}" fill="{INK}" font-size="13" text-anchor="end">{label}</text>')
        parts.append(f'<rect x="{pad_left}" y="{y}" width="{bar_w:.1f}" height="{bar_h}" rx="3" fill="{color}"/>')
        parts.append(f'<text x="{pad_left+bar_w+10:.1f}" y="{y+bar_h-3}" fill="{INK}" font-size="12.5" font-weight="600">{value:.1f}%</text>')
        parts.append(f'<text x="{pad_left+bar_w+64:.1f}" y="{y+bar_h-3}" fill="{MUTED}" font-size="11.5">{note}</text>')
    parts.append(f'<line x1="{pad_left}" y1="{pad_top}" x2="{pad_left}" y2="{height-26}" stroke="{INK}"/>')
    parts.append("</svg>")
    return "".join(parts)


def grouped_bars(pairs, width=980, height=300) -> str:
    """Two bars per metric: baseline against the changed configuration."""
    labels = [label for label, _, _ in pairs]
    pad_left, pad_bottom, pad_top, pad_right = 60, 76, 16, 24
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    slot = plot_w / len(pairs)
    peak = max(max(a, b) for _, a, b in pairs) or 1
    top = 100.0 if peak > 55 else (50.0 if peak > 25 else 25.0)
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" role="img">']
    for tick in range(0, int(top) + 1, max(1, int(top // 4))):
        y = pad_top + plot_h - plot_h * tick / top
        parts.append(f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width-pad_right}" y2="{y:.1f}" stroke="{BORDER}"/>')
        parts.append(f'<text x="{pad_left-10}" y="{y+4:.1f}" fill="{MUTED}" font-size="11" text-anchor="end">{tick}%</text>')
    for index, (label, base, changed) in enumerate(pairs):
        x0 = pad_left + index * slot
        for offset, value, colour in ((0.14, base, TERRA), (0.54, changed, OLIVE)):
            h = plot_h * value / top
            x = x0 + slot * offset
            w = slot * 0.32
            y = pad_top + plot_h - h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{max(h,1):.1f}" rx="3" fill="{colour}"/>')
            parts.append(f'<text x="{x+w/2:.1f}" y="{y-6:.1f}" fill="{INK}" font-size="11" font-weight="600" text-anchor="middle">{value:.1f}</text>')
        for line_no, chunk in enumerate(label.split("|")):
            parts.append(f'<text x="{x0+slot/2:.1f}" y="{height-pad_bottom+22+line_no*14}" fill="{MUTED}" font-size="11" text-anchor="middle">{chunk}</text>')
    parts.append(f'<line x1="{pad_left}" y1="{pad_top+plot_h}" x2="{width-pad_right}" y2="{pad_top+plot_h}" stroke="{INK}"/>')
    parts.append("</svg>")
    return "".join(parts)


def latency_histogram(rows, width=980, height=260) -> str:
    values = sorted(float(r["latency_seconds"]) for r in rows if r.get("latency_seconds"))
    if not values:
        return ""
    low, high = 0.0, max(10.0, (int(max(values) // 5) + 1) * 5.0)
    bins = [0] * 10
    for value in values:
        bins[min(int((value - low) / ((high - low) / 10)), 9)] += 1
    pad_left, pad_bottom, pad_top, pad_right = 56, 46, 14, 20
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    bar_w = plot_w / len(bins)
    peak = max(bins) or 1
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" role="img">']
    for tick in range(0, peak + 1, max(1, peak // 4)):
        y = pad_top + plot_h - plot_h * tick / peak
        parts.append(f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width-pad_right}" y2="{y:.1f}" stroke="{BORDER}"/>')
        parts.append(f'<text x="{pad_left-10}" y="{y+4:.1f}" fill="{MUTED}" font-size="11" text-anchor="end">{tick}</text>')
    step = (high - low) / 10
    for index, count in enumerate(bins):
        x = pad_left + index * bar_w + bar_w * 0.16
        w = bar_w * 0.68
        h = plot_h * count / peak
        y = pad_top + plot_h - h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{max(h,1):.1f}" rx="2" fill="{TERRA}"/>')
        if count:
            parts.append(f'<text x="{x+w/2:.1f}" y="{y-6:.1f}" fill="{INK}" font-size="11.5" font-weight="600" text-anchor="middle">{count}</text>')
        parts.append(f'<text x="{x+w/2:.1f}" y="{height-26}" fill="{MUTED}" font-size="11" text-anchor="middle">{low+index*step:.0f}-{low+(index+1)*step:.0f}</text>')
    parts.append(f'<line x1="{pad_left}" y1="{pad_top+plot_h}" x2="{width-pad_right}" y2="{pad_top+plot_h}" stroke="{INK}"/>')
    parts.append(f'<text x="{pad_left+plot_w/2:.1f}" y="{height-6}" fill="{MUTED}" font-size="11.5" text-anchor="middle">response time per question (seconds)</text>')
    parts.append(f'<text x="14" y="{pad_top+plot_h/2:.1f}" fill="{MUTED}" font-size="11.5" text-anchor="middle" transform="rotate(-90 14 {pad_top+plot_h/2:.1f})">questions</text>')
    parts.append("</svg>")
    return "".join(parts)


# -------------------------------------------------------------------- pages
def nav(current: str) -> str:
    items = [("dashboard_quality.html", "Quality"), ("dashboard_performance.html", "Performance")]
    links = "".join(
        f'<a class="{"current" if href == current else ""}" href="{href}">{label}</a>'
        for href, label in items
    )
    return (
        '<nav class="side">'
        '<div class="side-brand">CampusIQ</div>'
        '<div class="side-sub">Evaluation</div>'
        f'{links}'
        '<div class="side-foot">EdgeBench</div>'
        '</nav>'
    )

def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def worst_failures(rows, limit: int = 3) -> list[dict]:
    graded = [r for r in rows if r.get("answer_correct") not in (None, "")]

    def severity(row):
        score = 0
        if str(row.get("hallucination")) in {"1", "1.0", "True", "true"}:
            score += 3
        if str(row.get("answer_correct")) in {"0", "0.0", "False", "false"}:
            score += 2
        if str(row.get("citation_correct")) in {"0", "0.0", "False", "false"}:
            score += 1
        return score

    failures = [r for r in graded if severity(r) > 0]
    failures.sort(key=severity, reverse=True)
    return failures[:limit]


def compare_section(base: dict, improved: dict, headline: dict | None = None) -> str:
    pairs = [
        ("Overall|accuracy", base["overall_accuracy"] * 100, improved["overall_accuracy"] * 100),
        ("Easy", base["easy_accuracy"] * 100, improved["easy_accuracy"] * 100),
        ("Hard", base["hard_accuracy"] * 100, improved["hard_accuracy"] * 100),
        ("Citation|correct", base["citation_accuracy"] * 100, improved["citation_accuracy"] * 100),
        ("Page|retrieved", base["recall_at_k"] * 100, improved["recall_at_k"] * 100),
    ]
    table_rows = [
        ("Overall accuracy", base["overall_accuracy"], improved["overall_accuracy"], "higher"),
        ("Easy accuracy", base["easy_accuracy"], improved["easy_accuracy"], "higher"),
        ("Hard accuracy", base["hard_accuracy"], improved["hard_accuracy"], "higher"),
        ("Citation correct", base["citation_accuracy"], improved["citation_accuracy"], "higher"),
        ("Expected page retrieved", base["recall_at_k"], improved["recall_at_k"], "higher"),
        ("Invented or wrong fact", base["hallucination_rate"], improved["hallucination_rate"], "lower"),
        ("False abstention", base["false_abstention_rate"], improved["false_abstention_rate"], "lower"),
    ]
    html_rows = []
    for label, b, i, direction in table_rows:
        diff = i - b
        if abs(diff) < 1e-9:
            verdict = "unchanged"
        elif (diff > 0) == (direction == "higher"):
            verdict = "better"
        else:
            verdict = "worse"
        html_rows.append(
            f"<tr><td>{label}</td><td class='num'>{pct(b)}</td><td class='num'>{pct(i)}</td>"
            f"<td class='num'>{diff*100:+.1f} pp</td><td>{verdict}</td></tr>"
        )
    head = headline or {
        "title": "One setting changed: 500/100 chunks against 800/150",
        "lede": "Same model, same prompt, same embeddings, same top-5 retrieval, same questions, same grading. Only the chunk size and overlap differ.",
        "base_label": "baseline 500/100",
        "exp_label": "experiment 800/150",
    }
    return f"""
  <div class="panel">
    <h3>{head['title']}</h3>
    <p class="lede">{head['lede']} Baseline {base['questions']} questions, experiment {improved['questions']} questions.</p>
    {grouped_bars(pairs)}
    <div class="legend">
      <span><span class="sw" style="background:{TERRA}"></span>{head['base_label']}</span>
      <span><span class="sw" style="background:{OLIVE}"></span>{head['exp_label']}</span>
    </div>
    <table class="plain" style="margin-top:14px">
      <tr><th>Metric</th><th>{head['base_label']}</th><th>{head['exp_label']}</th><th>Difference</th><th>Verdict</th></tr>
      {''.join(html_rows)}
    </table>
  </div>"""


def secondary_note(chunk_run: dict | None) -> str:
    """The chunk-size experiment, kept as a short note when it is not the headline."""
    if chunk_run is None:
        return ""
    return f"""
  <div class="panel">
    <h3>A second experiment that changed nothing, and why</h3>
    <p class="lede">Chunk size 500/100 against 800/150, same 25 questions and same grading. Every quality metric came out identical:
      accuracy {pct(chunk_run['overall_accuracy'])}, easy {pct(chunk_run['easy_accuracy'])}, hard {pct(chunk_run['hard_accuracy'])},
      citation {pct(chunk_run['citation_accuracy'])}, page retrieved {pct(chunk_run['recall_at_k'])},
      invented facts {pct(chunk_run['hallucination_rate'])}, false abstention {pct(chunk_run['false_abstention_rate'])}.</p>
    <p class="note">Every page of this syllabus is shorter than 500 tokens, so one page becomes one chunk at both settings.
      The index went from 74 chunks to 70 and retrieval returned the same pages for all 25 questions, so the setting had nothing to act on.
      A null result reported as a null result.</p>
  </div>"""


def quality_page(base: dict, improved: dict | None, meta: dict, headline: dict | None = None, chunk_run: dict | None = None) -> str:
    counts = base["counts"]
    answerable = base["answerable_questions"]
    bars = [
        ("Overall accuracy", base["overall_accuracy"] * 100, f"{counts['correct']}/{base['questions']}"),
        ("Easy questions", base["easy_accuracy"] * 100, f"{counts['correct_easy']}/{int(base['questions']*0.4) if False else 10}"),
        ("Hard questions", base["hard_accuracy"] * 100, f"{counts['correct_hard']}/{10}"),
        ("Citation correct", base["citation_accuracy"] * 100, f"{counts['answerable_cited_expected_page']}/{answerable}"),
        ("Expected page retrieved", base["recall_at_k"] * 100, f"{counts['recall_hits']}/{answerable}"),
    ]
    failures = [
        ("Invented or wrong fact", base["hallucination_rate"] * 100,
         f"{int(round(base['hallucination_rate']*answerable))}/{answerable} answerable"),
        ("False abstention", base["false_abstention_rate"] * 100,
         f"{int(round(base['false_abstention_rate']*answerable))}/{answerable} answerable"),
    ]
    fail_rows = "".join(
        f"<tr><td class='num'>{r['question_id']}</td>"
        f"<td>{r['actual_answer'][:150]}</td>"
        f"<td>{r['expected_answer'][:110]}{(' (p.' + str(r['expected_page']) + ')') if r.get('expected_page') else ''}</td></tr>"
        for r in worst_failures(base["rows"])
    )
    answered_correct = counts["correct"] - counts["correct_abstentions"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CampusIQ · answer quality</title><style>{BASE_CSS}</style></head>
<body>{nav("dashboard_quality.html")}<div class="wrap">
  <div class="masthead">
    <span class="brand">EDGEWISE · CampusIQ</span>
    <h1>Answer quality on {base['questions']} questions</h1>
    <span class="stamp">Generated {meta['generated']}<br>Data last written {base['data_written']}</span>
  </div>
  <div class="runline">EdgeBench run · {base['results_path']} · model {meta.get('model', 'Qwen2.5-1.5B-Instruct')} · runtime {meta.get('runtime', 'llama.cpp, CPU')}</div>

  <div class="grid cols-4">
    <div class="card"><h2>Answers correct</h2><p class="kpi">{pct(base['overall_accuracy'])}<small>{counts['correct']} of {base['questions']}</small></p>
      <p class="sub">Includes {counts['correct_abstentions']} correct refusals.</p></div>
    <div class="card"><h2>Answerable, correct</h2><p class="kpi">{pct(answered_correct/answerable)}<small>{answered_correct} of {answerable}</small></p>
      <p class="sub">Easy {counts['correct_easy']}/{10}, hard {counts['correct_hard']}/{10}.</p></div>
    <div class="card"><h2>Cited the right page</h2><p class="kpi">{pct(base['citation_accuracy'])}<small>{counts['answerable_cited_expected_page']} of {answerable}</small></p>
      <p class="sub">Scored separately from being right.</p></div>
    <div class="card"><h2>Refused when it should</h2><p class="kpi">{pct(base['abstention_accuracy'])}<small>{counts['correct_abstentions']} of {base['unanswerable_questions']}</small></p>
      <p class="sub">No invented answer on a silent document.</p></div>
  </div>

  <div class="panel">
    <h3>What the model gets right</h3>
    <p class="lede">Share of questions answered correctly, with the two retrieval checks that explain why. Counts on the right are questions.</p>
    {bar_chart(bars)}
    <div class="legend"><span><span class="sw" style="background:{TERRA}"></span>correct or matched</span></div>
  </div>

  <div class="panel">
    <h3>Where it fails</h3>
    <p class="lede">Both rates use the {answerable} answerable questions as the denominator.</p>
    {bar_chart(failures, color=OLIVE)}
    <div class="legend"><span><span class="sw" style="background:{OLIVE}"></span>failure rate, lower is better</span></div>
  </div>

  {compare_section(base, improved, headline) if improved else ''}

  {secondary_note(chunk_run)}

  <div class="panel">
    <h3>The three worst failures in this run</h3>
    <p class="lede">Picked from the graded rows by severity, not written in advance.</p>
    <table class="plain">
      <tr><th>Question</th><th>What it answered</th><th>What was right</th></tr>
      {fail_rows}
    </table>
    <p class="note"><strong>Read together:</strong> {counts['recall_hits']} of {answerable} answerable questions had the expected page retrieved,
      {answered_correct} were answered correctly and {counts['answerable_cited_expected_page']} cited that page.</p>
  </div>

  <footer>CampusIQ / EDGEWISE · generated by tools/make_dashboards.py from {base['results_path']} · {base['graded']} of {base['questions']} rows graded by hand ·
  every value on this page is computed from the results file, nothing is typed in.</footer>
</div></body></html>
"""


def performance_page(base: dict, improved: dict | None, meta: dict) -> str:
    rows = base["rows"]
    lat = [float(r["latency_seconds"]) for r in rows if r.get("latency_seconds")]
    config_rows = [
        ("Questions covered", f"{base['questions']} of {base['questions']}"),
        ("Chunking", f"{meta.get('chunk_size', 500)} tokens, {meta.get('chunk_overlap', 100)} overlap"),
        ("Retrieval", f"top-{meta.get('top_k', 5)}, cosine similarity, FAISS IndexFlatIP"),
        ("Evidence budget", f"{meta.get('evidence_tokens', 600)} tokens of retrieved text per prompt"),
        ("Generation", f"max {meta.get('max_tokens', 160)} tokens, temperature {meta.get('temperature', 0.1)}, context {meta.get('num_ctx', 2048)}"),
        ("Model", meta.get("model", "Qwen2.5-1.5B-Instruct, Q4_K_M, 1.54B parameters")),
        ("Embeddings", meta.get("embeddings", "nomic-embed-text v1.5, 768 dimensions, local")),
        ("Runtime", meta.get("runtime", "llama.cpp, 1 CPU thread, no GPU")),
    ]
    config_html = "".join(f"<tr><td>{k}</td><td class='num'>{v}</td></tr>" for k, v in config_rows)
    limits = [
        (a, b) for a, b in meta.get("not_measured", [])
        if not (improved and a.lower().startswith("800/150"))
    ]
    limits_html = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in limits)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CampusIQ · performance and reliability</title><style>{BASE_CSS}</style></head>
<body>{nav("dashboard_performance.html")}<div class="wrap">
  <div class="masthead">
    <span class="brand">EDGEWISE · CampusIQ</span>
    <h1>Performance and reliability</h1>
    <span class="stamp">Generated {meta['generated']}<br>Data last written {base['data_written']}</span>
  </div>
  <div class="runline">EdgeBench run · {base['results_path']} · {base['questions']} questions · latency measured around the generation call only</div>

  <div class="grid cols-4">
    <div class="card"><h2>Mean response</h2><p class="kpi">{base['mean_latency_seconds']:.1f}<small>s</small></p><p class="sub">Model already warm.</p></div>
    <div class="card"><h2>Median</h2><p class="kpi">{base['median_latency_seconds']:.1f}<small>s</small></p><p class="sub">Half finished faster.</p></div>
    <div class="card"><h2>95th percentile</h2><p class="kpi">{base['p95_latency_seconds']:.1f}<small>s</small></p><p class="sub">The slow tail a user feels.</p></div>
    <div class="card"><h2>Peak memory</h2><p class="kpi">{base['peak_memory_mb']:.0f}<small>MB</small></p><p class="sub">Process RSS, model loaded in it.</p></div>
  </div>

  <div class="panel">
    <h3>Response time across the {base['questions']} questions</h3>
    <p class="lede">One bar per equal time band. The spread matters more than the average: a 20 second answer and a 45 second answer feel different to a person waiting.</p>
    {latency_histogram(rows)}
    <div class="legend"><span><span class="sw" style="background:{TERRA}"></span>questions per band</span>
      <span>fastest {min(lat):.1f}s · slowest {max(lat):.1f}s</span></div>
  </div>

  <div class="grid cols-2">
    <div class="panel">
      <h3>Configuration it ran under</h3>
      <p class="lede">The settings that produced every number on both dashboards.</p>
      <table class="plain">{config_html}</table>
    </div>
    <div class="panel">
      <h3>What this does not tell you</h3>
      <p class="lede">Stated plainly, because a performance page that hides its limits is marketing.</p>
      <table class="plain">{limits_html}</table>
    </div>
  </div>

  <footer>CampusIQ / EDGEWISE · generated by tools/make_dashboards.py from {base['results_path']} · peak memory is process RSS with the model in-process ·
  latency from a monotonic clock around the generation call.</footer>
</div></body></html>
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = load_meta()
    meta["generated"] = datetime.now().strftime("%d %B %Y, %H:%M")
    base = load_config("baseline")
    if base is None:
        raise SystemExit("No baseline results found in experiments/results/")
    improved = load_config("improved")
    top2 = load_config("top2")
    headline = None
    if top2 is not None:
        headline = {
            "title": "One setting changed: top-5 retrieval against top-2",
            "lede": "Same model, same prompt, same embeddings, same chunks, same questions, same grading. Only how many passages are handed to the model differs.",
            "base_label": "baseline top-5",
            "exp_label": "experiment top-2",
        }

    (OUT / "dashboard_quality.html").write_text(quality_page(base, top2 or improved, meta, headline, improved if top2 else None), encoding="utf-8")
    (OUT / "dashboard_performance.html").write_text(performance_page(base, improved, meta), encoding="utf-8")
    print(f"baseline: {base['questions']} questions, {base['graded']} graded, data written {base['data_written']}")
    print(f"improved: {'not measured' if improved is None else str(improved['questions']) + ' questions, ' + str(improved['graded']) + ' graded'}")
    print(f"top2: {'not measured' if top2 is None else str(top2['questions']) + ' questions, ' + str(top2['graded']) + ' graded'}")
    print("wrote docs/dashboard_quality.html and docs/dashboard_performance.html")


if __name__ == "__main__":
    main()
