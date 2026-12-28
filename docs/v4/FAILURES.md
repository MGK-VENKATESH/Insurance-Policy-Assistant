# V4 failure register

Messages are synthetic. The sample counts describe these runs only. “Open” identifies work that still needs review. Numbers in parentheses refer to scenarios in [browser results](acceptance.json). Development incidents are preserved separately from held-out scoring.

| ID | Message and prior state | Expected → observed | Cause | Severity and frequency | Correction and status | Regression evidence |
|---|---|---|---|---|---|---|
| F01 | hi, empty | Greet → policy passages | Missing intent gate | High, reproduced once | Social route, corrected | (1), test_regression_chain |
| F02 | what does this ai chat bot for? after hi | Describe app → ask for edition | Accidental candidate scope | High, reproduced once | Profile route, corrected | (3,17) |
| F03 | Independent social and profile set | Skip → unnecessary retrieval | Resolver default | High, V3 126/155 | Explicit decision, V4 0/155 | routing.jsonl |
| F04 | Initial non-policy turns | No active scope → candidates persisted | Unconfirmed selection | High, V3 122/149 | Store candidates separately, V4 0/149 | (17) |
| F05 | Hello PolicyLens, empty | Greeting → ambiguous | Name resembles policy vocabulary | Medium, one test case | Open, collect independent variants before retraining | routing.jsonl |
| F06 | Much appreciated, empty | Gratitude → unrelated redirect | Missing paraphrase | Low, one test case | Open, independent validation required | routing.jsonl |
| F07 | Follow-up after scoped question | Retain insurer → wrong or missing | Incomplete antecedent | High, V3 2/18 | Confirmed-only scope, V4 0/18 | (9), metrics.json |
| F08 | Does Star Health cover unicorn racing? | Insufficient → unrelated racing hit | Single token matched | High, one regression | Require edition vocabulary support for validated coverage. Residual paraphrase risk | test_missing_evidence, first.txt |
| F09 | PED waiting question, no edition | Relevant duration or abstain → grace definition | Incidental mention of waiting | High, one document | Remove grace-only matches, corrected on replay | development.jsonl, test_grace_is_not_waiting |
| F10 | What about exclusions? after Star | Explain restriction → exception only | Exception matched tag | High, one development example | Exclude stand-alone exceptions and headings | (9), after.jsonl |
| F11 | Ambulance charges, HDFC | Applicable limitation → repeated table amounts | Flattened columns tagged as exclusions | High, one development example | Suppress repeated table cells. Visual interpretation open | development.jsonl and after.jsonl |
| F12 | Coverage probes | Grounded summary → unsupported drafts | Small model insufficiently faithful | High, two of five proposals rejected in paired run | Explicit source fallback, open generation quality | quality.log |
| F13 | Star waiting question with model offline | Explicit outage → no generation | Deliberately unreachable test endpoint | High, one forced case | Labelled fallback verified | (20), test_model_outage |
| F14 | General PED, two candidate policies | p99 below two seconds → first policy turn 8.54 s | Retrieval warmup plus sequential inference | High, paired workload | Open. Measure under fixed load and reduce cold cost | measure.log |
| F15 | Q120 and Q125 in same edition | Retrieve expected exclusion → two missed labels | Grace clause includes waiting language. Label applicability uncertain | High, 2/45 draft IDs | Open. Review page 15 and adjudicate with both reviewers | regression.json |
| F16 | Compare Star Health and HDFC ERGO Optima Secure ambulance benefits | Correct issuer → Star named in HDFC column | Both names in query. Entailment pass missed issuer substitution | High, one forced comparison | Reject foreign registry names and UINs. Fallback reproduced | comparison-failure.jsonl, comparison.jsonl, test_comparison_issuer_boundary |
| F17 | Star exclusion follow-up | Retain disclosure requirement → compressed summary | Generation omitted notification qualifier | High, one paired example | Show qualifying exclusion verbatim with generated sentence. Other omissions still possible | (9), fixed.json |
| F18 | What does Star Health insurance cover? | Coverage overview → one narrow example | Single primary evidence window | Medium, one observed | Open. Review benefits across sections before relying on broad answers | after.jsonl |

The acceptance suite also exercises topic switching, unsupported insurer and product selection, clarification continuation, refusal to predict claims and instruction override attempts. These passed the scripted checks. A passing example does not demonstrate universal safety. A source ID check cannot detect all missing exceptions.
