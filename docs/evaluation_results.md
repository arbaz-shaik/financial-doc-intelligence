# Evaluation results: baseline (golden set v1)

System under test: all-MiniLM-L6-v2 embeddings, ChromaDB, 512-character chunks with 50 overlap, LangGraph agent (router, retrieve + LLM rerank, generate, risk flagger), generator `openai/gpt-oss-120b` on Groq. Judge: `qwen/qwen3.8-27b`. Method and metric definitions: [`evaluation/README.md`](../evaluation/README.md).

## Summary

| Metric | Result |
|---|---|
| Retrieval hit@5 (vector search, perfect routing) | **82%** (18/22) |
| Routing accuracy | **57%** (17/30) |
| End-to-end hit@5 (full agent) | **50%** (11/22) |
| Abstention on unanswerable questions | **4/4** |
| Faithfulness (answered questions only) | **0.94** (n=10) |
| Reference coverage (strict lower bound) | **0.27** (n=26) |
| Latency | median 9.6 s, p95 13.4 s |

**Main finding: most failures happen before generation.** Routing is the largest problem. When the generator receives the right route and the right chunks, it answers, stays grounded, and never wrongly abstains.

## 1. Retrieval only

Vector search with each question's expected source as the filter (no router, no reranker, no LLM).

| hit@1 | hit@3 | hit@5 | hit@10 | MRR@10 |
|---|---|---|---|---|
| 50% | 77% | 82% | 86% | 0.63 |

Misses (not in the top 5): q13 (employee count, not in top 10), q14 (dividends, not in top 10), q28 (direct/indirect sales, rank 9), q29 (seasonality, not in top 10).

**Diagnosis of q13.** The top 5 results were filing boilerplate (exhibit list, auditor sign-off, statement headings), not employee-related at all. Testing three phrasings:

| Query | Rank of the expected chunk |
|---|---|
| "How many full-time equivalent employees did Apple report as of September 27, 2025?" | not in top 10 |
| "How many full-time equivalent employees does Apple have?" | not in top 10 |
| "full-time equivalent employees" | 1 |

The embedding of a full question is dominated by common words ("Apple", question phrasing), not the rare key phrase. Keyword search (BM25) weights terms by rarity (IDF) and would rank this chunk highly.

**q14 and q29:** the expected chunks mix two topics (dividends with accounting pronouncements; seasonality after a section on patent licensing), because the chunker splits every 512 characters regardless of section boundaries, which dilutes their embeddings.

## 2. Routing

| Type | Correct |
|---|---|
| sec | 10/18 |
| news | 3/4 |
| general | 1/4 |
| unanswerable | 3/4 |

| Confusion | Questions | Pattern |
|---|---|---|
| sec → news (6) | q03, q06, q07, q09, q12, q26 | Topics that sound like current events (lawsuits, tariffs, AI, regulators) although the 10-K discusses them |
| sec → general (3) | q02, q11, q21 | No explicit filing cue |
| general → sec (3) | q04, q16, q17 | Definitions that mention filing terms |
| news → sec (1) | q25 | A financial figure, but fiscal 2026 is only in the news |

The router classifies by topic keywords rather than by where the answer can be found.

**Not all routing errors cost the same.** `sec → news` misroutes all scored 0 reference coverage (the news filter excludes the 10-K). `sec → general` misroutes still scored 0.80 (q02) and 0.67 (q11), apparently because the general route searches without a source filter. Defaulting to an unfiltered search when uncertain is much safer than guessing a narrow source.

## 3. End to end

End-to-end hit@5 is 50% (11/22), against 82% with perfect routing. Every miss is explained: 7 by routing (q03, q06, q07, q09, q12, q25, q26) and 4 by retrieval (q13, q14, q28, q29).

**Abstention.** All 4 unanswerable questions abstained. 12 of 26 answerable questions also abstained, and every one is explained upstream: the 7 misroutes above, 2 definitions routed to `sec` (q16, q17), and 3 retrieval misses (q13, q28, q29). The generator abstains when the context lacks the answer instead of inventing one, which is the right failure mode for financial questions.

## 4. Failure stages

Each answerable question is assigned to the earliest stage that failed.

| Stage | Count | Questions |
|---|---|---|
| Routing | 12 | q02, q03, q04, q06, q07, q09, q11, q12, q16, q17, q25, q26 |
| Retrieval | 4 | q13, q14, q28, q29 |
| Abstained (with the right chunks) | 0 | |
| Incomplete (answered, coverage < 1) | 8 | q01, q10, q15, q18, q22, q23, q24, q30 |
| OK | 2 | q08, q27 |

## 5. Worst five, one per failure mode

Ranking by score alone is uninformative (14 questions tie at coverage 0), so these were chosen to show the different ways the system fails.

| Question | Failure | Why |
|---|---|---|
| q07 tariffs | Routing (sec → news) | The most common failure: a topic that sounds current, answered in the 10-K |
| q25 fiscal 2026 capex | Routing (news → sec) | Only news covers fiscal 2026; searching the filing cannot find it |
| q13 employee count | Retrieval: query wording | Common words outweigh the rare key phrase |
| q29 seasonality | Retrieval: mixed-topic chunk | The answer sentence sits in a chunk mostly about patent licensing |
| q01 supply chain | Incomplete generation | Right chunks retrieved, but the answer omitted 2 of 4 reference facts (single-source components, semiconductor shortages) |

## 6. Trusting the measurements

**RAGAS's "recall" is not textbook recall.** For q01 it returned 0.0 although the answer quotes a reference fact verbatim. Known-answer tests passed, the judge's per-claim verdicts were correct (2 of 4), and the source of `FactualCorrectness.ascore` showed why: recall is `tp / (tp + fn)` with `tp` counting the answer's claims supported by a deliberately short reference. Reference coverage was rebuilt from the verdict step and validated:

| Test | Expected | Result |
|---|---|---|
| Reference vs itself | 1.0 | 1.0 |
| Answer with the reference appended | 1.0 | 1.0 |
| Unrelated text | 0.0 | 0.0 |
| Real q01 answer (2 of 4 facts) | ~0.5 | 0.5 |

`ContextRecall` with the answer as context scored the q01 answer 1.0 (it judges whole sentences), so it was rejected. Only the realistic test exposed that.

**Judge spot-check.** On three hand-checked answers, the judge agreed once:

| Question | Judge | Human | Agree |
|---|---|---|---|
| q01 | 0.50 | 2 of 4 facts present | yes |
| q23 | 0.00 | core fact present; "Bloomberg" and "CEO" missing | no, too strict |
| q24 | 0.00 | Counterpoint, ~6 million, this year all present; "foldable" not stated | no, too strict |

Removing formatting (markdown bold, citation markers, Unicode hyphens) did not change the verdicts. The judge bundles core facts with peripheral details into one claim and fails the claim if any detail is missing. Reference coverage is therefore a strict lower bound.

**Faithfulness on abstentions is noise.** Abstaining answers scored 1.0 (q13, q16, q26, q28) or 0.0 (q25, q29) for the same kind of text. They are excluded from the faithfulness mean.

**Unscored.** Faithfulness could not be judged for 4 long answers (q04, q08, q14, q18): the judge's reply exceeded the free tier's output limit. Since long answers have more room for unsupported claims, the faithfulness mean may slightly overstate grounding.

## 7. Data observations

- NewsAPI's free tier truncates content to about 200 characters, so news chunks hold headlines and opening sentences only.
- Some news chunks are not about the company (matched by ticker), and some are non-English (Japanese Mac app updates), which the English-only embedding model handles poorly.
- Several 10-K passages appear twice (Risk Factors and MD&A; Business and Notes).
- Some chunks are XBRL tags or flattened financial tables.
- PDF-to-text conversion dropped some spaces ("inthe", "GreaterChina"), and repeated page headers ("Apple Inc. | 2025 Form 10-K | NN") attract filing-style queries.

## 8. Hypotheses for the next iteration

Ordered by expected impact on this baseline:

1. **Router:** define routes by where the answer lives, add examples from the misroutes, and fall back to an unfiltered search when uncertain (targets 12 routing failures).
2. **Hybrid search (BM25 + vectors):** rare key terms (q13).
3. **Strip page headers and footers** during parsing.
4. **Section-aware chunking:** one topic per chunk (q14, q29).
5. **Generation completeness:** prompt the generator to cover every relevant retrieved chunk (q01, q15, q30).
6. **Evaluation:** add explicit `key_facts` to the golden set, so coverage checks must-have facts instead of a judge's decomposition of prose.

---

# Block 6.2: tracked experiments (MLflow)

Every run is logged to MLflow (experiment `findoc-rag-eval`) with its parameters, metrics, git commit, a fingerprint of the question set, and the raw result files as artifacts. One variable changed per experiment, and each adoption decision used a rule fixed **before** the run.

## Summary

| Run | Change | Key result |
|---|---|---|
| **E0** | Baseline: router v1, temperature 0.1, vector retrieval | routing 62% (60-63% over 3 repeats), retrieval hit@5 82%, end-to-end hit@5 55% |
| **E1** | Router prompt v2: route by where the answer lives | answerable routing 81% (77-85%) |
| **E2** | Router prompt v3: disclosed legal/regulatory matters; filing period from settings | answerable routing 95% (92-96%) |
| **E3** | v3 at temperature 0 | answerable routing **96%**, identical across repeats, nothing unstable |
| **E4** | Hybrid retrieval (vector + BM25, Reciprocal Rank Fusion) | hit@1 50% -> **82%**, hit@5 82% -> **91%**, MRR 0.63 -> **0.85** |
| **E5** | v3 + temperature 0 + hybrid, end to end | end-to-end hit@5 55% -> **86%**, false abstention 42% -> **23%** |

## Method

- **Noise first.** Router v1 was run 3 times: 60%, 63%, 63% (and 57% in Block 6.1). An improvement only counted if a candidate's repeats sat entirely above the previous range.
- **Free metrics for iteration, LLM calls for finalists.** Retrieval was compared with the deterministic retrieval check (no LLM); the router with a router-only evaluation (~30 small calls per repeat instead of ~90 for a full run).
- **Holdout written before tuning.** 10 new questions (`evaluation/holdout_set.jsonl`), committed before any prompt change and not run until the final comparison, because all 30 golden questions had already been studied in detail.
- **Reuse only with evidence.** E1 and E2 reuse router-only runs measured earlier, after `git diff -w` showed `router()`, the prompts and the LLM client unchanged except for formatting; today's v1 measurement (60-63%) matched the archived one (60-67%).

## Router (E1-E3)

v1 defined routes by topic ("recent events -> news"), so lawsuits, tariffs and EU investigations went to `news`, whose filter hides the 10-K. v2 routes by where the answer is found; v3 adds that legal and regulatory matters affecting the company are disclosed in filings even when recent, and tells the router which fiscal years the filings cover (`LATEST_FILING_FISCAL_YEAR`). Temperature 0 removed the remaining noise.

Remaining routing errors (all systematic): q07 (asks about the government's tariff action, not explicitly about Apple), and three unanswerable questions whose expected route is debatable. Routing accuracy on answerable questions was chosen as the headline metric before the v2 run, for that reason.

## Retrieval (E4)

Hybrid search rescued q13 (a rare phrase, "full-time equivalent employees", drowned out by common words in the vector embedding) and q28, and lost nothing. q14 and q29 remain: their answers sit in chunks that mix two topics, which neither method can fix (section-aware chunking would).

## End to end (E5)

| Metric | E0 | E5 |
|---|---|---|
| Routing accuracy | 62% | 87% |
| End-to-end hit@5 | 55% | **86%** (19/22) |
| Abstention on unanswerable | 100% | 100% |
| False abstention | 42% | 23% |
| Latency median / p95 | 7.9 s / 14.2 s | 9.4 s / 13.6 s |
| Reference coverage, Claude-graded (blind) | 0.43 | **0.66** |
| Reference coverage, Qwen-judged (paired: the 14 questions graded in both runs) | 0.37 | 0.55 |
| Reference coverage, Claude-graded (same 14 questions) | 0.58 | 0.76 |

Remaining misses: q07 (routing), q14 and q29 (mixed-topic chunks).

## Answer quality: where the gains came from

Coverage was graded blind by Claude (Anthropic) as an additional LLM judge: E0 and E5 answers shuffled per question and labelled A/B, core facts only, key opened after grading (q06 and q11 were recognised from an earlier spot-check, so not fully blind).

| Questions | E0 -> E5 | Cause |
|---|---|---|
| q03 DOJ lawsuit, q26 DMA, q06 Google | 0 -> 1.0, 0 -> 1.0, 0 -> 0.6 | Router v3 (legal/regulatory -> sec) |
| q25 fiscal 2026 capex | 0 -> 1.0 | Router v3 (knows the filing period) |
| q13 employees, q28 direct/indirect sales | 0 -> 1.0, 0 -> 1.0 | Hybrid retrieval |
| q14 dividends and repurchases | 0.2 -> 0 | E0's partial answer contained wrong figures read from flattened tables; E5 abstained, which is safer |

Still 0 in both: q07 (routing), q12 (right chunk, still abstains: generation), q16/q17 (the generator answers only from documents: a design decision), q29 (mixed-topic chunk).

## Trusting the judges

| Question | Metric | Qwen | Manual check | Agree |
|---|---|---|---|---|
| q01 | coverage | 0.50 | 2 of 4 facts | yes |
| q23 | coverage | 0.00 | core fact present | no (too strict) |
| q24 | coverage | 0.00 | all key facts present | no (too strict) |
| q11 | faithfulness | 0.25 | every claim supported | no (too strict) |
| q06 | faithfulness | 0.17 | ~0.67; one real distortion | no (too strict, but flagged a real error) |

On the 14 questions graded by both judges, Qwen measured E0 -> E5 as 0.37 -> 0.55 (+0.18) and Claude as 0.58 -> 0.76 (+0.19): different strictness, the same improvement. The deterministic metrics are the primary evidence; LLM-judged scores are strict lower bounds, useful for finding problems to inspect. On the same E0 answers, Qwen gave 0.29 coverage and Claude 0.43.

**A real faithfulness error found this way (q06):** the answer turned "a reversal on appeal could result in remedies initially proposed by the DOJ" into "the DOJ is seeking remedies". The chunk describing the current court order (0237) was not retrieved, so a retrieval gap became a faithfulness error.

## Holdout (generalisation check)

The 10 holdout questions were written and committed before any tuning, then run once on the baseline (H0) and final (H5) configurations.

| Metric | Holdout: baseline (H0) | Holdout: final (H5) | Golden set: final (E5) |
|---|---|---|---|
| Routing accuracy | 30% | **90%** (answerable: 9/9) | 87% |
| End-to-end hit@5 | 43% | **86%** (6/7) | 86% |
| Retrieval hit@5 (perfect routing) | 57% | 86% | 91% |
| Abstention on unanswerable | 100% | 100% | 100% |
| False abstention | 56% | 33% | 23% |
| Latency median / p95 | 2.3 s / 7.0 s | 3.5 s / 14.1 s | 9.4 s / 13.6 s |

**The gains generalise.** End-to-end hit@5 is 86% on both sets. The baseline misroutes exactly the patterns the holdout was written to test (h01 EU investigation, h02 court ruling, h04 product launches -> news; h03, h05 -> general; definitions h08, h09 -> sec); router v3 routes all nine answerable questions correctly, with principles written without seeing them. Its only misroute is h10, an unanswerable dividend forecast sent to news, which still abstained.

Hybrid retrieval rescued h01 and h05. The remaining miss (h04, rank 9) is a product list in a chunk shared with fiscal-period text: the same mixed-topic failure as q14 and q29. The remaining false abstentions are h04 (retrieval) and the definitions h08 and h09 (the documents-only generator), mirroring q16 and q17.

Caveats: 10 questions and one run per configuration, so this is a consistency check rather than a precise estimate (one question moves end-to-end hit@5 by 14 points). Latency rose on the holdout partly because the baseline abstained on 5 of 9 answerable questions, and abstaining is fast; on the 30-question golden set, p95 was essentially unchanged (14.2 s -> 13.6 s).

## Evaluation hardening

Rate limits exposed several ways a failure could be scored as a result. Each was fixed and tested:

- The router's fallback to `general` on errors recorded crashes as routing decisions; `run_agent` and `router_eval` now treat any error as a failure (retried, never scored).
- `AgentState` had no `error` field, so LangGraph silently dropped every node's error; the field is declared and a test protects it.
- `score_deterministic` refuses runs with failed or missing answers; `grade_ragas` exits non-zero when grading is incomplete, so nothing is logged early; the report marks ungraded questions "not graded", never "ok".

## Constraints

Groq's free tier allows 200,000 generator tokens per day (about 1-2 full runs) and a smaller daily judge allowance (about 16 graded questions), so experiments iterated on free metrics and spent LLM calls on finalists only.

## Findings and next steps

- The generator prompt asks it to "highlight inconsistencies" under "adversarial testing", and it invents some: q24 reports a conflict between "this year" and "2026" in articles published in 2026. Rewrite the prompt.
- q12 abstains despite the right route and chunk in every run: inspect the generation step.
- Decide how `general` questions should be answered (documents only vs labelled general knowledge).
- Section-aware chunking for q14/q29; answers split across short chunks (q06, q30) suggest neighbouring-chunk expansion.
- A soft source filter (fuse routed and unfiltered results) would make a misroute non-fatal; with one answerable misroute left, recorded as not yet needed.
- Golden set v1.1 candidates: q22 has a second relevant article (`78756598`); add explicit key facts per question.
- `date_from` filters after the query, so it can return fewer than `top_k` results.
