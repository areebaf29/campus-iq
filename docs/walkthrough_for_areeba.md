# Walkthrough for the live call

Written the way you would explain it out loud. If they ask "what does this line do", the answer is here.

## The 30 second version

CampusIQ answers questions about a PDF without sending anything to the internet. You upload a document, it cuts the text into chunks that remember which page they came from, turns each chunk into a list of numbers (an embedding) so it can find similar text later, and stores those numbers in a search index. When you ask a question, it finds the five closest chunks, puts them in a prompt with the page number attached, and asks a small local model to answer using only those chunks. Then it checks whether the answer actually cited a page that was retrieved. If the model says it cannot find the answer, or the evidence looks weak, the app says so instead of guessing.

## Why these choices

**Why a 1.5B model and not something bigger?** The assignment caps it at 4B. 1.5B runs on a laptop CPU without a GPU, in about 1.7 GB of memory. Bigger models answer better but stop being "runs on your own machine" for a normal laptop.

**Why Qwen2.5-1.5B-Instruct?** It is open source, instruction tuned, and follows "answer only from this text" style instructions better than most models its size. It also has a chat template that both Ollama and llama.cpp handle without extra work.

**Why Ollama as the default runtime?** It is the easiest thing for a Windows user to install and it manages the model files. But it could not be installed in the environment I built this in, so I wrote a second adapter for llama.cpp, which loads the same GGUF file directly. That is also why the measured numbers say llama.cpp: I am not going to report numbers from a runtime I did not run.

**Why FAISS?** It is a few megabytes, CPU only, and does exact search. For 70 chunks an approximate index would be overkill.

**Why nomic-embed-text?** It is small, local, and it takes a "search_query:" / "search_document:" prefix which improves matching. 768 dimensions is enough for text this length.

**Why chunk per page instead of across pages?** A citation has to point to exactly one page. If a chunk spans two pages, the answer cannot honestly say which page it came from. The cost is that a chunk can end mid-sentence; I accepted that trade.

**Why 500 tokens with 100 overlap?** That is the baseline the brief specifies. Overlap means a sentence cut at the end of one chunk usually appears whole in the next one.

**Why show the page number in the answer text instead of a separate field?** Because then the citation is part of what the model produced, and I can check it against what was actually retrieved. A citation the app attaches afterwards would always look right and prove nothing.

## The files, one by one

- `app.py` — the Streamlit screen. Sidebar shows whether the model and embeddings are alive and how much memory is free. Upload, process, ask. Every answer shows the answer, the pages used, the passages, the response time and peak memory.
- `campusiq/config.py` — every setting in one place: model name, context length, max tokens, top-k, chunk size, overlap. An experiment changes one number here, nothing else.
- `campusiq/ingestion/document_loader.py` — checks the file is a real PDF, not empty, not encrypted, and has enough pages. Raises a specific error instead of quietly returning nothing.
- `campusiq/ingestion/text_extractor.py` — PyMuPDF, one entry per page, keeps the physical page number. A page with no text is either blank or a scan, and both are reported.
- `campusiq/ingestion/text_cleaner.py` — fixes hyphenated line breaks, joins wrapped lines, removes headers and footers that repeat on most pages. It does not touch numbers, course codes or list markers, because those are exactly what people ask about.
- `campusiq/ingestion/chunking.py` — splits each page into overlapping windows of tokens and stores page, position, chunk id and token count. The token count is approximate (whitespace and punctuation), which I state rather than hide.
- `campusiq/retrieval/embeddings.py` — two adapters, Ollama and llama.cpp, behind one interface. Vectors are L2-normalised so inner product equals cosine similarity.
- `campusiq/retrieval/vector_store.py` — builds the FAISS index, saves it with the chunk metadata next to it, refuses to load if the vector count and chunk count disagree.
- `campusiq/retrieval/retriever.py` — embeds the question, asks FAISS for the top five, returns chunks with scores.
- `campusiq/inference/base_runtime.py` — the `ModelRuntime` interface: `generate()`, `health_check()`. This is the seam for Android later.
- `campusiq/inference/ollama_runtime.py` — HTTP to the local Ollama server. Latency is measured around the call only, so model loading is not hidden inside a user's wait time.
- `campusiq/inference/llamacpp_runtime.py` — loads the GGUF file in-process. This is what produced the numbers.
- `campusiq/answering/prompt_builder.py` — the system prompt with seven rules and one example answer showing the `[p.12]` format. Passages are labelled `[S1 | page 12]` and trimmed to a token budget.
- `campusiq/answering/citation_validator.py` — pulls `[p.12]`, `[p 12]`, `[page 12]`, `[pp.31-34]` and `[S2]` out of the answer, then splits them into pages that were retrieved and pages that were not.
- `campusiq/answering/abstention.py` — abstains if the model says it cannot find the answer, or if the best retrieval score is below a floor that is off by default. A missing citation is recorded as a citation failure, not turned into an abstention, because hiding it would hide the real behaviour.
- `campusiq/answering/answer_generator.py` — runs retrieve, prompt, generate, validate, decide, and returns everything with timings.
- `campusiq/monitoring/performance.py` — reads resident memory from the OS, tracks the peak per request.
- `campusiq/monitoring/audit_log.py` — one JSON line per question: question, pages, timing, abstention reason. No document text.
- `campusiq/pipeline.py` — glues it together and picks the runtime from environment variables.
- `edgebench/` — the 25 questions, the runner (writes each row as it finishes, so an interrupted run keeps its measurements), the metrics, the before/after table, and the failure extractor.

## The numbers, and what they mean

All 25 questions were run: 10 easy, 10 hard, 5 unanswerable. Everything below is measured, not estimated.

- **12 of 25 correct.** 7 of the 20 answerable ones, plus all 5 refusals counted as correct. Low, and I am not dressing it up.
- **Retrieval got the right page 15 of 20 times.** So the searching works. The answering does not.
- **Only 2 of 20 answers cited the right page.** This is the weakest number. The model often answers without a page tag at all, or tags the page it was reading rather than the page the fact is on.
- **5 of 20 answers contained a fact that is wrong or invented.** Two of those are table misreads (marks read as credits), one is the wrong table, one is a wrong course code, one is a wrong credit total.
- **6 of 20 were false abstentions** — it said it could not find something that was sitting in a retrieved passage. That is the most fixable problem: the evidence is there and the model refuses it.
- **All 5 unanswerable questions were refused correctly**, so it does not invent answers when the document is silent. It is too quick to refuse when the answer is there, which is the trade I would tune next.
- **29.5 seconds average, 40 seconds at the 95th percentile, 1.67 GB peak memory.** Single CPU core, 1.5B model. On a laptop with four or eight cores this should be several times faster; I have not measured that, so I will not claim it.

## The one setting I changed, and what it did

The brief asks for one changed setting, re-run, before and after. I changed how many passages the model gets: five down to two, everything else identical, all 25 questions, graded the same way.

Overall accuracy went 48.0% to 44.0%. Easy questions 30.0% to 20.0%. Hard stayed at 40.0%. Citation accuracy 10.0% to 5.0%. The expected page was retrieved 75.0% of the time with five passages and 50.0% with two. Invented facts rose from 25.0% to 30.0%. False abstentions actually improved, 30.0% to 25.0%. Answers got faster, 29.5 seconds down to 25.1, because the prompt is half as long.

What it means: with five passages the right page was usually somewhere in the prompt; with two it often was not, and everything downstream fell with it. Less evidence bought speed and cost accuracy. So the honest next step is the other direction, more evidence with better chunking, not less.

## The second experiment that changed nothing

I also tried 800-token chunks with 150 overlap against 500 with 100. Every quality number came out identical: 48.0% accuracy, 10.0% citation, 75.0% retrieval, 25.0% invented facts, 30.0% false abstention. Latency and memory moved by under a second and four megabytes.

That is not a broken experiment, it is the finding. Every page of this syllabus is shorter than 500 tokens, so one page becomes one chunk at both settings. The index went from 74 chunks to 70 and retrieval returned the same pages for all 25 questions, so chunk size had nothing to act on. I am reporting it as a null result rather than picking settings until something improved.

## The three failures, in my words

**One: it read the marks as credits.** Asked how many credits one course carries, it said 30 credits and a 70 hour exam. Those are the internal assessment and end-semester marks columns from the scheme table, sitting right next to the credits column. The model saw a row of numbers and picked the wrong two. Fix: parse those tables into labelled fields when the PDF is ingested, and hand the model a row that says "credits: 2, CIE: 30, SEE: 70" instead of raw text.

**Two: it answered from the wrong table.** Asked which electives belong to semester VIII, it listed open electives with OE codes. Two tables on nearby pages look almost identical, and the retrieved one was the wrong one. Fix: put the table heading into the chunk text so the two tables are distinguishable, and retrieve whole sections rather than fixed windows.

**Three: confident and wrong on an easy question.** Asked for the AI course code, it answered the Machine Learning code. Page 35, which has the right answer, was the top retrieved passage, and it still picked a code from a neighbouring passage. Fix: fewer passages with more text each, and make the model name the passage it used before it answers.

## If they push back

**"Your experiment showed no change. Was it worth running?"** Yes, because it told me where the bottleneck is not. Chunk size is not the lever on a 69-page syllabus with short pages; the answering step is. That is why the next three fixes are about how evidence is presented, not how it is cut.

**"Why is accuracy only 48%?"** Because I ran a 1.5B model on one CPU core with a 600-token evidence budget and reported what came out. The value of the number is that it is real and it points at the three fixes above. A bigger budget and structured tables are the next step, and I know which one to do first.

**"Is this just a wrapper around someone's model?"** The model is a component, like the PDF parser. The work here is the pipeline: page-accurate chunking, citation checking that catches wrong pages, an abstention decision that does not trust the model alone, and an evaluation harness that measures each part separately.

**"What happens when it does not know?"** It answers "I could not find sufficient evidence in the uploaded document to answer this question." On the five questions the document cannot answer, it did exactly that every time. On answerable questions it refuses too often, 6 of 20, and that is the trade I would tune next.

**"Why should a university care?"** Because the document never leaves the machine. No API key, no per-seat cloud cost, no data processing agreement to negotiate, and it works when the internet does not.
