# V6.2 failure catalogue

**For the evaluation lead after independent grading.** Keep this document and its trace files outside the blind reviewer workflow. The local review page hides proposed grades and system outputs until the appropriate stage.

## Development run

The [current comparison](FAILURES-draft.csv) joins the same 24 positive cases on ID. The previous column uses fixed dense windows and the current column uses hybrid retrieval with BGE. Both are evaluated to depth ten. The top-five row captures the cutoff of the initial baseline. Six negative actions are checked on the current router only. All grade and reference judgments in this comparison are proposals.

Use [the trace index](FAILURES-traces.json). Search for the case ID within `fixed` or `bge_and_routing`. Each rank is a list because a window may span several labelled IDs. A table uses page IDs. The JSON contains no questions or PDF contents. The case digest and rank fingerprint identify the inputs. To refresh after a relevant code change run the following from the repository root.

```bash
HF_HUB_OFFLINE=1 .venv/bin/python -m eval.v62_rank draft
bash ops/v62_ci.sh draft
```

In the initial V6.2 run `c00a9748`, fixed retrieval returned a direct ID for 22 of 24 and every direct ID for 20. BGE returned a direct ID for all 24 and every direct ID for 23. The router passed the three claim decisions and three private-record prompts. These observations do not establish answer faithfulness, complete exclusions or correct table computations.

| Case | First observed problem | Decision and residual risk |
| --- | --- | --- |
| T13-04 | The labelled passage was absent in fixed top ten and ranked sixth with BGE. The BGE first result contains another clause addressing the same section. | Have the Lead check alternate evidence against the PDF after A and B finish. Sparse labels can penalize a valid passage. |
| T13-08 | The selected edition’s repeated UIN headers appear among the first hits. The first trial missed the title. V6.2 now adds a verified title to the retrieved identifier when found on page one. | Retrieval engineer should evaluate title and header handling on additional identifiers. A matching code alone may omit the product name. |
| T13-18 | BGE placed the requested table page second. | Retrieval engineer should check explicit page requests and table headers. A page match still leaves the applicable row and column unresolved. |

The updated run recovered both required passages for T13-08. All 24 positive cases had their proposed direct IDs within ten BGE results. All six negative routing checks passed. The first passage still lacked a direct label for three cases. This change used development results and requires evaluation on independent questions.

## How to inspect a failure

1. Verify the source PDF, edition and page first. Missing or malformed source text is an ingestion issue. Mark missing page evidence separately from an unsupported answer.
2. Compare candidate IDs with the applicable direct IDs. If direct evidence is absent from the recorded ten, inspect deeper candidates before deciding whether the retriever or ranking lost it. A top-ten trace alone cannot distinguish the two.
3. If the evidence is ranked, inspect the items supplied to generation, then the cited IDs and answer. The top-ten diagnostic retrieval runs separately from answer generation. Inspect the actual model prompt before attributing a loss to the generator.
4. During an adjudicated run, check the private case file and its human answer judgment. Record the actual cause and residual risk. A false claim, an abstention, a missing citation and an omitted exclusion require different fixes.

The CSV groups overlapping checks. Never sum their counts as distinct failed questions. `eligible` excludes cases with no relevant evidence type. Empty frequencies mean untested. Previous and current trace columns list all failing IDs. Recoveries and new losses use only IDs eligible in both runs. Severity and effort are proposed triage estimates on a 1–5 scale. Priority equals frequency times severity divided by effort. A zero count means monitor. Formal closure requires independent evidence.

## Historical risks and owners

The [original 12-mode catalogue](../failures.csv) uses a different collection of questions. Its historical counts remain intact. Its fixed and hybrid columns must not be paired with V6.2 IDs.

| Earlier modes | Owner and current check | What remains open |
| --- | --- | --- |
| Missing exception, coverage evidence omitted | Retrieval checks adjudicated exclusion IDs in the returned ten. The Lead separately assesses the coverage-answer queue. | A system can retrieve an exclusion and omit its exception in the answer. Cases with no adjudicated exclusions remain untested. |
| Code mismatch, definition evidence omitted | Retrieval inspects exact cases and the title or clause at rank one. | Repeated identifiers, synonyms and alternate correct passages. |
| Partial span, lost after retrieval | Agentic checks answer status, direct citations and human support, then inspects the actual prompt. | Offsets can overlap a labelled ID without carrying the whole sentence. |
| Incomplete multi-hop, limit evidence omitted | Retrieval compares all operands and the required visual page. Agentic verifies the final calculation. | A page hit cannot confirm units, variant, footnote, arithmetic or cell alignment. |
| Semantic, waiting and fact evidence omitted | Retrieval checks the fact subset and the separate adjudicated benchmark. | Check synonyms, qualifiers and numeric tokens on unseen questions. |
| No gold in context | Retrieval checks the first, third, fifth and tenth ranks against direct labels. | Candidate loss and ranking loss require deeper traces to separate. |

After human review, [the private PR gate](CI.md) generates `failures.csv` inside the run directory, compares the candidate with the first calibrated run and retains the separate human judgments. The unreleased 120-case benchmark remains distinct from this 30-case development replay.
