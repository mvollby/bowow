# Experimental matching and evaluation release — December 12, 2026

This release publishes the accumulated project-aware matching work and a final broader-remit refinement. It is a research prototype, not a production-ready grant advisor or a trained model. All evaluation organizations/projects are fictional; funding records cite historical public sources. No applications were submitted and no real nonprofit documents were analyzed.

## Shipped implementation

- Backward-compatible SQLite storage and API validation for separate project/applicant context. Countries of applicant domicile, project delivery and beneficiaries are distinct.
- Source-backed amount, location, applicant, delivery-date and cost requirements with passed/failed/unknown outcomes. Missing or incomparable facts remain unknown; one-year income is not treated as a three-year average.
- Specialist-purpose checks and source-backed AND/OR activity/output/scale clauses. Missing free-text labels do not prove legal ineligibility. Purpose uncertainty is separate from legal-gate uncertainty and preserves descriptive similarity evidence.
- Conservative directional topic links, such as digital inclusion within education and food security within basic needs. Partial credit is inside the existing lexical scoring formula; there is no blanket score uplift. Broad education alone is not credited as research compatibility when the project describes no research.
- Additional API evidence/status fields: potential match, needs verification, low fit, ineligible; purpose status/reasons/evidence and counts. These fields do not certify eligibility. The current frontend does not yet display every field.
- Offline reproducible fixtures, historical code references, independently assigned labels, correction notes and regression tests. Runtime databases, uploads, credentials and generated runtime exports are excluded.

The website files remain the existing frontend. This commit does not deploy the hosted website, add account handling, implement document understanding or schedule ingestion.

## Earlier fresh-case round: cycle 6

Twelve profiles were fixed before source discovery. Each arm retained all five result slots per profile, including poor and blocked results. Ninety unique pairs were independently graded across the experiments; that is not 240 independent experiments.

| Arm | Good / 60 slots | Conditional | Poor | Blocked | Projects with a good lead | Projects with two good leads |
|---|---:|---:|---:|---:|---:|---:|
| Original catalog and original matcher | 7 (11.7%) | 5 | 22 | 26 | 7/12 | 0/12 |
| Expanded sources, original matcher | 10 (16.7%) | 9 | 18 | 23 | 8/12 | 2/12 |
| Same expanded sources, refined matcher | 10 (16.7%) | 9 | 18 | 23 | 8/12 | 2/12 |
| Source restrictions and purpose evidence added | 10 (16.7%) | 9 | 20 | 21 | 8/12 | 2/12 |

The gain in **good-count coverage came from source discovery**, not an independently demonstrated ranking-code improvement. In the last arm, two blocked results became two poor results relative to the expanded-source arm. Most recommendations remained unsuitable or unresolved. Snapshot date: December 11, 2026. A preceding cycle's 11.25% involved different profiles and should not be plotted as the same cohort.

Two intermediate purpose-handling approaches regressed: missing structured outcomes initially erased prior low-fit evidence or were counted again as legal-gate uncertainty. The retained implementation separates these concerns. The corpus expanded from 243 to 258 records, including closed/negative controls; these are not 258 open grants.

## Final push: cycle 7

Six additional profiles were fixed before research, with three development and three reserved cases. Nine source programs were added to a frozen 267-record corpus. The old and refined matchers first used exactly the same profiles, source snapshot and fixed date (December 12, 2026). A separate enrichment arm changed two existing source records without adding programs: Wendt's explicitly broad charitable remit and NED's exclusion of U.S. project delivery (not U.S. applicant domicile).

Forty-one unique pairs were independently graded, including source-discovery leads outside the initial top five. Thirty-six unique pairs appeared in at least one of the final three displayed rankings; four additional discovery leads and one intermediate-ranking pair complete the 41-pair grading union. Counts below are from the fixed 30 displayed slots per arm, not from the full grading union.

| Arm | Good / 30 slots | Conditional | Poor | Blocked | Projects with a good lead | Good lead ranked first |
|---|---:|---:|---:|---:|---:|---:|
| Previous matcher, same original corpus | 1 (3.3%) | 4 | 13 | 12 | 1/6 | 0/6 |
| Final topic refinement, same original corpus | 1 (3.3%) | 5 | 12 | 12 | 1/6 | 1/6 |
| Topic refinement plus explicit source enrichment | 2 (6.7%) | 5 | 12 | 11 | 2/6 | 1/6 |

The Hamilton food-rescue lead moved from fourth to first through the code refinement. The Buffalo foundation reached third through source enrichment. **Code alone did not increase the good-count numerator.** The reserved three cases had zero good results in every arm. This round does not demonstrate broad generalization; the overall quality remains low. Its percentages are not directly comparable to cycle 6 because the cases differ.

An initial Chile conservation grade was corrected before publication: the funder's broad Latin America wording does not override its FAQ's income-country restriction. Chile's high-income classification makes the project blocked. The final numbers use the corrected labels. See the saved correction audit; independent-agent grading is fallible, not ground truth.

## Fixed-pair diagnostic: better recall with a false-positive trade-off

On the same 90 previously labeled cycle 6 pairs and the same source corpus:

| Diagnostic | Previous | Final topic refinement |
|---|---:|---:|
| Good leads incorrectly marked off-topic | 5/10 | 1/10 |
| Poor leads marked off-topic | 23/28 | 20/28 |
| Mean good-lead score | 3.47/10 | 5.18/10 |
| Mean poor-lead score | 1.90/10 | 2.46/10 |

Four good leads gained topical recognition, but three additional poor leads also escaped the off-topic flag. This is a trade-off, not calibrated accuracy. Development-case regression checks did not expose all the negative changes seen across the full labeled cohort. Ratings remain heuristic comparisons, never award probabilities. A legally blocked opportunity may have a topical match, and unknown restrictions may still be absent from its record.

## Evaluation method and limitations

- Profiles were never rewritten to fit a funder. The code-refinement agent used earlier development examples, not the fresh case profiles or their grades. Source researchers knew each portfolio; reserved cases protect against some code tuning, not source-selection bias.
- Grader inputs omitted scores, ranks and arm names. Summaries could contain finder fit hypotheses, so judging was not fully hypothesis-blind. One independent grading agent handled successive rounds and source rechecks; multiple independent human reviews have not been performed.
- These are small, repeatedly inspected cohorts. Formal statistical significance, unbiased recall and production accuracy are not established. Counts do not improve by suppressing unsuccessful result slots. There was no broad language-translation or country-generalization test.
- An accessible application/LOI route is distinct from invitation-only access or a future round. Full request amounts and frozen delivery dates are used; no hypothetical smaller subrequest is invented.
- Typical grant ranges and competitive preferences are not mandatory caps. No currency conversion is assumed. Some records store alternative-currency limits and monthly intake calendars only as provenance; specialized comparators remain unimplemented.
- A URL and excerpt in a manually curated requirement are evidence pointers, not source authentication. Requirements missing from the catalog can still yield false eligibility impressions. FAQ clauses, institutional subclasses, mandatory preliminary deadlines and country-income criteria require better extraction and review.
- The static fallback uses older frontend ranking logic. The new backend cannot run on static GitHub Pages/Sites hosting. Publishing this repository does not change a hosted deployment or install a refreshed runtime grant database.

## Data handling and next priorities

The local API persists submitted profile text and structured fields in SQLite. Browser-selected files are not uploaded, parsed or used to infer facts. This is not a zero-storage production service. No public-user authentication, account isolation or retention policy is implemented.

Highest-value next work: source-completeness checks across current guidelines and FAQs; explicit institutional/recipient restrictions and application windows; better project-activity/output comparison without broad-topic false positives; focused intake questions for local operating history, governance, audit budgets and funding-needed dates. Revalidate fresh cases and source dates before relying on any public recommendation.

## Reproduction and validation

Use [evaluations/README.md](../evaluations/README.md) to replay the frozen snapshots offline with maintained or historical code. Labels describe the saved full profiles and source dates, not future funder terms. The commit's full local test result and fixture verification are recorded in `evaluations/verification.json`; GitHub Actions runs the existing Linux/Windows test matrix. A local pass is not a claim that remote CI has already passed.
