# CampusIQ

A document question answering assistant that runs entirely on one machine. Upload a PDF, ask questions, get answers with the page they came from. No paid API, no cloud model, no document text leaving the laptop.

Part of **EDGEWISE**, a set of tools for private and measurable AI in institutions. Evaluation is done with **EdgeBench**, which lives in this repository and produces every number below.

## Who it is for

University and college offices that hold documents they are not allowed to paste into a public chatbot: syllabi, committee minutes, examination regulations, accreditation files, student records. A faculty member or administrator uploads the PDF, asks a question in plain language, and gets an answer they can check, because the page is printed under it.

## What it does

- Reads a PDF page by page and keeps the physical page number with every chunk of text.
- Builds a local vector index (FAISS) from local embeddings.
- Answers only from the retrieved passages and cites them as `[p.12]`.
- Refuses to answer when the document does not contain the answer, instead of guessing.
- Shows response time, peak memory and the passages behind each answer.
- Logs each question locally for audit, without storing the document text twice.

## How the parts fit together

![CampusIQ pipeline: ingestion once per document, then a question path through retrieval, the local model and two checks](docs/pipeline.png)

The top lane runs once when a PDF is processed. The bottom lane runs for every
question, and the index the first lane builds is what the second lane searches.
Both checks at the end of the question path can stop an answer: a citation that
does not point at a retrieved passage, or a question the document does not
answer.

Layers, so the parts can be replaced without rewriting the rest:

| Layer | Files | Responsibility |
| --- | --- | --- |
| Presentation | `app.py`, `campusiq/ui/` | upload, chat, citations, metrics |
| Application | `campusiq/pipeline.py` | orchestration of ingest, index, answer |
| Knowledge processing | `campusiq/ingestion/` | validation, extraction, cleaning, chunking |
| Retrieval | `campusiq/retrieval/` | embeddings, FAISS store, retriever |
| Inference | `campusiq/inference/` | `ModelRuntime` interface, Ollama adapter, llama.cpp adapter |
| Trust and observability | `campusiq/answering/`, `campusiq/monitoring/` | citations, abstention, latency, memory, audit log |
| Evaluation | `edgebench/` | 25 questions, runner, metrics, comparison, failure analysis |

## Stack

Python 3.11 (runs on 3.10), Streamlit, PyMuPDF, FAISS CPU, NumPy, pandas, requests, psutil, pytest. Model: **Qwen2.5-1.5B-Instruct**, 1.54B parameters, served by Ollama as `campusiq-model`. Embeddings: **nomic-embed-text** (768 dimensions). No LangChain, no LlamaIndex, no PyTorch.

Hardware this was developed and measured on: a single-core Linux container, 1.9 GB RAM, CPU only. The intended machine is a Windows 11 laptop with 8 GB RAM.

## Run it in under 10 minutes

Prerequisites: Python 3.10 or newer, and Ollama installed.

```bash
# 1. Ollama and the two models (one time, needs internet)
#    Windows/macOS: install from https://ollama.com/download
ollama pull qwen2.5:1.5b
ollama pull nomic-embed-text

# 2. Build the application model with the settings CampusIQ expects
ollama create campusiq-model -f Modelfile

# 3. Project
git clone https://github.com/areebaf29/campus-iq.git
cd campus-iq
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 4. Run
streamlit run app.py
```

Then open the URL Streamlit prints, attach a PDF of 40 pages or more in the composer at the bottom of the page, and ask a question.

The sample document used for evaluation is the Osmania University B.E. CSE (AI and Data Science) syllabus, Regulations 2020-2024, published by the Faculty of Engineering, Osmania University:

```bash
curl -L -o data/documents/osmania_ai_ds.pdf "https://mjcollege.ac.in/documents/BE%20CSE%20AI%26DS%20%2019-5-2022%20%20scheme%20and%20syllabus.pdf"
```

69 pages. It is a public university syllabus, which is what the assignment suggested.

### Run without Ollama (CPU only, no service)

If you cannot install Ollama, the llama.cpp adapter runs the same model from a GGUF file:

```bash
pip install llama-cpp-python
export CAMPUSIQ_RUNTIME=llamacpp
export CAMPUSIQ_MODEL_PATH=/path/to/qwen2.5-1.5b-instruct-q4_k_m.gguf
export CAMPUSIQ_EMBED_BACKEND=llamacpp
export CAMPUSIQ_EMBED_PATH=/path/to/nomic-embed-text-v1.5.f16.gguf
streamlit run app.py
```

This is the path that produced the numbers below, because Ollama could not be installed in the environment where this was built.

## Appearance

The app is pinned to a light theme in `.streamlit/config.toml`: white background, near-black text, one brick accent, grey secondary text, light sidebar. That file overrides the operating system theme, so the product looks the same on every machine. The dashboards use the same palette.

The interface is one conversation. The attached PDF sits at the top of the thread as a single file row with its page and chunk counts, questions run down the right in a tinted bubble, and answers come back on the left in grey with the cited page and the response and peak-memory timings inside the foot of the bubble. The composer is pinned to the bottom of the page and holds the attach control and the question in the same field, so there is no separate upload card and no step numbering. There is no status panel either: if the model or the embedding model is missing, one short line appears under the conversation saying what to run, and when everything works the user sees nothing about status at all.

## Dashboards

![Answer quality: 48% correct, 10% citation correct, every unanswerable question refused, and the top-5 against top-2 comparison](docs/images/quality.png)

Answer quality, with the top-5 against top-2 comparison and the three worst failures from the run.

![Performance: mean 29.5 seconds, median 30.2, p95 40.0, peak memory 1674 MB, and the settings behind them](docs/images/performance.png)

Performance: the response time spread rather than only the average, and the configuration that produced every number.

Two self-contained HTML dashboards, generated from the result files:

```bash
python tools/make_dashboards.py
```

That one command rewrites `docs/dashboard_quality.html` and `docs/dashboard_performance.html` from whatever is in `experiments/results/`; nothing in those pages is typed in by hand. The Streamlit app has the same two views under Evaluation, in the sidebar, and it re-reads the result files on every render and refreshes itself every 30 seconds while open. Both the HTML pages and the Streamlit page print the time the data was last written and the time the page was rendered.

To be plain about what that means: the pages reflect the newest results **in the folder** when they are regenerated or refreshed. This is not a live server, it does not poll anything, and it has no internet connection.

## Tests

`docs/test_cases.md` and `docs/test_cases.pdf` list all 43 test cases with their inputs and expected results, followed by the captured output of `python -m pytest tests -v`:

![pytest run](docs/images/pytest_run.png)

## Reproduce the evaluation

```bash
# index the sample document (baseline: 500-token chunks, 100-token overlap)
python edgebench/run_evaluation.py --config baseline --pdf data/documents/osmania_ai_ds.pdf --out experiments/results/baseline.csv

# same questions, experiment configuration (800/150)
python edgebench/run_evaluation.py --config improved --pdf data/documents/osmania_ai_ds.pdf --out experiments/results/improved.csv

# metrics, comparison, failures
python edgebench/metrics.py --results experiments/results/baseline.csv --grades edgebench/grades_baseline.csv --out experiments/results/baseline_metrics.json
python edgebench/compare_runs.py --baseline experiments/results/baseline_metrics.json --improved experiments/results/improved_metrics.json --out experiments/results/comparison.md
python edgebench/failure_analysis.py --results experiments/results/baseline.csv --grades edgebench/grades_baseline.csv --top 3
```

`edgebench/questions.csv` holds the 25 questions: 10 easy, 10 hard, 5 that the document cannot answer. Each row carries the expected answer, the expected page and the evidence it comes from. Grading columns are filled by reading the answers; `edgebench/grades_baseline.csv` is the graded baseline.

## Measured results

**What was actually run, and what was not.** All 25 questions were run: 10 easy, 10 hard and 5 unanswerable. Three configurations were run on all 25 questions, so both before-and-after tables below are measured on both sides: baseline, top-2 retrieval, and 800/150 chunks. Ollama was not available in this environment (its download URLs returned 404 from the build machine), so all numbers below come from the llama.cpp adapter running the same Qwen2.5-1.5B-Instruct weights, Q4_K_M, on one CPU core with 1.9 GB RAM. Nothing below is estimated.

Generation settings for every question: `num_ctx` 2048, `max_tokens` 160, temperature 0.1, top-5 retrieved passages, 600-token evidence budget, seed 42.

| Metric | Baseline (500/100, 25 questions) |
| --- | --- |
| Answers correct | 12 / 25 (48.0%) |
| Easy correct | 3 / 10 (30.0%) |
| Hard correct | 4 / 10 (40.0%) |
| Citation correct (cited the expected page) | 2 / 20 (10.0%) |
| Answers with an invented or wrong document fact | 5 / 20 (25.0%) |
| False abstentions on answerable questions | 6 / 20 (30.0%) |
| Correct abstentions on unanswerable questions | 5 / 5 (100%) |
| Expected page retrieved (recall@5) | 15 / 20 (75.0%) |
| Mean response time | 29.5 s |
| Median response time | 30.2 s |
| P95 response time | 40.0 s |
| Peak memory (process RSS) | 1673.7 MB |

### One setting changed: retrieval depth, top-5 down to top-2

Same model, same prompt, same embeddings, same 500/100 chunks, same 25 questions, same grading. The only difference is how many passages the model is given.

| Metric | Baseline top-5 | Experiment top-2 | Difference |
| --- | --- | --- | --- |
| Overall accuracy | 48.0% | 44.0% | -4.0 pp |
| Easy accuracy | 30.0% | 20.0% | -10.0 pp |
| Hard accuracy | 40.0% | 40.0% | +0.0 pp |
| Citation correct | 10.0% | 5.0% | -5.0 pp |
| Expected page retrieved | 75.0% | 50.0% | -25.0 pp |
| Invented or wrong fact | 25.0% | 30.0% | +5.0 pp |
| False abstention | 30.0% | 25.0% | -5.0 pp |
| Correct abstentions | 100.0% | 100.0% | +0.0 pp |
| Mean latency | 29.53 s | 25.07 s | -4.46 s |
| P95 latency | 39.98 s | 36.82 s | -3.16 s |
| Peak memory | 1674 MB | 1644 MB | -30 MB |

This one bites. Halving the evidence dropped the expected page out of context for a quarter of the answerable questions (recall 75.0% to 50.0%), and accuracy, easy accuracy and citation accuracy all fell with it. Two things improved: false abstentions fell 30.0% to 25.0%, and it got about four seconds faster per answer because the prompt is half the length. Invented facts rose 25.0% to 30.0%: with less evidence in front of it, the model filled gaps.

The lesson for the product is the opposite of "less is more": at this model size, five passages is already tight, and cutting evidence buys speed at the cost of accuracy. The next experiment should go the other way, top-8 with a section-level chunking pass.

#### Second experiment: chunk size, a null result

Changing chunks from 500/100 to 800/150 changed nothing: 48.0% accuracy on both, 10.0% citation on both, 75.0% retrieval on both, and latency and memory within a second and four megabytes. Every page of this syllabus is shorter than 500 tokens, so one page becomes one chunk at both settings; the index went from 74 chunks to 70 and retrieval returned the same pages for all 25 questions. The setting had nothing to act on. That is why the retrieval-depth experiment above is the headline.

The gap between retrieval and answering is the story: the right page was retrieved for 15 of 20 answerable questions, but only 7 of them were answered correctly and only 2 cited the right page. Retrieval is not the bottleneck; prompt-level reasoning over tables and long pages is.

### Three worst failures

Full text in `experiments/results/failure_analysis.md`.

1. **H07, marks read as credits.** Asked how many credits PC402AD carries and how long its exam is, it answered "30 credits" and "70 clock hours". It took the CIE and SEE marks columns from the scheme table and called them credits and hours. The correct answer is 2 credits and a 2 hour exam. Fix: parse scheme tables into a structured row (code, L, T, P, credits, CIE, SEE, hours) at ingestion time and pass the parsed row as evidence instead of raw text.
2. **H08, wrong table.** Asked for the PE-V electives of semester VIII, it listed open electives with OE codes. Two tables sit on adjacent pages with similar layouts. Fix: include the table caption or the heading above a chunk in the chunk text, and retrieve at the section level.
3. **E03, confident wrong code.** Asked for the Artificial Intelligence course code it answered PC601AD, which is Machine Learning. The right page (35) was retrieved and ranked first, and the model still pulled a code from a higher-ranked neighbouring passage. Fix: restrict the evidence to fewer, longer passages and instruct the model to name the passage it used before answering.

## Known limitations

- **Abstention is safe but blunt.** All 5 unanswerable questions were correctly refused, and 6 of the 20 answerable ones were refused too. It does not invent an answer when the document is silent; it also gives up when the answer is there.
- **Citation formatting is the weakest part.** The model often answers without a page tag, or tags the wrong page. `citation_accuracy` is 10.0%, and that is the number to attack next.
- **Slow on one core.** 29 seconds per answer is CPU-only, single-threaded, with a 1.5B model. On a modern laptop expect several times faster; that has not been measured here.
- **Token counts are approximate.** Chunk sizes use a whitespace/punctuation tokeniser, consistent across configurations but not identical to BPE counts.
- **Tables are passed as text.** Scheme tables survive extraction but their column meaning does not, which is the root cause of the top failure.
- **Scanned PDFs are not supported.** Image-only pages are detected and reported; OCR is out of scope for v1.
- **Memory is process RSS.** For the llama.cpp adapter the model runs inside the process, so the figure is the real footprint. Under Ollama it would measure the client only.
- **Not production-secure.** No compliance assessment has been done. The audit log stores questions and pages, not document text.

## Repository layout

```
app.py                     Streamlit application
campusiq/                  product code, one package per layer
edgebench/                 questions, runner, metrics, comparison, failures
experiments/results/       measured CSVs, metrics JSON, failure analysis, comparison
pages/2_Evaluation.py      the Evaluation views inside the app
tools/                     dashboard build, test report, resumable index builder,
                           pipeline figure
docs/                      pipeline diagram, dashboards, screenshots, test cases,
                           walkthrough, tools and time note
data/documents/            place the sample PDF here (not committed)
tests/                     unit tests, no model or network required
Modelfile                  Ollama model definition for campusiq-model
```

Run the tests with `pytest -q`. They cover PDF validation, page extraction, empty pages, chunk metadata and overlap, citation parsing, abstention logic and the FAISS round trip. None of them need a model.

## Platform roadmap

- **Linux, CPU** — built and measured here.
- **Windows 11** — the intended development target. The same Python code runs; it has not been run on Windows by the author yet, and this README will not claim it until it has.
- **Android** — deferred. The design keeps inference behind `ModelRuntime`, so a mobile runtime can replace Ollama or llama.cpp without touching retrieval, prompting, citation or evaluation. Ollama is not assumed to be that runtime.

## University research

The AI Campus Opportunity Map, a scored list of 25 private universities, is a separate deliverable and is not part of this repository.

## License and data

Code: use it freely. The sample document is a public syllabus published by Osmania University; it is downloaded by the user and not committed here.
