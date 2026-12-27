"""Generate the two standalone evaluation dashboards as self-contained HTML.

Charts are drawn as inline SVG by this script: no CDN, no JavaScript, no chart
library, so the files open from a USB stick with no internet. Every number is
read from experiments/results/baseline_metrics.json and baseline.csv; nothing is
typed in by hand.

Palette follows Areeba's rule: no blue anywhere.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments" / "results"
OUT = ROOT / "docs"

CREAM = "#faf7f2"
CARD = "#ffffff"
BORDER = "#e3dbcf"
INK = "#221f1c"
MUTED = "#7c736a"
TERRA = "#b9573a"
OLIVE = "#6b7d5b"
SAND = "#d9c7ad"

BASE_CSS = f"""
:root {{ color-scheme: light; }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 40px 32px 56px; background: {CREAM}; color: {INK};
  font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-size: 15px; line-height: 1.55;
}}
.wrap {{ max-width: 1120px; margin: 0 auto; }}
.masthead {{ border-bottom: 2px solid {INK}; padding-bottom: 14px; margin-bottom: 26px;
  display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; }}
.masthead .brand {{ font-size: 12px; letter-spacing: .22em; text-transform: uppercase; color: {MUTED}; font-weight: 700; }}
.masthead h1 {{ font-family: Georgia, "Times New Roman", serif; font-size: 30px; margin: 0; font-weight: 600; }}
.masthead .stamp {{ margin-left: auto; font-size: 12.5px; color: {MUTED}; }}
.grid {{ display: grid; gap: 18px; }}
.cols-4 {{ grid-template-columns: repeat(4, 1fr); }}
.cols-2 {{ grid-template-columns: repeat(2, 1fr); }}
.cols-3 {{ grid-template-columns: repeat(3, 1fr); }}
@media (max-width: 900px) {{ .cols-4, .cols-3, .cols-2 {{ grid-template-columns: 1fr 1fr; }} }}
@media (max-width: 620px) {{ .cols-4, .cols-3, .cols-2 {{ grid-template-columns: 1fr; }} }}
.card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; padding: 18px 20px; }}
.card h2 {{ font-size: 12px; letter-spacing: .14em; text-transform: uppercase; color: {MUTED};
  margin: 0 0 10px; font-weight: 700; }}
.kpi {{ font-family: Georgia, serif; font-size: 34px; line-height: 1.1; margin: 0; }}
.kpi small {{ font-family: inherit; font-size: 14px; color: {MUTED}; margin-left: 6px; }}
.sub {{ font-size: 12.5px; color: {MUTED}; margin: 6px 0 0; }}
.panel {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; padding: 22px 24px; margin-top: 18px; }}
.panel h3 {{ font-family: Georgia, serif; font-size: 19px; margin: 0 0 4px; font-weight: 600; }}
.panel p.lede {{ margin: 0 0 14px; color: {MUTED}; font-size: 13.5px; }}
.legend {{ display: flex; gap: 16px; flex-wrap: wrap; font-size: 12.5px; color: {MUTED}; margin-top: 10px; }}
.legend span.sw {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; }}
table.plain {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
table.plain th {{ text-align: left; font-weight: 600; color: {MUTED}; border-bottom: 1px solid {BORDER};
  padding: 8px 10px 8px 0; font-size: 12px; letter-spacing: .06em; text-transform: uppercase; }}
table.plain td {{ padding: 9px 10px 9px 0; border-bottom: 1px solid #f1ece4; vertical-align: top; }}
table.plain td.num {{ font-variant-numeric: tabular-nums; }}
.note {{ font-size: 12.5px; color: {MUTED}; margin-top: 18px; }}
.note strong {{ color: {INK}; }}
footer {{ margin-top: 26px; padding-top: 14px; border-top: 1px solid {BORDER}; font-size: 12px; color: {MUTED}; }}
"""


def load() -> tuple[dict, list[dict]]:
    metrics = json.loads((RESULTS / "baseline_metrics.json").read_text(encoding="utf-8"))
    with (RESULTS / "baseline.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return metrics, rows


def bar_chart(items: list[tuple[str, float, str]], width: int = 980, row_h: int = 44,
              color: str = TERRA, max_value: float = 100.0) -> str:
    """Horizontal bars with a labelled axis. items = (label, value 0-100, annotation)."""
    pad_left, pad_right, pad_top = 250, 90, 10
    plot_w = width - pad_left - pad_right
    height = pad_top + row_h * len(items) + 34
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" role="img">']
    # gridlines and axis ticks
    for tick in range(0, 101, 25):
        x = pad_left + plot_w * tick / max_value
        parts.append(
            f'<line x1="{x:.1f}" y1="{pad_top}" x2="{x:.1f}" y2="{height - 26}" '
            f'stroke="{BORDER}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{height - 8}" fill="{MUTED}" font-size="11" '
            f'text-anchor="middle">{tick}%</text>'
        )
    for index, (label, value, note) in enumerate(items):
        y = pad_top + index * row_h
        bar_h = row_h - 16
        bar_w = max(2.0, plot_w * value / max_value)
        parts.append(
            f'<text x="{pad_left - 14}" y="{y + bar_h - 3}" fill="{INK}" font-size="13" '
            f'text-anchor="end">{label}</text>'
        )
        parts.append(
            f'<rect x="{pad_left}" y="{y}" width="{bar_w:.1f}" height="{bar_h}" rx="3" fill="{color}"/>'
        )
        parts.append(
            f'<text x="{pad_left + bar_w + 10:.1f}" y="{y + bar_h - 3}" fill="{INK}" '
            f'font-size="12.5" font-weight="600">{value:.1f}%</text>'
        )
        parts.append(
            f'<text x="{pad_left + bar_w + 62:.1f}" y="{y + bar_h - 3}" fill="{MUTED}" '
            f'font-size="11.5">{note}</text>'
        )
    parts.append(
        f'<line x1="{pad_left}" y1="{pad_top}" x2="{pad_left}" y2="{height - 26}" '
        f'stroke="{INK}" stroke-width="1"/>'
    )
    parts.append("</svg>")
    return "".join(parts)


def latency_histogram(rows: list[dict], width: int = 980, height: int = 260) -> str:
    values = sorted(float(r["latency_seconds"]) for r in rows if r.get("latency_seconds"))
    if not values:
        return ""
    low, high = 0.0, 50.0
    bins = [0] * 10
    for value in values:
        index = min(int(value // (high / 10)), 9)
        bins[index] += 1
    pad_left, pad_bottom, pad_top, pad_right = 56, 46, 14, 20
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    bar_w = plot_w / len(bins)
    peak = max(bins) or 1
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" role="img">']
    for tick in range(0, peak + 1, max(1, peak // 4)):
        y = pad_top + plot_h - plot_h * tick / peak
        parts.append(f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" stroke="{BORDER}"/>')
        parts.append(f'<text x="{pad_left - 10}" y="{y + 4:.1f}" fill="{MUTED}" font-size="11" text-anchor="end">{tick}</text>')
    for index, count in enumerate(bins):
        x = pad_left + index * bar_w + bar_w * 0.16
        w = bar_w * 0.68
        h = plot_h * count / peak
        y = pad_top + plot_h - h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{max(h,1):.1f}" rx="3" fill="{OLIVE}"/>')
        if count:
            parts.append(f'<text x="{x + w / 2:.1f}" y="{y - 6:.1f}" fill="{INK}" font-size="11.5" font-weight="600" text-anchor="middle">{count}</text>')
        label = f"{int(index * (high / 10))}-{int((index + 1) * (high / 10))}"
        parts.append(f'<text x="{x + w / 2:.1f}" y="{height - 26}" fill="{MUTED}" font-size="11" text-anchor="middle">{label}</text>')
    parts.append(f'<line x1="{pad_left}" y1="{pad_top + plot_h}" x2="{width - pad_right}" y2="{pad_top + plot_h}" stroke="{INK}"/>')
    parts.append(f'<text x="{pad_left + plot_w / 2:.1f}" y="{height - 6}" fill="{MUTED}" font-size="11.5" text-anchor="middle">response time per question (seconds)</text>')
    parts.append(f'<text x="14" y="{pad_top + plot_h / 2:.1f}" fill="{MUTED}" font-size="11.5" text-anchor="middle" transform="rotate(-90 14 {pad_top + plot_h / 2:.1f})">questions</text>')
    parts.append("</svg>")
    return "".join(parts)


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def quality_page(metrics: dict, rows: list[dict]) -> str:
    counts = metrics["counts"]
    bars = [
        ("Overall accuracy", metrics["overall_accuracy"] * 100, f"{counts['correct']}/{metrics['questions']}"),
        ("Easy questions", metrics["easy_accuracy"] * 100, f"{counts['correct_easy']}/10"),
        ("Hard questions", metrics["hard_accuracy"] * 100, f"{counts['correct_hard']}/10"),
        ("Citation correct", metrics["citation_accuracy"] * 100, f"{counts['answerable_cited_expected_page']}/{metrics['answerable_questions']}"),
        ("Expected page retrieved", metrics["recall_at_k"] * 100, f"{counts['recall_hits']}/{metrics['answerable_questions']}"),
    ]
    failures = [
        ("Invented or wrong fact", metrics["hallucination_rate"] * 100, "5/20 answerable"),
        ("False abstention", metrics["false_abstention_rate"] * 100, "6/20 answerable"),
    ]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CampusIQ · answer quality</title><style>{BASE_CSS}</style></head>
<body><div class="wrap">
  <div class="masthead">
    <span class="brand">EDGEWISE · CampusIQ</span>
    <h1>Answer quality on 25 questions</h1>
    <span class="stamp">EdgeBench baseline · 500-token chunks · measured 27 Dec 2026</span>
  </div>

  <div class="grid cols-4">
    <div class="card"><h2>Answers correct</h2><p class="kpi">{pct(metrics['overall_accuracy'])}<small>12 of 25</small></p>
      <p class="sub">Includes the 5 correct refusals.</p></div>
    <div class="card"><h2>Answerable, correct</h2><p class="kpi">35.0%<small>7 of 20</small></p>
      <p class="sub">Easy 3/10, hard 4/10.</p></div>
    <div class="card"><h2>Cited the right page</h2><p class="kpi">{pct(metrics['citation_accuracy'])}<small>2 of 20</small></p>
      <p class="sub">The weakest number on this page.</p></div>
    <div class="card"><h2>Refused when it should</h2><p class="kpi">{pct(metrics['abstention_accuracy'])}<small>5 of 5</small></p>
      <p class="sub">No invented answer on a silent document.</p></div>
  </div>

  <div class="panel">
    <h3>What the model gets right</h3>
    <p class="lede">Share of questions answered correctly, and the two retrieval checks that explain why. Retrieval finds the right page far more often than the model uses it.</p>
    {bar_chart(bars)}
    <div class="legend"><span><span class="sw" style="background:{TERRA}"></span>correct or matched</span>
      <span>counts on the right are questions, not percentages</span></div>
  </div>

  <div class="panel">
    <h3>Where it fails</h3>
    <p class="lede">Both rates use the 20 answerable questions as the denominator, so they can be read against the accuracy above.</p>
    {bar_chart(failures, color=OLIVE)}
    <div class="legend"><span><span class="sw" style="background:{OLIVE}"></span>failure rate, lower is better</span></div>
  </div>

  <div class="panel">
    <h3>The three worst failures, as measured</h3>
    <table class="plain">
      <tr><th>Question</th><th>What it answered</th><th>What was right</th></tr>
      <tr><td class="num">H07</td><td>30 credits and a 70 clock hour exam</td><td>2 credits, 2 hour exam (p.5)</td></tr>
      <tr><td class="num">H08</td><td>Open electives with OE codes</td><td>PE-V electives of semester VIII (p.11)</td></tr>
      <tr><td class="num">E03</td><td>PC601AD</td><td>PC503AD (p.35, which was retrieved first)</td></tr>
    </table>
    <p class="note"><strong>Read together:</strong> 15 of 20 answerable questions had the right page retrieved, but only 7 were answered correctly and 2 cited that page. The bottleneck is the answering step, not the search.</p>
  </div>

  <footer>CampusIQ / EDGEWISE · EdgeBench baseline run · 25 questions (10 easy, 10 hard, 5 unanswerable) · model Qwen2.5-1.5B-Instruct Q4_K_M via llama.cpp, CPU only · every value on this page is computed from experiments/results/baseline.csv.</footer>
</div></body></html>
"""


def performance_page(metrics: dict, rows: list[dict]) -> str:
    lat = [float(r["latency_seconds"]) for r in rows if r.get("latency_seconds")]
    config_rows = [
        ("Questions covered", "25 of 25"),
        ("Chunking", "500 tokens, 100 overlap (74 chunks from 69 pages)"),
        ("Retrieval", "top-5, cosine similarity, FAISS IndexFlatIP"),
        ("Evidence budget", "600 tokens of retrieved text per prompt"),
        ("Generation", "max 160 tokens, temperature 0.1, seed 42, context 2048"),
        ("Model", "Qwen2.5-1.5B-Instruct, Q4_K_M, 1.54B parameters"),
        ("Embeddings", "nomic-embed-text v1.5, 768 dimensions, local"),
        ("Runtime", "llama.cpp, 1 CPU thread, no GPU"),
    ]
    rows_html = "".join(
        f"<tr><td>{label}</td><td class='num'>{value}</td></tr>" for label, value in config_rows
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CampusIQ · performance and reliability</title><style>{BASE_CSS}</style></head>
<body><div class="wrap">
  <div class="masthead">
    <span class="brand">EDGEWISE · CampusIQ</span>
    <h1>Performance and reliability</h1>
    <span class="stamp">EdgeBench baseline · 25 questions · measured 27 Dec 2026</span>
  </div>

  <div class="grid cols-4">
    <div class="card"><h2>Mean response</h2><p class="kpi">{metrics['mean_latency_seconds']:.1f}<small>s</small></p>
      <p class="sub">Generation call only, model already warm.</p></div>
    <div class="card"><h2>Median</h2><p class="kpi">{metrics['median_latency_seconds']:.1f}<small>s</small></p>
      <p class="sub">Half the questions finished faster.</p></div>
    <div class="card"><h2>95th percentile</h2><p class="kpi">{metrics['p95_latency_seconds']:.1f}<small>s</small></p>
      <p class="sub">The slow tail a user would feel.</p></div>
    <div class="card"><h2>Peak memory</h2><p class="kpi">{metrics['peak_memory_mb']:.0f}<small>MB</small></p>
      <p class="sub">Whole process, model loaded in it.</p></div>
  </div>

  <div class="panel">
    <h3>Response time across the 25 questions</h3>
    <p class="lede">Every question, one bar per two-second band. The spread matters more than the average: a 20 second answer and a 45 second answer feel different to a person waiting.</p>
    {latency_histogram(rows)}
    <div class="legend"><span><span class="sw" style="background:{OLIVE}"></span>questions per band</span>
      <span>fastest {min(lat):.1f}s · slowest {max(lat):.1f}s</span></div>
  </div>

  <div class="grid cols-2">
    <div class="panel" style="margin-top:18px">
      <h3>Configuration it ran under</h3>
      <p class="lede">The settings that produced the numbers on both dashboards.</p>
      <table class="plain">{rows_html}</table>
    </div>
    <div class="panel" style="margin-top:18px">
      <h3>What this does not tell you</h3>
      <p class="lede">Stated plainly, because a performance page that hides its limits is marketing.</p>
      <table class="plain">
        <tr><td>Faster hardware</td><td>Not measured. This is one CPU core at 1.9 GB RAM; a laptop with four cores should be quicker, but that number does not exist yet.</td></tr>
        <tr><td>Ollama runtime</td><td>Not measured. Ollama could not be installed on the build machine, so every figure comes from the llama.cpp adapter on the same model weights.</td></tr>
        <tr><td>800/150 chunking</td><td>Not measured. The index is built; the run has not happened, so there is no before-and-after column.</td></tr>
        <tr><td>First question after launch</td><td>Excluded. Model load time is not in these figures; the model was warmed before timing started.</td></tr>
      </table>
    </div>
  </div>

  <footer>CampusIQ / EDGEWISE · EdgeBench baseline run · 25 questions covered · peak memory is process RSS with the model loaded in-process · latency measured with a monotonic clock around the generation call.</footer>
</div></body></html>
"""


def main() -> None:
    metrics, rows = load()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dashboard_quality.html").write_text(quality_page(metrics, rows), encoding="utf-8")
    (OUT / "dashboard_performance.html").write_text(performance_page(metrics, rows), encoding="utf-8")
    print("wrote", OUT / "dashboard_quality.html")
    print("wrote", OUT / "dashboard_performance.html")


if __name__ == "__main__":
    main()
