# Test cases and test run

CampusIQ · EDGEWISE · EdgeBench baseline

Run date: 27 December 2026, 20:59 IST  
Environment: Linux x86-64, one CPU core, 1.9 GB RAM, Python 3.10.12, pytest 9.2.0  
Result: **43 passed, 0 failed** — `43 passed in 0.97s`

Every case below is a test that exists in `tests/`. The output in the last section is the captured output of the run, not a transcription.

## Document validation and page extraction

| ID | Test | What it checks | Input | Expected result |
| --- | --- | --- | --- | --- |
| DL-01 | `test_accepts_valid_pdf` | A real PDF is accepted and its facts are returned | 2-page PDF generated in the test | page_count 2, name returned |
| DL-02 | `test_rejects_non_pdf` | A non-PDF file is refused | notes.txt containing text | DocumentError raised |
| DL-03 | `test_rejects_missing_file` | A missing path is refused | path that does not exist | DocumentError raised |
| DL-04 | `test_rejects_empty_file` | A zero-byte file is refused | empty .pdf | DocumentError raised |
| DL-05 | `test_rejects_too_few_pages` | A page minimum is enforced when set | 2-page PDF with min_pages=10 | DocumentError raised |
| DL-06 | `test_rejects_garbage_pdf` | A corrupt file with a PDF header is refused | bytes starting %PDF-1.4 then junk | DocumentError raised |
| DL-07 | `test_extracts_one_entry_per_page` | Extraction keeps one entry per page in order | 4-page PDF with course text | 4 pages numbered 1-4, text present |
| DL-08 | `test_blank_pages_are_reported_not_dropped` | Blank pages are reported, never dropped | 3-page PDF with no text | 3 pages kept, all flagged empty |

## Text cleaning

| ID | Test | What it checks | Input | Expected result |
| --- | --- | --- | --- | --- |
| CL-01 | `test_hyphenated_line_break_is_joined` | Hyphenated line breaks are repaired | machine learn-\ning models | contains 'learning' |
| CL-02 | `test_wrapped_prose_lines_are_joined` | Wrapped prose lines are joined | two lines split mid sentence | one continuous sentence |
| CL-03 | `test_numbers_and_course_codes_survive` | Numbers and course codes are preserved | course code and credit line | 21ADT201 and 163 both present |
| CL-04 | `test_repeated_headers_are_removed` | Running headers and footers are removed | 10 pages sharing one header line | header gone, body text kept |
| CL-05 | `test_clean_pages_keeps_page_order` | Cleaning preserves page order | two pages of text | pages returned as [1, 2] |
| CL-06 | `test_empty_page_stays_flagged` | An empty page stays flagged after cleaning | one empty page | is_empty is True |

## Chunking

| ID | Test | What it checks | Input | Expected result |
| --- | --- | --- | --- | --- |
| CH-01 | `test_chunks_keep_page_numbers` | Every chunk carries document and page metadata | 3 pages, 400 words each | page numbers 1-3, chunk ids prefixed by page |
| CH-02 | `test_no_chunk_crosses_a_page_boundary` | No chunk spans two pages | same 3-page input | each chunk contains only its own page marker |
| CH-03 | `test_overlap_repeats_text` | Overlap repeats the boundary text | 60 tokens, size 20, overlap 5 | last 5 words of chunk 1 start chunk 2 |
| CH-04 | `test_chunk_size_is_respected` | Chunks do not exceed the size limit | 200 tokens, size 50 | no chunk longer than 50 words |
| CH-05 | `test_invalid_overlap_rejected` | An impossible overlap is refused | size 20, overlap 20 | ValueError raised |
| CH-06 | `test_empty_pages_are_skipped` | Empty pages produce no chunks | one empty page, one full page | one chunk, from page 2 |
| CH-07 | `test_approx_tokens_counts_punctuation` | The token approximation counts punctuation | 'hello, world.' | 4 tokens |

## Citation validation

| ID | Test | What it checks | Input | Expected result |
| --- | --- | --- | --- | --- |
| CT-01 | `test_extracts_bracket_page_formats` | Bracket page citations are parsed | [p.12] and [p 24] | pages [12, 24] |
| CT-02 | `test_extracts_page_word_form` | The long form is parsed | [page 7] | page [7] |
| CT-03 | `test_range_takes_first_page` | A page range resolves to its first page | [pp.31-34] | page [31] |
| CT-04 | `test_no_citation_returns_empty` | An answer with no citation returns nothing | plain sentence | empty list |
| CT-05 | `test_source_marker_resolves_to_page` | A passage marker maps to its page | [S2] with pages 11 and 27 retrieved | page 27, valid citation true |
| CT-06 | `test_invalid_page_is_flagged` | A page that was not retrieved is flagged | [p.99] with pages 11 and 27 | invalid [99], no valid citation |
| CT-07 | `test_mixed_citations_split_correctly` | Valid and invalid citations are separated | [p.11] and [p.99] | valid [11], invalid [99] |
| CT-08 | `test_source_index_out_of_range_is_ignored` | An out-of-range passage marker is ignored | [S7] with one passage retrieved | no cited pages |

## Abstention

| ID | Test | What it checks | Input | Expected result |
| --- | --- | --- | --- | --- |
| AB-01 | `test_canonical_sentence_is_abstention` | The standard refusal sentence is detected | the fixed sentence | True |
| AB-02 | `test_paraphrased_refusal_is_abstention` | Paraphrased refusals are detected | 'the document does not contain ...' | True |
| AB-03 | `test_real_answer_is_not_abstention` | A real answer is not treated as a refusal | a sentence with a citation | False |
| AB-04 | `test_empty_answer_counts_as_abstention` | An empty answer counts as a refusal | whitespace only | True |
| AB-05 | `test_answered_with_valid_citation_is_not_abstention` | A cited answer is accepted | answer plus valid citation | no abstention |
| AB-06 | `test_missing_citation_is_a_citation_failure_not_an_abstention` | A missing citation is scored, not hidden | answer with no citation | answer returned, citation failure recorded |
| AB-07 | `test_low_score_gate_only_when_configured` | The retrieval-score floor only applies when set | low score, floor 0 and floor 0.5 | no abstention, then abstention |
| AB-08 | `test_model_abstention_wins_even_with_citation` | A model refusal wins over a citation | refusal sentence plus citation | abstained, reason model_abstained |

## Vector store

| ID | Test | What it checks | Input | Expected result |
| --- | --- | --- | --- | --- |
| VS-01 | `test_add_and_search_returns_closest_chunk` | Search returns the nearest chunk | 5 synthetic vectors | query vector returns its own chunk, score > 0.99 |
| VS-02 | `test_count_mismatch_rejected` | Vector and chunk counts must match | 3 vectors, 2 chunks | VectorStoreError raised |
| VS-03 | `test_wrong_dimension_rejected` | Vector dimension must match the index | 8-dim vectors into a 4-dim index | VectorStoreError raised |
| VS-04 | `test_save_and_load_round_trip` | An index survives save and reload | 4 vectors written to disk | 4 vectors, same chunk ids, same search result |
| VS-05 | `test_load_missing_index_raises` | Loading a missing index fails loudly | empty directory | VectorStoreError raised |
| VS-06 | `test_search_on_empty_index_returns_nothing` | Searching an empty index returns nothing | no vectors added | empty list |

## The run

```text
$ python -m pytest tests -v
============================= test session starts ==============================
platform linux -- Python 3.10.12, pytest-9.2.0, pluggy-1.7.0 -- /usr/bin/python3
rootdir: /workspace/edgewise-campus-intelligence
plugins: anyio-4.16.0, platformdirs-4.12.4
collecting ... collected 43 items

tests/test_abstention.py::test_canonical_sentence_is_abstention PASSED   [  2%]
tests/test_abstention.py::test_paraphrased_refusal_is_abstention PASSED  [  4%]
tests/test_abstention.py::test_real_answer_is_not_abstention PASSED      [  6%]
tests/test_abstention.py::test_empty_answer_counts_as_abstention PASSED  [  9%]
tests/test_abstention.py::test_answered_with_valid_citation_is_not_abstention PASSED [ 11%]
tests/test_abstention.py::test_missing_citation_is_a_citation_failure_not_an_abstention PASSED [ 13%]
tests/test_abstention.py::test_low_score_gate_only_when_configured PASSED [ 16%]
tests/test_abstention.py::test_model_abstention_wins_even_with_citation PASSED [ 18%]
tests/test_chunking.py::test_chunks_keep_page_numbers PASSED             [ 20%]
tests/test_chunking.py::test_no_chunk_crosses_a_page_boundary PASSED     [ 23%]
tests/test_chunking.py::test_overlap_repeats_text PASSED                 [ 25%]
tests/test_chunking.py::test_chunk_size_is_respected PASSED              [ 27%]
tests/test_chunking.py::test_invalid_overlap_rejected PASSED             [ 30%]
tests/test_chunking.py::test_empty_pages_are_skipped PASSED              [ 32%]
tests/test_chunking.py::test_approx_tokens_counts_punctuation PASSED     [ 34%]
tests/test_citations.py::test_extracts_bracket_page_formats PASSED       [ 37%]
tests/test_citations.py::test_extracts_page_word_form PASSED             [ 39%]
tests/test_citations.py::test_range_takes_first_page PASSED              [ 41%]
tests/test_citations.py::test_no_citation_returns_empty PASSED           [ 44%]
tests/test_citations.py::test_source_marker_resolves_to_page PASSED      [ 46%]
tests/test_citations.py::test_invalid_page_is_flagged PASSED             [ 48%]
tests/test_citations.py::test_mixed_citations_split_correctly PASSED     [ 51%]
tests/test_citations.py::test_source_index_out_of_range_is_ignored PASSED [ 53%]
tests/test_cleaner.py::test_hyphenated_line_break_is_joined PASSED       [ 55%]
tests/test_cleaner.py::test_wrapped_prose_lines_are_joined PASSED        [ 58%]
tests/test_cleaner.py::test_numbers_and_course_codes_survive PASSED      [ 60%]
tests/test_cleaner.py::test_repeated_headers_are_removed PASSED          [ 62%]
tests/test_cleaner.py::test_clean_pages_keeps_page_order PASSED          [ 65%]
tests/test_cleaner.py::test_empty_page_stays_flagged PASSED              [ 67%]
tests/test_document_loader.py::test_accepts_valid_pdf PASSED             [ 69%]
tests/test_document_loader.py::test_rejects_non_pdf PASSED               [ 72%]
tests/test_document_loader.py::test_rejects_missing_file PASSED          [ 74%]
tests/test_document_loader.py::test_rejects_empty_file PASSED            [ 76%]
tests/test_document_loader.py::test_rejects_too_few_pages PASSED         [ 79%]
tests/test_document_loader.py::test_rejects_garbage_pdf PASSED           [ 81%]
tests/test_document_loader.py::test_extracts_one_entry_per_page PASSED   [ 83%]
tests/test_document_loader.py::test_blank_pages_are_reported_not_dropped PASSED [ 86%]
tests/test_vector_store.py::test_add_and_search_returns_closest_chunk PASSED [ 88%]
tests/test_vector_store.py::test_count_mismatch_rejected PASSED          [ 90%]
tests/test_vector_store.py::test_wrong_dimension_rejected PASSED         [ 93%]
tests/test_vector_store.py::test_save_and_load_round_trip PASSED         [ 95%]
tests/test_vector_store.py::test_load_missing_index_raises PASSED        [ 97%]
tests/test_vector_store.py::test_search_on_empty_index_returns_nothing PASSED [100%]

============================== 43 passed in 0.97s ==============================
```

![pytest run](images/pytest_run.png)

The image above is a rendering of the same captured output.

## What these tests do not cover

- The model itself. No test calls Ollama or llama.cpp, so a passing suite does not mean the answers are good; `edgebench/` measures that instead.
- End-to-end accuracy. That is EdgeBench's job, and its numbers are on the two evaluation dashboards.
- Windows and Android. Neither has been run.
