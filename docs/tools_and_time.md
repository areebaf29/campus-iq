# Tools used, time spent, and week one

## Tools

| Tool | Where it was used |
| --- | --- |
| Claude (Anthropic) | Writing and reviewing the code, the README, the prompt wording, and the evaluation analysis. Every file in this repository was drafted with it and then run, tested and corrected. |
| Qwen2.5-1.5B-Instruct (GGUF, Q4_K_M) | The model under test. Local, no API. |
| nomic-embed-text v1.5 (GGUF, f16) | Local embeddings, 768 dimensions. |
| llama-cpp-python | The inference runtime used for the measurements, because Ollama could not be installed in the build environment. |
| FAISS (CPU) | Vector index. |
| PyMuPDF | PDF page extraction. |
| Streamlit | The application interface. |
| Python, pandas, psutil, pytest | Plumbing, measurement, tests. |
| Osmania University syllabus PDF | The public document, 69 pages, downloaded from mjcollege.ac.in. |

No paid AI API and no cloud language model is used by the product. No other person's work was copied.

## Time spent

About five hours of working time, of which roughly:

- 1 hour on the pipeline (extraction, chunking, embeddings, FAISS, retrieval).
- 1 hour on prompting, citations and abstention.
- 40 minutes on the Streamlit interface.
- 2 hours 30 minutes on EdgeBench: writing the 25 questions, building three indexes, running 75 questions in total across three configurations, grading every answer by hand, computing the metrics and the comparisons.
- 40 minutes on the README and this note.

The single biggest time cost was CPU inference: 29 seconds per answer, and re-indexing after every chunking change.

## Where the time went, in one line

Two full 25-question runs on one CPU core, about 25 minutes of pure generation each, plus two re-indexings. Grading 25 answers by hand twice took about 30 minutes and was the most useful half hour of the project.

## What I would build in week one

1. **Structured table extraction.** The top failure is the model reading CIE and SEE marks as credits. On day one I would parse the scheme tables in the syllabus into rows and pass the parsed row as evidence. That one change should fix the class of failure behind H07 and much of the citation noise.
2. **Citation enforcement and measurement.** Make a page citation mandatory in the answer format, reject answers without one, and re-run EdgeBench to see citation accuracy move from 10.5%. Right now the citation number is the honest weak spot.
3. **Finish the evaluation.** Run the five unanswerable questions and the 800/150 configuration, so abstention is measured and the before-and-after table exists with real numbers on both sides.
4. **A page-level viewer.** Clicking a citation should open the PDF at that page with the passage highlighted. For an office that has to check an answer, this is the feature that decides whether they trust the tool.
5. **Windows check.** Run the whole thing on the 8 GB Windows laptop it is meant for, and record real latency there instead of assuming it.

Not in week one: Android, OCR, multi-document workspaces. Each needs design decisions that would slow down getting the core trustworthy.
