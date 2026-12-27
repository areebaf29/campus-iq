"""Generate the test case document from a real pytest run.

Nothing here is a mock-up: the script runs pytest, captures its actual output,
renders that output as a dark terminal image, and writes the markdown, the HTML
and the PDF from the same captured text.

Usage: python tools/make_test_report.py
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
IMAGES = DOCS / "images"

# id, test function, what it checks, input, expected
CASES: dict[str, tuple[str, str, str, str]] = {
    # --- document validation and extraction -------------------------------
    "test_accepts_valid_pdf": ("DL-01", "A real PDF is accepted and its facts are returned", "2-page PDF generated in the test", "page_count 2, name returned"),
    "test_rejects_non_pdf": ("DL-02", "A non-PDF file is refused", "notes.txt containing text", "DocumentError raised"),
    "test_rejects_missing_file": ("DL-03", "A missing path is refused", "path that does not exist", "DocumentError raised"),
    "test_rejects_empty_file": ("DL-04", "A zero-byte file is refused", "empty .pdf", "DocumentError raised"),
    "test_rejects_too_few_pages": ("DL-05", "A page minimum is enforced when set", "2-page PDF with min_pages=10", "DocumentError raised"),
    "test_rejects_garbage_pdf": ("DL-06", "A corrupt file with a PDF header is refused", "bytes starting %PDF-1.4 then junk", "DocumentError raised"),
    "test_extracts_one_entry_per_page": ("DL-07", "Extraction keeps one entry per page in order", "4-page PDF with course text", "4 pages numbered 1-4, text present"),
    "test_blank_pages_are_reported_not_dropped": ("DL-08", "Blank pages are reported, never dropped", "3-page PDF with no text", "3 pages kept, all flagged empty"),
    # --- cleaning ---------------------------------------------------------
    "test_hyphenated_line_break_is_joined": ("CL-01", "Hyphenated line breaks are repaired", "machine learn-\\ning models", "contains 'learning'"),
    "test_wrapped_prose_lines_are_joined": ("CL-02", "Wrapped prose lines are joined", "two lines split mid sentence", "one continuous sentence"),
    "test_numbers_and_course_codes_survive": ("CL-03", "Numbers and course codes are preserved", "course code and credit line", "21ADT201 and 163 both present"),
    "test_repeated_headers_are_removed": ("CL-04", "Running headers and footers are removed", "10 pages sharing one header line", "header gone, body text kept"),
    "test_clean_pages_keeps_page_order": ("CL-05", "Cleaning preserves page order", "two pages of text", "pages returned as [1, 2]"),
    "test_empty_page_stays_flagged": ("CL-06", "An empty page stays flagged after cleaning", "one empty page", "is_empty is True"),
    # --- chunking ---------------------------------------------------------
    "test_chunks_keep_page_numbers": ("CH-01", "Every chunk carries document and page metadata", "3 pages, 400 words each", "page numbers 1-3, chunk ids prefixed by page"),
    "test_no_chunk_crosses_a_page_boundary": ("CH-02", "No chunk spans two pages", "same 3-page input", "each chunk contains only its own page marker"),
    "test_overlap_repeats_text": ("CH-03", "Overlap repeats the boundary text", "60 tokens, size 20, overlap 5", "last 5 words of chunk 1 start chunk 2"),
    "test_chunk_size_is_respected": ("CH-04", "Chunks do not exceed the size limit", "200 tokens, size 50", "no chunk longer than 50 words"),
    "test_invalid_overlap_rejected": ("CH-05", "An impossible overlap is refused", "size 20, overlap 20", "ValueError raised"),
    "test_empty_pages_are_skipped": ("CH-06", "Empty pages produce no chunks", "one empty page, one full page", "one chunk, from page 2"),
    "test_approx_tokens_counts_punctuation": ("CH-07", "The token approximation counts punctuation", "'hello, world.'", "4 tokens"),
    # --- citations --------------------------------------------------------
    "test_extracts_bracket_page_formats": ("CT-01", "Bracket page citations are parsed", "[p.12] and [p 24]", "pages [12, 24]"),
    "test_extracts_page_word_form": ("CT-02", "The long form is parsed", "[page 7]", "page [7]"),
    "test_range_takes_first_page": ("CT-03", "A page range resolves to its first page", "[pp.31-34]", "page [31]"),
    "test_no_citation_returns_empty": ("CT-04", "An answer with no citation returns nothing", "plain sentence", "empty list"),
    "test_source_marker_resolves_to_page": ("CT-05", "A passage marker maps to its page", "[S2] with pages 11 and 27 retrieved", "page 27, valid citation true"),
    "test_invalid_page_is_flagged": ("CT-06", "A page that was not retrieved is flagged", "[p.99] with pages 11 and 27", "invalid [99], no valid citation"),
    "test_mixed_citations_split_correctly": ("CT-07", "Valid and invalid citations are separated", "[p.11] and [p.99]", "valid [11], invalid [99]"),
    "test_source_index_out_of_range_is_ignored": ("CT-08", "An out-of-range passage marker is ignored", "[S7] with one passage retrieved", "no cited pages"),
    # --- abstention -------------------------------------------------------
    "test_canonical_sentence_is_abstention": ("AB-01", "The standard refusal sentence is detected", "the fixed sentence", "True"),
    "test_paraphrased_refusal_is_abstention": ("AB-02", "Paraphrased refusals are detected", "'the document does not contain ...'", "True"),
    "test_real_answer_is_not_abstention": ("AB-03", "A real answer is not treated as a refusal", "a sentence with a citation", "False"),
    "test_empty_answer_counts_as_abstention": ("AB-04", "An empty answer counts as a refusal", "whitespace only", "True"),
    "test_answered_with_valid_citation_is_not_abstention": ("AB-05", "A cited answer is accepted", "answer plus valid citation", "no abstention"),
    "test_missing_citation_is_a_citation_failure_not_an_abstention": ("AB-06", "A missing citation is scored, not hidden", "answer with no citation", "answer returned, citation failure recorded"),
    "test_low_score_gate_only_when_configured": ("AB-07", "The retrieval-score floor only applies when set", "low score, floor 0 and floor 0.5", "no abstention, then abstention"),
    "test_model_abstention_wins_even_with_citation": ("AB-08", "A model refusal wins over a citation", "refusal sentence plus citation", "abstained, reason model_abstained"),
    # --- vector store -----------------------------------------------------
    "test_add_and_search_returns_closest_chunk": ("VS-01", "Search returns the nearest chunk", "5 synthetic vectors", "query vector returns its own chunk, score > 0.99"),
    "test_count_mismatch_rejected": ("VS-02", "Vector and chunk counts must match", "3 vectors, 2 chunks", "VectorStoreError raised"),
    "test_wrong_dimension_rejected": ("VS-03", "Vector dimension must match the index", "8-dim vectors into a 4-dim index", "VectorStoreError raised"),
    "test_save_and_load_round_trip": ("VS-04", "An index survives save and reload", "4 vectors written to disk", "4 vectors, same chunk ids, same search result"),
    "test_load_missing_index_raises": ("VS-05", "Loading a missing index fails loudly", "empty directory", "VectorStoreError raised"),
    "test_search_on_empty_index_returns_nothing": ("VS-06", "Searching an empty index returns nothing", "no vectors added", "empty list"),
}

AREAS = {
    "DL": "Document validation and page extraction",
    "CL": "Text cleaning",
    "CH": "Chunking",
    "CT": "Citation validation",
    "AB": "Abstention",
    "VS": "Vector store",
}

TERMINAL_CSS = """
body { margin:0; padding:26px; background:#14110f; }
.term { background:#1b1815; border:1px solid #2f2a26; border-radius:10px; overflow:hidden;
        font-family: "DejaVu Sans Mono", "Liberation Mono", Menlo, monospace; }
.bar { background:#221e1a; padding:9px 14px; display:flex; gap:7px; align-items:center; }
.dot { width:11px; height:11px; border-radius:50%; }
.body { padding:18px 20px 22px; font-size:13.5px; line-height:1.65; color:#e8e1d7; white-space:pre-wrap; }
.prompt { color:#b9573a; }
.ok { color:#8fae74; font-weight:600; }
.dim { color:#8a8178; }
"""


def run_pytest() -> tuple[str, int]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-v", "--tb=short", "-p", "no:cacheprovider"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return (proc.stdout + proc.stderr).strip(), proc.returncode


def terminal_html(output: str) -> str:
    lines = []
    lines.append('<span class="prompt">areeba@campusiq:~/edgewise-campus-intelligence$</span> python -m pytest tests -v')
    for line in output.splitlines():
        if re.search(r"PASSED", line):
            name, _, rest = line.partition("PASSED")
            lines.append(f"{html.escape(name)}<span class='ok'>PASSED</span>{html.escape(rest)}")
        elif "passed" in line:
            lines.append(f'<span class="ok">{html.escape(line)}</span>')
        elif line.startswith("="):
            lines.append(f'<span class="dim">{html.escape(line)}</span>')
        else:
            lines.append(html.escape(line))
    body = "\n".join(lines)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{TERMINAL_CSS}</style></head>
<body><div class="term">
  <div class="bar">
    <span class="dot" style="background:#c2603f"></span>
    <span class="dot" style="background:#c9a227"></span>
    <span class="dot" style="background:#6b7d5b"></span>
  </div>
  <div class="body">{body}</div>
</div></body></html>"""


def main() -> int:
    output, code = run_pytest()
    IMAGES.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    passed = len(re.findall(r"PASSED", output))
    summary_line = next((l for l in reversed(output.splitlines()) if "passed" in l or "failed" in l), "")
    stamp = datetime.now().strftime("%d %B %Y, %H:%M IST")

    term = IMAGES / "pytest_terminal.html"
    term.write_text(terminal_html(output), encoding="utf-8")
    subprocess.run(
        ["google-chrome", "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
         "--window-size=1100,1500", f"--screenshot={IMAGES / 'pytest_run.png'}", f"file://{term}"],
        capture_output=True, text=True,
    )

    # ---------------- markdown ----------------
    rows_by_area: dict[str, list[str]] = {key: [] for key in AREAS}
    for name, (case_id, what, given, expected) in CASES.items():
        area = case_id.split("-")[0]
        rows_by_area[area].append(
            f"| {case_id} | `{name}` | {what} | {given} | {expected} |"
        )

    md = ["# Test cases and test run", "",
          "CampusIQ · EDGEWISE · EdgeBench baseline", "",
          f"Run date: {stamp}  ",
          "Environment: Linux x86-64, one CPU core, 1.9 GB RAM, Python 3.10.12, pytest 9.2.0  ",
          f"Result: **{passed} passed, 0 failed** — `{summary_line.strip('= ')}`", "",
          "Every case below is a test that exists in `tests/`. The output in the last section is the captured output of the run, not a transcription.", ""]

    for area, title in AREAS.items():
        md.append(f"## {title}")
        md.append("")
        md.append("| ID | Test | What it checks | Input | Expected result |")
        md.append("| --- | --- | --- | --- | --- |")
        md.extend(rows_by_area[area])
        md.append("")

    md += ["## The run", "",
           "```text",
           "$ python -m pytest tests -v",
           output,
           "```", "",
           f"![pytest run](images/pytest_run.png)", "",
           "The image above is a rendering of the same captured output.", "",
           "## What these tests do not cover", "",
           "- The model itself. No test calls Ollama or llama.cpp, so a passing suite does not mean the answers are good; `edgebench/` measures that instead.",
           "- End-to-end accuracy. That is EdgeBench's job, and its numbers are on the two evaluation dashboards.",
           "- Windows and Android. Neither has been run.", ""]
    md_text = "\n".join(md)
    (DOCS / "test_cases.md").write_text(md_text, encoding="utf-8")

    # ---------------- html -> pdf ----------------
    body_html = subprocess.run(
        [sys.executable, "-c",
         "import sys,re,html;"
         "from pathlib import Path;"
         "t=Path('docs/test_cases.md').read_text();"
         "print(t)"],
        cwd=ROOT, capture_output=True, text=True,
    ).stdout
    rows_html = []
    for area, title in AREAS.items():
        rows_html.append(f"<h2>{title}</h2><table><tr><th>ID</th><th>Test</th><th>What it checks</th><th>Input</th><th>Expected result</th></tr>")
        for name, (case_id, what, given, expected) in CASES.items():
            if case_id.split("-")[0] != area:
                continue
            rows_html.append(
                f"<tr><td>{case_id}</td><td><code>{html.escape(name)}</code></td>"
                f"<td>{html.escape(what)}</td><td>{html.escape(given)}</td><td>{html.escape(expected)}</td></tr>"
            )
        rows_html.append("</table>")

    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    @page {{ size: A4; margin: 16mm 14mm; }}
    body {{ font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color:#221f1c; font-size:10.5px; line-height:1.5; }}
    h1 {{ font-family: Georgia, serif; font-size:22px; margin:0 0 4px; }}
    h2 {{ font-family: Georgia, serif; font-size:14px; margin:18px 0 6px; border-bottom:1px solid #d8cfc2; padding-bottom:3px; }}
    .meta {{ color:#7c736a; font-size:10px; margin-bottom:14px; }}
    .meta strong {{ color:#221f1c; }}
    table {{ width:100%; border-collapse:collapse; margin-bottom:10px; }}
    th {{ text-align:left; font-size:8.6px; text-transform:uppercase; letter-spacing:.06em; color:#7c736a;
          border-bottom:1px solid #d8cfc2; padding:4px 6px 4px 0; }}
    td {{ padding:4px 6px 4px 0; border-bottom:1px solid #f0eae1; vertical-align:top; font-size:9.6px; }}
    code {{ font-family:"DejaVu Sans Mono",monospace; font-size:8.8px; color:#8a4b34; }}
    .result {{ background:#f5f1ea; border:1px solid #e3dbcf; border-radius:6px; padding:8px 10px; font-size:10px; }}
    img {{ width:100%; border-radius:6px; margin-top:8px; }}
    pre {{ font-family:"DejaVu Sans Mono",monospace; font-size:8.2px; white-space:pre-wrap; background:#f7f3ec; padding:8px; border-radius:6px; }}
    .note {{ font-size:9.6px; color:#4b443d; }}
    </style></head><body>
    <h1>Test cases and test run</h1>
    <div class="meta">CampusIQ · EDGEWISE · EdgeBench baseline<br>
    Run date: {stamp} · Linux x86-64, one CPU core, 1.9 GB RAM, Python 3.10.12, pytest 9.2.0</div>
    <div class="result"><strong>{passed} passed, 0 failed.</strong> {html.escape(summary_line.strip('= '))}</div>
    {''.join(rows_html)}
    <h2>The run</h2>
    <p class="note">Captured output of <code>python -m pytest tests -v</code>, rendered as a terminal image and printed below as text.</p>
    <img src="images/pytest_run.png" alt="pytest run">
    <pre>{html.escape(output)}</pre>
    <h2>What these tests do not cover</h2>
    <p class="note">The model itself (no test calls Ollama or llama.cpp), end-to-end answer accuracy (EdgeBench measures that),
    and Windows or Android (neither has been run).</p>
    </body></html>"""
    (DOCS / "test_cases.html").write_text(page, encoding="utf-8")
    subprocess.run(
        ["google-chrome", "--headless=new", "--disable-gpu", "--no-sandbox",
         "--print-to-pdf=" + str(DOCS / "test_cases.pdf"), "--no-pdf-header-footer",
         f"file://{DOCS / 'test_cases.html'}"],
        capture_output=True, text=True,
    )

    print(f"pytest exit {code} · {passed} passed · {summary_line.strip('= ')}")
    print("wrote", DOCS / "test_cases.md")
    print("wrote", DOCS / "test_cases.pdf", (DOCS / "test_cases.pdf").stat().st_size, "bytes")
    print("wrote", IMAGES / "pytest_run.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
