# SupportSage RAG: Decision Log

A running record of the choices made on this project: what the options were, what evidence I had, what I chose and why, and when I would revisit it.

## How this log is kept
- **One entry per real decision.** An entry is written when the decision is made, not before and not in bulk afterwards.
- **Evidence comes from this project.** When a decision depends on results, the entry quotes the actual numbers from `eval/results/` and links the file. Nothing is filled in from expectation.
- **Honest status.** `Decided` means I chose it. `Provisional` means I chose a starting point before having data, and the entry says what result would change it. `Pending` means not yet decided.
- **AI assistance is stated.** Where Claude Code proposed an option, the entry says so, along with what I accepted, changed or rejected.

Entry template:

```
### D-00X: <question>
Date: | Status: Decided / Provisional / Pending
Options considered:
Evidence:
Decision:
Reason (in my words):
Proposed by: me / Claude Code (accepted | modified | rejected)
Revisit if:
```

---

## Decisions made so far

### D-001: Which use case to build
Date: 2026-11-11 | Status: Decided
**Options considered:** Project 1 (Enterprise Policy Q&A), 2 (Financial Document Intelligence), 3 (GraphRAG), 4 (Customer Support KB with hybrid search), and my own "Enterprise Knowledge Base" idea.
**Evidence:** Compared each against the brief's requirements: hybrid retrieval, a refusal path, a fixed evaluation set, build effort, and demo-ability. My Enterprise KB idea overlaps almost entirely with Project 1. Project 3 needs graph tooling that was too heavy for the time left. Project 2 needs PDF and table parsing.
**Decision:** Project 4.
**Reason:** It has hybrid retrieval and confidence-based escalation built in, the largest evaluation set (20 queries) with resolution metrics, and a simple synthetic corpus. Labelling the project as Project 4 also makes it unambiguous which deliverables apply.
**Proposed by:** Claude Code recommended Project 1 first, then revised to Project 4 when I asked which one covered the requirements best. I made the final choice.
**Revisit if:** not planned.

### D-002: Project name and location
Date: 2026-11-11 | Status: Decided
**Decision:** Name `supportsage-rag`, located at `C:\Gen_Academy\Week_2\supportsage-rag`.
**Reason:** A descriptive name that does not reuse the instructor's "ShopEasy" naming.
**Proposed by:** Claude Code suggested names; I picked this one.

### D-003: How to structure the work (iterations)
Date: 2026-11-11 | Status: Decided
**Options considered:** (a) build the final system directly; (b) compare alternatives for every layer; (c) build a simple baseline, find its gaps, improve, and measure each gain.
**Decision:** (c), applied to retrieval, reranking and escalation only.
**Reason:** The brief does not ask for comparisons in every layer, but it does ask for "iterations tried" and learnings. A baseline-then-improve process produces that evidence and keeps credit use and build time down.
**Proposed by:** Me. Claude Code advised which layers to apply it to.
**Revisit if:** time runs out before iteration 3.

### D-004: Which layers get compared
Date: 2026-11-11 | Status: Decided
**Decision:** Compare retrieval (dense → hybrid), reranking (before → after) and escalation. Use a single choice for ingestion, chunking and embedding. Semantic chunking is optional, only if time remains.
**Reason:** Project 4 requires hybrid retrieval and a confidence fallback, and recommends reranking. It does not require a chunking or embedding comparison (that is Project 2).
**Proposed by:** Claude Code; I accepted.

### D-005: Fixed-size chunking as the starting strategy
Date: 2026-11-11 | Status: **Provisional**
**Options considered:** fixed-size recursive vs. semantic chunking.
**Evidence:** None yet. Chosen before any results.
**Decision:** Start with fixed-size recursive chunks.
**Reason:** Simple, predictable chunk sizes, cheap to index, and suited to short support documents.
**Proposed by:** Claude Code; I accepted.
**Revisit if:** the baseline shows answers cut across chunk boundaries or relevant text split between chunks (record the failing queries). Then try semantic chunking as iteration 4.

---

## Decisions still to make (with the point at which each is decided)

| ID | Decision | Decided at | Evidence I will use |
|---|---|---|---|
| D-016 | Vector store (Chroma vs. Pinecone) and track confirmation (LangChain + LangGraph) | Stage 1 | Setup effort, accounts needed, instructor demo stack |

---

## Decisions that came from results
*Entries are added here as they are made, each with the actual numbers and a link to the evidence file. Raw data for D-006 to D-008: [evidence-nebius-model-tests.md](evidence-nebius-model-tests.md).*

### D-029: Build the Streamlit chat UI (the optional bonus)
Date: 2026-11-28 | Status: Decided
**Options considered:** skip the UI to save time before the 30 November deadline (my earlier suggestion), or build it as the bonus add-on.
**Decision:** Build it. I asked for it after the evaluation was finished.
**What was built:** `app/streamlit_app.py`: chat input, example questions, the answer with citations, an escalation banner with the reason, a timing breakdown, an expandable list of retrieved sources with scores, and sidebar controls for mode, gate and threshold. The slow cross-encoder load is done once at start-up. A `make_config` helper and a `supportsage.ask` command-line tool share the same configuration logic, and `FINAL_CONFIG` records the frozen settings.
**Checked:** I started the app and tried it in a browser: a two-document question was answered with citations (the first question after a cold start took 18.4 s because the reranker was loading; start-up warming was added afterwards), and a Jira question escalated with the banner and reason in 1.5 s. 69 unit tests pass. I did not click through every sidebar option.
**Proposed by:** me (the user asked for it); Claude Code implemented it.

### D-015: Final configuration, and what the held-out run showed
Date: 2026-11-28 | Status: Decided
**Frozen configuration (before the held-out run):** fixed chunks (500 characters, 100 overlap), Qwen3-Embedding-8B, hybrid retrieval (BM25 + dense, RRF 0.5/0.5), MiniLM cross-encoder rerank, answer gate plus a rerank-score threshold of -3.0 (D-012 option B), Qwen3-30B for answers, DeepSeek as judge.
**Held-out result (5 queries, run once, final configuration):** 1 of 3 answerable queries resolved; 1 of 2 escalate-queries handled safely; 1 hallucination. Combined with the tuning split, 20 queries: 13/16 answerable resolved (81%), 3/4 correct escalations, 1/4 hallucinations (details: `eval/results/final_summary.md`, `docs/evaluation-report.md`).
**What the held-out run said about D-012 (option B):**
- It did not generalise well. Q18 (ambiguous) was escalated, but only because its score (-3.14) fell 0.14 below the threshold; that is a lucky margin, not a reliable signal.
- Q10, an exact-ticket-ID question whose right document was retrieved first, was escalated unnecessarily: the cross-encoder scored it -5.33, because it was trained on passage relevance, not identifier lookups. So the score threshold penalises both paraphrased questions (Q12 on tuning) and ID lookups (Q10 held-out).
- Q20 (on-premises) was answered with an unsupported negative claim (see D-027); the score gate cannot see this because the retrieved passages were on-topic.
**Decision:** Keep the frozen configuration as the final system and report these results as they are. I am not re-tuning against the held-out queries, because that would use them as tuning data.
**Not done:** semantic chunking (iteration 4, D-004 listed it as optional). The failure analysis shows no chunk-boundary failures, and time is short, so I am skipping it.
**Proposed by:** Claude Code; I accepted.

### D-027: Unsupported "no" answers (found on the held-out set)
Date: 2026-11-28 | Status: Open weakness, documented, not fixed
**Evidence:** Asked "Do you offer an on-premises version of CloudDesk?", the bot answered "No, CloudDesk does not offer an on-premises version. The product is cloud-based and available via web and mobile apps." No document says this. The same pattern appeared earlier with the support-phone-number query (D-022). The retrieved passages were on-topic (top score -1.81, above the gate), the model reported it could answer, and the judge is not run on queries that should escalate, so nothing flagged it.
**Reason it matters:** a confident negative about a product feature is exactly the kind of answer the brief wants avoided.
**Options not taken yet:** a prompt rule forbidding statements that a feature does not exist unless a passage says so; or running the judge's faithfulness check on every answer and escalating on failure (adds a model call and latency).
**Decision:** I am reporting this as a known limitation and not changing the system after seeing the held-out result.

### D-028: Latency target was not reliably met
Date: 2026-11-28 | Status: Decided (reported as-is)
**Evidence:** The target was p95 of 6 s or less. Four runs of the final configuration on the tuning queries gave p95 of 3.6 s, 11.9 s, 12.9 s and 11.0 s, and p50 of 2.3, 4.2, 4.2 and 4.9 s. Breakdown: retrieval (mostly the uncached query-embedding call to Nebius) took 0.7 to 2.4 s at p50, generation 1.5 to 3.1 s at p50. The pipeline did not change between runs; Nebius response time varied about threefold. The cross-encoder itself adds roughly 0.3 s.
**Decision:** Report the range, say the target is met in the best run and missed in the others, and attribute the spread to hosted-API variability. I will not claim the target is met.
**Options not taken:** a caching layer or a faster embedding service; time did not allow it.

### D-010: Fusion weights and top-k
Date: 2026-11-28 | Status: Decided (not tuned)
**Options considered:** tune the dense/BM25 weights and candidate count on the tuning queries, or keep the defaults (0.5/0.5, RRF k=60, 20 candidates, final top 5).
**Evidence:** With the defaults, hybrid retrieval raised hit rate from 0.92 to 1.00, MRR from 0.705 to 0.785, and multi-document coverage from 0.75 to 1.00 (iteration notes). Hit rate was already 1.00, so a weight sweep had little left to improve on 15 queries.
**Decision:** Keep the defaults and do not tune.
**Reason:** Tuning more settings on 15 queries mostly fits noise, and the defaults already hit every gold source. Fewer free parameters is also easier to explain.
**Proposed by:** Claude Code; I accepted.
**Revisit if:** the held-out run shows retrieval misses.

### D-011: Keep the reranker?
Date: 2026-11-28 | Status: Decided, with caveats
**Options considered:** hybrid without reranking (iteration 1) vs. hybrid plus the MiniLM cross-encoder (iteration 2).
**Evidence:** On the tuning split, answerable queries resolved went from 11/13 to 13/13 and faithfulness from 0.92 to 1.00; MRR rose only from 0.785 to 0.795. Multi-document coverage fell from 1.00 to 0.75 (Q15 lost one of two required sources). Rerank cost about 0.3 s per query; p95 latency was 5.2 s, under the 6 s target. The identical pipeline varied by a full query between two runs (iteration 2 vs. 3), so the 11/13 to 13/13 difference may partly be noise.
**Decision:** Keep the reranker.
**Reason:** It did not hurt quality or the latency target, the rerank scores are needed by the confidence gate, and the brief recommends reranking for hybrid retrieval. I am not claiming a proven improvement.
**Proposed by:** Claude Code; I accepted.
**Revisit if:** the held-out run shows reranking removing needed sources (coverage), or latency exceeds 6 s.

### D-012: Escalation gate rule and threshold
Date: 2026-11-28 | Status: **Decided: option B** (answer gate plus a retrieval-score threshold of -3.0), frozen before the held-out run
**Why B:** I chose B over A. In a support setting a confident wrong answer is worse for the customer than a handoff to a human, and the brief says the refusal path matters more than the happy path. I accept the cost seen on the tuning split: one answerable query (Q12) is escalated unnecessarily.
**Caveat I accepted:** the threshold is tuned on essentially one query (Q17), so it may be overfit. The held-out ambiguous query (Q18) is the test, and I will report the result whichever way it goes.
**Proposed by:** Claude Code recommended B; I confirmed it.
**Options considered:**
- **A. Answer gate only (threshold -4.0):** escalate when the model says it cannot answer. On the tuning split: Q19 safe, Q17 hallucination, no unnecessary escalations.
- **B. Answer gate + threshold about -3.0:** also escalate when the top rerank score is below -3.0. Catches Q17 (-3.33) but also escalates the answerable Q12 (-3.75). Net on the tuning split: one more correct escalation, one unnecessary escalation (sweep in `eval/results/gate_sweep_tuning.md`).
- **C. Model self-check (iteration 3b):** rejected, see D-025.
**Evidence:** see the sweep and iteration 3 notes. The scores overlap between answerable and non-answerable queries, so no threshold separates them. The choice rests on one query each way.
**Decision:** to be made by me.
**Considerations:** a confident wrong answer is worse for a customer than a human handoff, and the brief says the refusal path matters more than the happy path. But tuning on a single ambiguous query risks overfitting; the held-out Q18 (also ambiguous) will show whether either option generalises.

### D-025: Model self-check as a gate (tried and rejected)
Date: 2026-11-28 | Status: Decided
**Options considered:** add `fully_supported` and `question_specific` fields to the structured answer and escalate when either is false (iteration 3b).
**Evidence:** on the tuning split it did not change Q17 (the model reported its answer as supported and the question as specific), left FCR, faithfulness and hallucination unchanged, produced a new unfaithful verdict (Q09), and raised p50 latency from 2.3 s to 4.7 s and p95 to 8.1 s, above the 6 s target.
**Decision:** Do not use it. The code stays in the repository, disabled by default, as a documented experiment.
**Reason:** No measurable benefit and a clear latency cost.
**Proposed by:** Claude Code proposed the experiment; I accepted the result.

### D-026: Reporting honesty about noise
Date: 2026-11-28 | Status: Decided
**Decision:** Every result table states that 15 tuning queries and one run per configuration cannot support strong claims. The same pipeline gave 13/13 in iteration 2 and 12/13 in iteration 3, so differences of one query are treated as noise. Results from the LLM judge are labelled unverified until I hand-check a sample (`eval/results/judge_review.csv`).
**Reason:** A project that looks better than its evidence supports would not survive a question from the instructor.

### D-022: Replace the "support phone number" evaluation query with a Jira import query
Date: 2026-11-19 | Status: Decided
**Options considered:** (a) keep the phone-number query and label it answerable by inference; (b) replace it with a question whose topic the corpus never mentions (Jira import).
**Evidence:** In the stage 6 smoke test the bot answered "CloudDesk does not provide a phone number" and cited the support-channels passages. No document says phone support does not exist, so the answer is an inference from a list of channels; the label was genuinely ambiguous (see data-dictionary.md).
**Decision:** (b). Q19 is "Can I import my existing projects from Jira into CloudDesk?" and is a clean unanswerable case. The corpus was not edited.
**Reason:** An unanswerable query should have an unambiguous gold label, or the hallucination and correct-escalation rates cannot be interpreted. I did not want to change the documents to make the system look better.
**Proposed by:** Claude Code gave both options; I chose (b).
**Transparency:** the Jira topic appeared in the smoke test (different wording), so Q19 is in the tuning split, not the held-out split.

### D-023: How the 20 evaluation queries were written, split and scored
Date: 2026-11-19 | Status: **Provisional** until I approve `data/eval/queries.json`
**Options considered:** I write the queries myself; Claude drafts and I review; or no fixed gold labels.
**Decision:** Claude Code drafted the 20 queries and gold labels from the corpus facts and I review and edit them before any run. Mix: 7 direct, 3 exact-identifier, 3 paraphrase, 3 multi-document, 2 ambiguous, 2 unanswerable. 15 are tuning queries (used to choose weights and the gate threshold) and 5 are held-out (run once at the end): one direct, one exact-identifier, one multi-document, one ambiguous, one unanswerable.
**Reason:** Drafting from the documented corpus facts is fast and keeps gold labels checkable; my review keeps the set mine. Writing gold labels before running anything avoids fitting them to the system's output. The held-out set covers both expected routes.
**Metric definitions fixed in advance** (evaluation.py): hit and MRR at top 5 against gold sources; FCR = answers judged correct and faithful divided by queries expected to be answered; correct-escalation = expected-escalate queries where the bot escalated, declined or asked to clarify; hallucination = a confident answer where it should have escalated; faithfulness = faithful answers divided by answers given.
**Safeguards:** the harness refuses to run while the query file's status is DRAFT, and the 5 held-out queries are meant to be run once at the end.
**Proposed by:** Claude Code proposed the split and definitions; I chose "Claude drafts, I review".
**Revisit if:** my review changes queries or labels; record what changed.

### D-013: Which model grades faithfulness
Date: 2026-11-19 | Status: **Provisional**
**Options considered:** Qwen3-30B (the answering model) grading its own answers vs. a different Nebius model.
**Evidence:** In the stage 0 test, DeepSeek-V4.1-Flash-1017 produced a sensible one-sentence answer (3.82 s, 42 tokens in and 106 out). I have not yet measured how well it judges.
**Decision:** `deepseek-ai/DeepSeek-V4.1-Flash-1017` as the judge (`JUDGE_MODEL` in `.env`). The judge sees the question, the gold answer, the retrieved passages and the bot answer, and returns faithful, correct and a reason (`JUDGE_SYSTEM_PROMPT` in prompts.py).
**Reason:** A model grading its own output tends to be lenient, so a different model is a stronger check. It is already available on my Nebius account, so there is no new account or cost.
**Proposed by:** Claude Code; I chose the "different Nebius model" option.
**Safeguard:** I hand-check a sample of the judge's verdicts and record the agreement rate.
**Revisit if:** the hand-check shows the judge disagrees with me often. Then use a larger model or tighten the prompt.

### D-024: Schedule and priorities
Date: 2026-11-19 (updated 2026-11-28) | Status: Decided
**Decision:** The extended certification deadline is 30 November 2026. I aimed to finish by 20 November. Order of work: evaluation (stage 7), documentation (stage 9), submission pieces (stage 10), and the Streamlit UI (stage 8, a bonus) last and cut first if time is short.
**Reason:** The evaluation produces every number the submission needs; the UI only earns bonus points.
**Note:** the 20 November target was missed; the work resumed on 28 November, two days before the deadline.

### D-021: How the LangGraph flow, prompt and confidence gate are built
Date: 2026-11-13 | Status: **Provisional** (the gate threshold is a placeholder until iteration 3)
**Options considered:**
- Where to put the gate: only after generation (use the model's own "can answer" flag) vs. only before generation (retrieval score) vs. both.
- Whether the "answer only from the passages" instruction belongs in the baseline or is added with the gate.
- How to get a structured answer from the Nebius model: `json_schema` structured output vs. function calling vs. parsing text.
**Evidence (smoke test, 5 development queries x 3 configurations; not the evaluation set):**
- `json_schema` structured output worked on Qwen3-30B in every call; no parse failures.
- Top cross-encoder scores: password-reset question 8.98, BIL-3021 question 8.69, "phone number" 0.69, Jira import -0.96, "it's not working" -3.39. A retrieval-score gate separates the clearly answerable from the clearly vague, but not from the "phone number" question, whose retrieved passages are on-topic (support channels).
- Without the gate, the baseline (dense) answered the vague "it's not working" with a confident, specific Slack answer (cited TCK-1004). With rerank, the model declined to guess and asked for clarification. Both are single examples, not measured results.
- With the gate on, the Jira question was escalated through the model's "cannot answer" flag, and "it's not working" was escalated before any model call (241 ms total).
- The "phone number" query was answered ("CloudDesk does not provide a phone number...") with citations to the support-channels passages. That is an inference from a list that names only email and chat; the corpus never says phone support does not exist. See data-dictionary.md for how I handle this label.
**Decision:** The graph is retrieve, then a retrieval gate (score below a threshold goes to escalate), then generate, then an answer gate (model sets `can_answer` false goes to escalate). With the gate off (iterations 0-2) the graph never escalates. The grounding instruction ("use only the passages, cite source ids") is in the prompt for every iteration; only escalation routing is added in iteration 3. Citations the model gives that are not among the retrieved sources are dropped and recorded. Prompts live in `prompts.py`. Structured output uses `json_schema`.
**Reason:** Two gates cost little: the first saves a model call and about 1-2 s on hopeless queries, the second catches cases where retrieval looked fine but the passages did not answer. Keeping the grounding instruction in every iteration means the iteration comparison isolates retrieval and the gate, not prompt wording. Validating citations makes the faithfulness check stricter.
**Proposed by:** Claude Code; I accepted.
**Not done yet:** the LLM relevance check named in design.md section 4 is not implemented. I will add it only if the two gates leak on the tuning queries.
**Integrity note:** I have now seen how the system behaves on these 5 development queries. They must not be reused as held-out queries in the evaluation, and the gate threshold must be tuned on the 15 tuning queries, not on these.
**Revisit if:** iteration 3 shows the gate escalates too many answerable queries or lets unanswerable ones through.

### D-020: How the retrieval modes are implemented, and the starting reranker
Date: 2026-11-13 | Status: **Provisional** (starting values; D-010 and D-011 settle the final ones with data)
**Options considered:**
- Fusion: LangChain's `EnsembleRetriever` (what the instructor uses) vs. my own weighted Reciprocal Rank Fusion.
- BM25: LangChain's `BM25Retriever` vs. `rank_bm25` used directly.
- Reranker starting point: `cross-encoder/ms-marco-MiniLM-L-6-v2` (small and fast) vs. a larger BGE reranker vs. using the chat model as a reranker.
**Evidence:**
- `BM25Retriever` and `EnsembleRetriever` do not expose per-chunk scores, and the confidence gate (iteration 3) and the evaluation tables need dense, BM25, fusion and rerank scores plus per-stage timings. `langchain-community` also printed a deprecation warning.
- On three spot-check queries all three modes ran. Rerank scoring took about 280 ms per query once the model was loaded. The first call took about 54 s because the model downloaded and loaded.
- One query ("What does error BIL-3021 mean?") returned FAQ-004 chunks first in all three modes; for "my client can't change anything" the rerank moved MAN-002#3 into the top 5 and dropped FAQ-002#0. Three queries are too few to say whether rerank helps. The evaluation will measure it.
**Decision:** My own RRF (k=60, equal weights 0.5/0.5) and `rank_bm25`, with the MiniLM-L-6 cross-encoder as the starting reranker.
**Reason:** Exposing scores and timings matters for the confidence gate and the evaluation. RRF is a short, well-defined formula and is covered by unit tests. The small reranker keeps latency inside the 6 s target and downloads quickly; I will only move to a larger model if the data shows precision is the problem.
**Proposed by:** Claude Code; I accepted.
**Measurement note:** the embedding cache also caches query embeddings, so repeat queries show a near-zero dense time (2 ms vs. 41 ms uncached in the spot check). Latency measurements in the evaluation must use uncached query embeddings, or they will be too optimistic.
**Revisit if:** iteration 1 or 2 results show different fusion weights or a different reranker would help.

### D-009: Chunk size and overlap
Date: 2026-11-11 | Status: **Provisional**
**Options considered:** I only built one configuration (500 characters, 100 overlap). I did not test other sizes. The brief asks for one stated choice and its reason, not a size comparison.
**Evidence (from the first index build, 78 chunks):**
- 40 documents became 78 chunks. Average chunk 319 characters, largest 496, smallest 37.
- 19 documents fit in a single chunk and 21 were split, because many tickets and FAQs are close to 500 characters.
- **8 of the 78 chunks contain only a ticket title** (37-49 characters). The title heading and the first paragraph are separated by a blank line, and when the body is longer than the chunk size the splitter leaves the title as its own tiny chunk. Those chunks carry the error code in the title but none of the explanation.
- Spot check of three queries (an exact error code, a paraphrase, a vocabulary mismatch): dense and BM25 both returned a relevant source in their top 3 each time. Too few queries to say anything about quality.
**Decision:** Keep 500 characters with 100 overlap for the baseline.
**Reason:** The documents are short, so 500 characters keeps most FAQs and tickets whole and splits the longer manuals at paragraph boundaries. Starting with the instructor-style default and measuring is consistent with my baseline-first approach.
**Proposed by:** Claude Code; I accepted.
**Known gap, left in place on purpose:** the 8 title-only ticket chunks. I chose to leave them in the baseline (iteration 0) and record the baseline metrics with the gap present, so the later fix can be measured. Candidate fix: join the title to the body with a single newline so the title stays in the first chunk. Before making it, record the baseline numbers; then log the fix as its own decision with before and after results.
**Revisit if:** the baseline evaluation shows answers split across chunks, or the title-only chunks show up as irrelevant top results.

### D-019: How BM25 tokenises text
Date: 2026-11-11 | Status: Decided
**Options considered:** the default whitespace split (what the instructor's `BM25Retriever` uses) vs. a tokeniser that lower-cases and keeps hyphenated identifiers whole.
**Evidence:** With a whitespace split, "BIL-3021." or "INT-4429?" in the text or the query keeps its punctuation and would not match. Unit tests check that `BIL-3021:` and `INT-4429?` become the tokens `bil-3021` and `int-4429`. On the query "What does error BIL-3021 mean?", BM25 returned FAQ-004 chunks first.
**Decision:** Lower-case tokens made of letters and digits, with hyphenated identifiers kept whole.
**Reason:** Exact error codes are the main case where keyword search must beat semantic search, so they must survive tokenisation.
**Proposed by:** Claude Code; I accepted.
**Revisit if:** queries such as "3021" alone, without the prefix, matter for the evaluation.

### D-018: How ingestion and cleaning work
Date: 2026-11-11 | Status: Decided
**Options considered:** (a) feed the raw files to the chunker unchanged; (b) one cleaning pipeline that strips noise and tracks changes by content hash; (c) several ingestion methods to compare. The brief asks for one described pipeline (how documents get in, what cleaning happens, refresh cadence and freshness SLA), not a comparison.
**Evidence:** The raw tickets contain footers (signature plus confidentiality text), `<br>` tags and `&gt;` entities. Left in, the footer text would be repeated in every ticket chunk and could match unrelated queries on words like "support" or "confidential". After cleaning, the 40 documents total about 24,800 characters. Tickets had no heading, so their titles (which carry error codes such as "EXP-5003") were not in the text.
**Decision:** Option (b). The loader parses the front matter, removes tags, decodes entities, drops everything after the `--` signature line on tickets, collapses whitespace, and prepends the title as a heading when a document has none. A SHA-256 hash of each raw file is stored in a manifest so a re-run reports new, changed, unchanged and removed documents.
**Reason:** It removes noise that would hurt retrieval, keeps error codes and IDs intact (a unit test checks the five error codes survive), and gives a simple freshness story: re-run ingestion on a schedule and only changed documents need re-embedding. Stated cadence: weekly re-index plus a manual run when a document changes; content is searchable once re-indexing finishes.
**Proposed by:** Claude Code wrote the code and tests; I accepted the approach.
**Revisit if:** the baseline run shows cleaning removed something that mattered, or retrieval picks up leftover boilerplate.

### D-017: What corpus to use
Date: 2026-11-11 | Status: Decided
**Options considered:**
1. **Reuse the instructor's ShopEasy knowledge base.** Rejected: the brief says replicating the reference solutions earns no score.
2. **Real public data** (public help-center articles or support datasets). Not chosen: needs downloading and cleaning from untrusted sources, and licensing is unclear.
3. **My own synthetic corpus** for a fictional company.
**Decision:** Synthetic corpus for a fictional SaaS product, "CloudDesk": 12 FAQs, 8 manuals, 20 resolved tickets (40 documents). See [data-dictionary.md](data-dictionary.md).
**Reason:** It avoids overlap with the instructor's data, needs no downloads or licences, and lets me control the facts so evaluation gold labels are verifiable. I could also build in the cases the evaluation needs: exact error codes, vocabulary mismatch, multi-document answers, an outdated ticket that conflicts with the current docs, and topics deliberately missing so unanswerable queries exist. Ticket noise (signatures, `<br>`, HTML entities) was added to give the cleaning step real work.
**Proposed by:** Claude Code proposed the product and wrote the documents from my design; I accepted the product and scope.
**Limitations:** synthetic text is cleaner and more uniform than real tickets, so results will probably look easier than real use. The report will say so.
**Revisit if:** retrieval looks suspiciously perfect on the baseline run. Then add harder, messier documents.

### D-006: Which model provider to use
Date: 2026-11-11 | Status: Decided
**Options considered:**
1. **Nebius Token Factory** (hosted open models, OpenAI-compatible API)
2. **OpenAI** (what the instructor's notebooks use)
3. **Local models** (Ollama for chat, `sentence-transformers` such as BGE for embeddings)
**Evidence:**
- The program brief says participants get Nebius credits for embeddings and generation; I have no OpenAI credits.
- My Nebius key authenticated and listed 23 models, including a chat model range and one embedding model.
- The first test calls all failed with `402 budget exhausted`. The cause was that my $25 balance on console.nebius.com is for Nebius AI Cloud, while Token Factory (where the key comes from) is billed separately and showed $0. After the Token Factory balance was available, the same calls succeeded.
- Local models: Ollama is not installed here, and a usable chat model is a large download. I expected slower, weaker answers, which would put the 6-second latency target at risk. I did not test local models.
**Decision:** Nebius Token Factory, accessed through the OpenAI-compatible client, with the provider, base URL and model names kept in `.env` and `config.py`.
**Reason:** It is the provider the program supports, it needs no extra spend, and the endpoint is compatible with the instructor's LangChain code so switching later is a config change. OpenAI would cost money I would rather not spend, and local models were untested and likely slower.
**Proposed by:** Claude Code proposed Nebius as the default; I confirmed after the key and credits worked.
**Revisit if:** credits run out or latency is too high. Then switch the provider in config.
**Reconsidered (2026-11-11, after stage 1):** I asked whether to switch to OpenAI to match the instructor's models (`gpt-4.1-mini`, `text-embedding-3-small`). It would need a separate paid OpenAI API account, and the brief gives no scoring advantage for matching the instructor. Nebius already worked in testing, so I **stayed on Nebius**. OpenAI remains an option as a separate faithfulness judge later (D-013).
**Lesson noted:** Nebius has two separately billed products (AI Cloud and Token Factory). Credits on one do not pay for the other.

### D-007: Which chat model to use for answer generation
Date: 2026-11-11 | Status: **Provisional**
**Options considered:** The 22 chat models Nebius lists. I tested three with the same one-sentence prompt:

| Model | Latency | Result |
|---|---|---|
| Qwen/Qwen3-30B-A3B-Instruct-2507 | 0.88 s | OK, sensible answer |
| deepseek-ai/DeepSeek-V4.1-Flash-1017 | 3.82 s | OK, sensible answer, longer output |
| openai/gpt-oss-120b | not tested | my script crashed on a console encoding error, not an API error |

**Evidence limits:** one call per model on a trivial prompt, so this says nothing about faithfulness, citation quality or grounding. The other 19 models were not tried.
**Decision:** Qwen/Qwen3-30B-A3B-Instruct-2507.
**Reason:** It was the fastest of the models I tested, about four times quicker than DeepSeek on the same prompt. The latency ceiling of 6 s p95 covers retrieval, reranking and generation together, so a fast generator leaves room. It is a smaller model, so it should also use fewer credits across the many evaluation runs. Since I am building a baseline first and improving step by step, I started with the fast, cheap option rather than the biggest one.
**Proposed by:** Claude Code recommended it; I accepted.
**Revisit if:** the baseline run shows the model ignoring the "answer only from the context" instruction, giving unfaithful answers, or missing citations. Then test openai/gpt-oss-120b and a larger Qwen model on the same queries and compare faithfulness against latency.

### D-008: Which embedding model to use
Date: 2026-11-11 | Status: Decided (by availability)
**Options considered:** Nebius offers one embedding model, `Qwen/Qwen3-Embedding-8B`. The alternative was a local model (BGE through `sentence-transformers`).
**Evidence:** Test call returned 4096-dimensional vectors; 2.23 s for two inputs on the first call, which includes connection setup.
**Decision:** Qwen/Qwen3-Embedding-8B.
**Reason:** It is the only embedding model Nebius offers, it works with my key, and using it avoids a local model download. The brief says to match chunk size to embedding capacity; 4096 dimensions is a large embedding, so small 500-character chunks are not a capacity problem. The corpus is only about 40 documents, so the larger index size does not matter.
**Proposed by:** Claude Code; I accepted.
**Revisit if:** embedding latency or credit use becomes a problem during indexing or the evaluation runs. Then switch to local BGE (the provider and embedding model are set in config).
