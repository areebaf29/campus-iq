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
| Presentation | `app.py`, `campusiq/ui/` | upload, chat, citations, status, metrics |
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

Then open the URL Streamlit prints, upload a PDF of 40 pages or more, press **Process document**, and ask a question.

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

**What was actually run, and what was not.** All 25 questions were run: 10 easy, 10 hard and 5 unanswerable. The 800/150 configuration was indexed but not run, so there is no before-and-after table yet; the comparison script is in the repository and produces it as soon as the second run exists. Ollama was not available in this environment (its download URLs returned 404 from the build machine), so all numbers below come from the llama.cpp adapter running the same Qwen2.5-1.5B-Instruct weights, Q4_K_M, on one CPU core with 1.9 GB RAM. Nothing below is estimated.

Generation settings for every question: `num_ctx` 2048, `max_tokens` 160, temperature 0.1, top-5 retrieved passages, 600-token evidence budget, seed 42.

![Answer quality dashboard: 48% correct, 10% citation correct, 100% of unanswerable questions refused, and the three worst failures side by side](docs/images/quality.png)

Answer quality: what the model got right, where it failed, and the three worst failures read back against the syllabus.

![Performance dashboard: mean 29.5 seconds, median 30.2, p95 40.0, peak memory 1674 MB, and the settings that produced them](docs/images/performance.png)

Performance: the response time spread rather than only the average, with the configuration that produced every number.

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
experiments/results/       measured CSVs, metrics JSON, failure analysis
data/documents/            place the sample PDF here (not committed)
pages/                      Streamlit evaluation page
tests/                     unit tests, no model or network required
tools/                     index cache builder, dashboard builder, test report,
                           pipeline figure
docs/                      pipeline diagram, dashboards, test case document,
                           tools and time note, walkthrough, limitations
Modelfile                  Ollama model definition for campusiq-model
```

Run the tests with `pytest -q`: 43 tests, no model and no network. They cover PDF
validation, page extraction, empty pages, chunk metadata and overlap, citation
parsing, abstention logic and the FAISS round trip.

![The test suite running: 43 passed in 0.97 seconds, listed test by test](docs/images/pytest_run.png)

The suite as it runs, one line per test.

The behaviour those tests pin down is written out question by question in
[`docs/test_cases.pdf`](docs/test_cases.pdf), with the same content in
[`docs/test_cases.md`](docs/test_cases.md): the case, what it expects, and what
would count as a failure.

## Platform roadmap

- **Linux, CPU** — built and measured here.
- **Windows 11** — the intended development target. The same Python code runs; it has not been run on Windows by the author yet, and this README will not claim it until it has.
- **Android** — deferred. The design keeps inference behind `ModelRuntime`, so a mobile runtime can replace Ollama or llama.cpp without touching retrieval, prompting, citation or evaluation. Ollama is not assumed to be that runtime.

## University research

The AI Campus Opportunity Map, a scored list of 25 private universities, is a separate deliverable and is not part of this repository.

## License and data

Code: use it freely. The sample document is a public syllabus published by Osmania University; it is downloaded by the user and not committed here.
