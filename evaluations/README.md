# Synthetic evaluation fixtures

These are reproducible experiments, not a production funding feed. All organization/project profiles are fictional. Public funding descriptions are historical snapshots with citations. Closed, unsuitable and unresolved programs are deliberately retained as negative controls. Each run fixes its source date, inputs and five result slots per case.

```sh
# Run the published matcher against the final six new cases.
python evaluations/run.py --case-set cycle7 --output /tmp/bowow-cycle7.json

# Compare the preceding matcher on the identical profiles and corpus.
python evaluations/run.py --case-set cycle7 --pipeline evaluations/reference/cycle6_final --corpus evaluations/cycle7/original-corpus.json --output /tmp/bowow-cycle7-before.json

# Isolate code changes on that identical original corpus.
python evaluations/run.py --case-set cycle7 --corpus evaluations/cycle7/original-corpus.json --output /tmp/bowow-cycle7-code-only.json

# Reproduce the earlier cycle6 original-catalog/original-code arm.
python evaluations/run.py --case-set cycle6 --pipeline evaluations/reference/cycle6_original --corpus evaluations/cycle6/original-corpus.json --output /tmp/bowow-cycle6-original.json
```

Use a writable output path appropriate to your operating system. Each command runs in a fresh process, writes no profiles/database and makes no network or paid-model calls. A source change or new code can produce pairs not yet graded; the replay reports `ungraded` rather than fabricating labels. Good-count precision uses the fixed slot denominator; missing/poor/blocked results are never removed to improve it.

- `cycle6/`: 12 frozen profiles, 90 independently graded unique pairs across historical arms, original/refined corpora and saved outputs.
- `cycle7/`: six fresh profiles, frozen original corpus, final enriched corpus, independent labels and before/after outputs. Source enrichment is reported separately from matching changes.
- `reference/`: historical package snapshots for reproducibility; the maintained implementation is `pipeline/bowow_pipeline`.

Source discovery agents saw the portfolios. The coding agent used prior development cases; the grading agent saw sources/profiles with scores, ranks and arm names omitted. Research summaries could contain fit hypotheses, so grading was not fully hypothesis-blind. Agent judgments can be wrong; source rechecks and corrections are recorded. These small, repeatedly inspected experiments do not establish production accuracy or multilingual generalization.

See [release notes](../docs/evaluation-notes.md) for results and unresolved failures.
