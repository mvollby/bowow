# BOWOW ingestion pipeline

[![tests](https://github.com/mvollby/bowow/actions/workflows/tests.yml/badge.svg)](https://github.com/mvollby/bowow/actions/workflows/tests.yml)

Proves the corpus architecture from the project plan against two real sources
with deliberately different shapes: a JSON API and a 2.46 GB CSV. Python 3.11+,
SQLite for storage. The core runs on the standard library alone; the `anthropic`
SDK is optional and only needed for Claude-backed eligibility extraction.

```bash
cd pipeline
python -m bowow_pipeline ingest grants_gov     --limit 20 --keyword education
python -m bowow_pipeline ingest canada_gc      --limit 4000     # award history
python -m bowow_pipeline ingest canada_programs --limit 600 --max-rows 0
python -m bowow_pipeline stats
python -m bowow_pipeline changes
python -m bowow_pipeline profiles load         # synthetic test organizations
python -m bowow_pipeline match ca-literacy-mid
python -m bowow_pipeline precedent "Carleton"
python -m bowow_pipeline export
python -m pytest tests/ -q
```

Data lands in `pipeline/data/` and is gitignored.

## Eligibility extraction

The structured applicant-type field is mostly empty (finding 1 below), so the
real rule has to be read out of prose. That is what `extract.py` does.

```bash
pip install anthropic            # optional; without it the rule backend is used

python -m bowow_pipeline check                    # verify setup, no API call
python -m bowow_pipeline check --live             # one real call on a sample
python -m bowow_pipeline extract --dry-run        # print the request, call nothing
python -m bowow_pipeline extract --limit 25       # backfill stored records
python -m bowow_pipeline ingest grants_gov --limit 20 --extract
python -m bowow_pipeline extract --backend rules  # force the offline fallback
```

Backends: `auto` (default) uses Claude when a credential is present and the
rule extractor otherwise, so the pipeline never hard-fails on a missing key.
`--backend claude` and `--backend rules` force the choice.

The credential comes from the environment (`ANTHROPIC_API_KEY`, or an
`ant auth login` profile); it is never read from a file in this repo and never
passed on a command line. `check` reports only whether a credential is present
and how long it is, never its value, so its output is safe to paste into an
issue. Create a key at <https://console.anthropic.com/settings/keys>, then on
Windows set it without putting it in shell history:

```powershell
[Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", (Read-Host "Paste key"), "User")
```

Open a new terminal afterwards, then run `check` to confirm.

**Evidence is verified, not trusted.** Every extracted field must come with
verbatim quotes from the source text, and each is checked against that text
before the field is stored. A field citing any span that cannot be found is
discarded and reported as a dropped claim, with the offending span printed so
the threshold can be judged from evidence rather than from a count.
Confidence is the share of asserted fields that survived this check, not the
model's own estimate of itself. Eligibility is precisely the field where a
confident wrong answer costs a nonprofit a week of work, so the guard is
worth its cost.

**List fields cite several spans** (prompt `v2`). A first live run over 69
records dropped 15 claims, and 12 of them were `applicant_types`. The cause
was structural rather than a model failure: eligible applicants are usually
enumerated across bullets, no single contiguous span covers them, the model
stitched one together, and a correct answer was thrown away as a fabrication.
`applicant_types_evidence` is now a list. The guarantee is unchanged, because
every span must still verify and one invented span discards the whole field.

Re-run only the records a grounding change could affect, rather than paying
again for everything below the threshold:

```bash
python -m bowow_pipeline extract --requeue-rejected
```

**Three-state, never boolean.** "No match required" and "the document does not
say" are different answers, and collapsing them to `False` invents a fact. The
schema uses `yes` / `no` / `unstated`, and `unstated` maps to `None`.

**Extraction fills gaps only.** A value the source API stated explicitly is
better evidence than anything inferred from prose and is never overwritten.
`["Other"]` is treated as an empty slot, because that is what Grants.gov code
25 actually means.

**Cost control.** Only records below 0.7 confidence with at least 40 characters
of eligibility text are sent. Results are cached on disk by a hash of the text,
model and prompt version, so re-ingesting unchanged records costs nothing, and
changing the prompt invalidates correctly. The model is `claude-opus-5-5` at
`low` effort with a small `max_tokens`, since the response is a small JSON
object; `--model` overrides it (`claude-haiku-5-5` is the obvious choice if a
full-corpus run gets expensive). Token usage is reported per run.

Not yet done: the system prompt is shorter than the minimum cacheable prefix,
so prompt caching would not currently fire and has deliberately been left out
rather than added as decoration. Worth revisiting if the prompt grows.

## What it proves

| Claim from the plan | How it is demonstrated |
|---|---|
| One adapter interface fits any source shape | `adapters/grants_gov.py` (paged JSON API, two calls per record) and `adapters/canada_gc.py` (streamed CSV) differ only inside `fetch` and `parse` |
| Snapshot before parsing | `rawstore.py` writes content-addressed gzip envelopes; a parser fix never needs a refetch |
| Ingest is idempotent | Second run of the same query reports `unchanged=N`, `inserted=0` |
| Changes are caught at field level | `opportunity_change` rows name the field, old value and new value |
| Never load the big file | A 150-row sample from a 2.46 GB CSV completes in about 2 seconds by closing the stream early |

## Architecture

```
adapters/     fetch() -> raw payloads, parse() -> Opportunity | Award
rawstore.py   immutable content-addressed snapshots (sha256, gzip)
models.py     normalized schema, controlled vocabularies, field parsers
store.py      SQLite upsert, dedupe keys, field-level change log
ingest.py     fetch -> snapshot -> parse -> upsert -> run record
cli.py        ingest / stats / changes / precedent / export
```

Two record kinds move through the same pipeline. An **Opportunity** is an open
call someone can apply to. An **Award** is a grant already made, which nobody
can apply to; it exists to answer "who does this funder actually fund, and at
what size", the precedent signal behind a believable match score.

## Front end

`export` writes `../data/opportunities.json`, which the static site fetches.
With the server running, regenerate and reload:

```bash
python -m bowow_pipeline export
```

`results.js` no longer carries a hardcoded grant list. The change that matters
is that a filter now resolves three ways rather than two: match, miss, or the
source never said. The prototype only had match and miss, so an unknown
silently counted as a match and the card asserted something nobody had
checked. Unknowns are now counted separately in the header, listed on the card
under "Could not verify", and ranked below records that could be verified.

Scores are banded so the number cannot contradict the ordering: 7.0 to 9.2 for
fully verified, 4.0 to 6.9 when something could not be checked, 1.0 to 3.9 when
a filter is missed. The first version used one blended scale and produced a
verified 5.5 sorted above an unverified 5.7, which looks broken even though
the order was right. The score measures filter match only. It is not a
judgement of the grant, and extraction confidence sits beside it as a badge
rather than being blended in.

## Canadian programmes

Canada publishes no equivalent of the Grants.gov opportunity API. It does
publish every grant already made, and each row names the programme that funded
it, so `canada_programs` aggregates award history into a catalogue of real
programmes with real departments and real award sizes.

Two distinctions have to survive into the UI, and tests hold them there:

- **These are not open calls.** No deadline, and `route` says "Program (no
  posted call)". They land in the "could not verify" band rather than being
  presented as something to apply to this week.
- **Applicant types record who has been funded, not who is eligible.** A
  programme open to nonprofits that only universities have applied to will
  show Academia. The provenance says exactly that.

Recipient type codes come from the publisher's schema, not inference: `S` is
Academia (not School) and `P` is Individual (not Private).

Award ranges follow the sample size, because percentiles only exclude outliers
when there is a tail: percentiles at 10 or more awards, a trimmed range at 5
to 9, and below that the figure is published with a note that it is not
typical.

The published CSV is ordered by department, so a capped scan is a biased
sample. A 200,000-row scan returned 6 departments and no education ministry;
the full 1.38M-row pass returns 46. Use `--max-rows 0` for the real thing, at
about 2.5 GB of download.

## Registry lookups

Real applicant profiles from the two public registries, replacing the
fixtures:

```bash
python -m bowow_pipeline lookup --country US --search "reading partners"
python -m bowow_pipeline lookup --country US --id 77-0568469 --save
python -m bowow_pipeline lookup --country CA --search literacy
python -m bowow_pipeline lookup --country CA --id 107782609RR0001 --save
```

US uses the ProPublica Nonprofit Explorer API, live and keyless. Canada uses
the CRA List of Charities, about 33 MB of CSV cached on first use. CRA
resource ids change with every annual release, so the current dataset is
discovered through CKAN and chosen by the year in its title, not by
modification date, because old releases get re-touched.

Two findings worth carrying forward:

**The two countries are not symmetric.** The CRA financial file has a real
charitable-programme expenditure line, so Canadian profiles carry both revenue
and programme cost. ProPublica exposes `totrevenue` and `totfuncexpns` but no
programme-service line; `totfuncexpns` is TOTAL functional expenses, so US
profiles carry revenue and leave programme cost unset rather than relabelling
a different number as that one.

T3010 line numbers were verified against the live file, not read off the form:
`4700` total revenue, `4950` total expenditures, `5000` expenditure on
charitable programmes.

**Neither registry publishes mission text.** That matters because topical fit
is the largest-weighted component, and a registry profile arrives with none.
The organization's legal name is therefore part of its topical text, since
charity names are usually descriptive. A real lookup of Literacy North Halton
matched a dairy investment programme on budget alone until the name was
included; with it, the top match is the Adult Learning, Literacy and Essential
Skills Programme at 0.83. A mission typed by the applicant would be better
still, and is the obvious next input.

## Web profile API

```bash
cd pipeline
python -m bowow_pipeline serve        # site + API on http://127.0.0.1:8000
```

The four profile cards on the front page used to collect data that went
nowhere: the website field was never read and the program summary was
lowercased for a keyword parse and then discarded. The two text fields now
reach the pipeline.

- `POST /api/profile` with `{website, program_summary}` creates or updates an
  Org. The summary becomes the mission, which is the strongest topical signal
  the matcher has, since no registry publishes one.
- `GET /api/match?org_id=...` scores that profile with the real matcher and
  returns every component with its explanation, including the ones that could
  not be computed.
- `results.html` uses the scored path when a profile exists and falls back to
  filter-only matching otherwise, so the static site still works alone.

Deliberate choices:

**The website is stored and never fetched.** Requesting a user-supplied URL
from the server is a server-side request forgery vector, and the API response
says so rather than leaving it implicit. Crawling an applicant's site for
mission text is separate work with its own risks.

**One origin**, so there is no CORS layer, and **localhost only**: this is a
development server built on `http.server`, not a hardened one.

**The same validation as the CLI**, so the API cannot write a profile the CLI
would refuse.

**No caching of static files.** A browser serving a cached `app.js` silently
defeats every front-end change and is indistinguishable from a bug in the new
code; that cost real debugging time here.

**The funder precedent index is built once per process.** It parses about
33 MB of CRA CSVs, and rebuilding it per request left the results page blank
and apparently broken while it waited. Restart the server after re-ingesting.

## Matching

`match` scores one organization against the corpus in two stages.

**Hard gates** (geography, applicant type, deadline) are binary and auditable.
A gate the data cannot answer is recorded as unknown, never silently passed.

**Weighted components** each carry a plain-English explanation. The rule that
matters: a component that cannot be computed is dropped and the remaining
weights renormalize. It is never scored as zero, because treating "no funder
history on file" as "this funder has never funded anyone like you" would be a
fabrication dressed as arithmetic. `coverage` reports how much of the intended
weighting was actually available, and headroom inside a band scales with it,
so a grant we know little about cannot read as a near-perfect match.

Topical relevance is not just one component among five. Below a floor, a grant
is marked off-topic and ranked beneath everything relevant. Weighting alone
could not express this: four generic components scoring 1.00 outvoted one
relevant component scoring 0.00, and a dairy farm investment fund outranked a
literacy programme for a literacy charity.

`topics.py` does the topical work: phrase-based concepts plus TF-IDF cosine
weighted over the whole corpus. This is lexical similarity, not embeddings; it
does not know "bursary" and "scholarship" are the same idea unless the lexicon
says so, which is why the lexicon exists. The interface is the one an
embedding backend would implement.

Test profiles in `fixtures/orgs_ca.json` are synthetic: invented names,
deliberately invalid business numbers, `synthetic: true` on every row, and the
loader overrides that flag regardless of what the file claims.

## Evaluation

```bash
python -m bowow_pipeline eval sheet --org ca-literacy-mid   # rows to label
python -m bowow_pipeline eval run                           # measure
```

Labels live in `eval/pairs.jsonl`, one JSON object per line, graded
`yes` / `maybe` / `no` / `ineligible`. Reported metrics are precision and
recall at 5 and 10, MRR, and gate accuracy split into false accepts and false
rejects, because a gate that wrongly rejects is a different failure from a
score that ranks badly.

Three decisions worth keeping:

**Provenance travels with every label.** `labeler` is the most important field
in the file. Pairs marked `seed` were labelled during development because the
answer is not arguable, such as an adult literacy programme for a literacy
charity or a US federal grant for a Canadian applicant. They catch gross
regressions and are not a measure of quality, because nobody with domain
judgement produced them. The harness prints that caveat on every run until at
least 50 practitioner labels exist, and a test asserts the shipped file claims
nothing more than seed status.

**The sheet samples beyond the top matches.** Labelling only what the system
already ranks highly measures agreement with itself and can never discover a
good grant sitting at rank 200, so `eval sheet` mixes a random sample from
further down into the top-k rows.

**Coverage is reported alongside precision.** Precision computed over three
labelled items inside a top five is a thin number, and the report says what
fraction of each top-k was actually labelled rather than presenting the ratio
on its own.

Historical seed-harness snapshot: 13 seed pairs across 6 organizations, with
0 false accepts and 0 false rejects in that tiny seed set. These are a
regression tripwire, not current matching accuracy. The separate synthetic
cycles 6–7 and their independently graded failures are documented in
[the release notes](../docs/evaluation-notes.md).

## Findings that should change the plan

**1. The structured eligibility field is mostly empty.** Grants.gov exposes
`applicantTypes` as codes, which looks like it removes the need for text
parsing. In a 20-record education sample, 16 came back as code 25, "Others (see
text field entitled Additional Information on Eligibility)". The real rule
lives in `applicantEligibilityDesc` prose. LLM extraction of eligibility text
is therefore core Phase 1 work, not a Phase 4 nicety for foundation websites.

Records carry `extraction_confidence`, and anything below 0.7 is reported by
`stats` as needing review rather than being presented as a confident fact.
This is what the extraction layer above exists to fix.

A note on the rule fallback: in a 12-record live run it recovered applicant
types for 10 records, but 6 of those still resolved to `Other` because no
literal phrase matched, and its confidence is capped at 0.6 so those records
stay flagged. Keyword matching also fails exactly where it matters most, on
negation. "No matching funds are required" and "matching funds are required"
differ by one word sitting before the phrase a positive pattern keys on, and
the first version of the patterns got it backwards until a test caught it. The
fallback is a stopgap for running without a key, not a substitute for the
model.

**2. Upstream ordering is unstable, so hash the normalized record, not the
response.** Two identical calls for the same opportunity returned
`applicantTypes` in different order, producing a different raw payload hash.
Diffing raw responses would fire a false "this grant changed" alert on every
run and train users to ignore alerts. The adapter sorts into the controlled
vocabulary and the fingerprint covers only normalized fields, so the reordering
is correctly seen as noise. Covered by
`test_applicant_type_reordering_is_not_a_change`.

**3. Amendments change dollar values, so they belong in the record identity.**
Canadian agreements are restated by amendment, sharing one `ref_number`. In the
first 150 rows, 28 reference numbers appeared more than once, and at least one
dropped from $661,126 to $438,311 on amendment. Keying on `ref_number` alone
silently kept the superseded figure. Identity is now `ref_number#amendment`,
and `precedent` takes only the highest amendment per agreement.

**4. Business Number coverage is partial, and the file is ordered by
department.** The plan claimed CRA Business Numbers give clean grantee
resolution. Across 5,000 sampled rows, 51.5% carry one. Broken out by
recipient type, it is 1,511/1,519 for type F and 568/657 for type N, while
rows with a blank recipient type have almost none. The first 150 rows showed
0%, purely because they were all one department. Two consequences: fuzzy name
matching is still required for roughly half of rows, and **any sample taken
from the head of this file is not representative**. Sample randomly before
quoting a statistic from it.

**5. Encoding is genuinely mixed.** The CSV carries a UTF-8 byte order mark on
a body that is otherwise cp1252. Read as cp1252, the BOM does not collapse to
U+FEFF; it arrives as three separate characters, so the first column is
`\xef\xbb\xbfref_number` and every lookup against it fails silently with no
exception. Header names are normalized per row.

## Known limits

- Government adapters often leave `partner_required` unset. Some curated
  evaluation records provide it; missing values remain unknown, not false.
- Currencies are stored as listed and never converted.
- Automated adapters primarily cover government sources. A small foundation
  sample was curated for evaluation; broad automated foundation discovery is
  unfinished.
- SQLite, single process, no scheduler. Postgres with pgvector plus a scheduler
  is the Phase 2 move.
- `results.js` uses a generated static export as fallback and calls the local
  API when a saved profile exists. Static-only hosting cannot run the Python
  API and does not apply all backend checks.

## Sources

Grants.gov `search2` and `fetchOpportunity` are public and keyless. The
Canadian data is Proactive Disclosure of Grants and Contributions, dataset
`432527ab-7aac-45b5-81d6-7597107a7013`, published under the Open Government
Licence, which requires attribution. Both are polled politely with a
descriptive User-Agent and backoff.

## Project-aware experimental matching (evaluation cycles 4–7)

The core remains a deterministic rule/lexical prototype. New organization fields are `project` and `applicant_details` dictionaries. The API validates them and SQLite persists them as JSON with backward-compatible migrations.

- `project`: country, region, county, municipality/locality, summary, activities, beneficiaries/beneficiary countries, requested amount/total budget/currency, categorized costs, dates/duration, cofunding and partners; optional `outcomes` and `scale` (`local`, `regional`, `national`, `international`).
- `applicant_details`: legal/public charity status, legal years, paid staff, annual expenses, annual income, three-year average income, currency, memberships, invited/nominated status, unrelated board member count and external-audit-budget confirmation. One-year income is never substituted for a three-year average.
- Opportunity `requirements`: explicit field/operator/value rules with supporting URL and excerpt. Missing facts, unsupported rules or incomparable currencies remain unknown. Source excerpts stored in these manually curated rules are evidence pointers, not independently authenticated by the evaluator.
- Optional `field_provenance.purpose_requirements`: source-backed AND/OR trees over activities, outcomes and scale. Missing/nonmatching free-text labels stay unknown; explicit contradictions affect purpose fit, not legal eligibility. Descriptive similarity does not confirm a mandatory purpose clause.

The API preserves existing match fields and adds `recommendation_status`, `purpose_status`, purpose explanations/evidence and potential/needs-verification counts. `eligible` means no detected failed gate; it does **not** mean fully verified. Unknown purpose is separate from legal-gate uncertainty. The current results UI does not yet expose all the new fields. Low-fit results can still be returned; five results do not imply five suitable grants.

Broader-remit topic links only give partial compatibility credit and preserve specialist-purpose guards. They do not translate arbitrary languages or establish legal eligibility. Some source snapshots save dual-currency caps and recurring intake windows as metadata without executable comparators. No currency conversion is assumed.

The local profile API writes submitted text/context to SQLite. Selected document contents are not uploaded or parsed. The evaluation fixtures are fictional and deliberately separate from the runtime database. See [the release notes](../docs/evaluation-notes.md) before relying on scores.
