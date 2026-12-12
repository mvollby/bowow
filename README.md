# BOWOW

BOWOW is an experimental grant discovery tool for nonprofits and student programs. It combines a static website with an optional local Python API and an ingestion/matching pipeline.

**The matcher is a prototype.** Ratings are heuristic fit scores, not award probabilities or confirmation of eligibility. Source coverage, current application access and several specialist rules remain incomplete. Selected documents stay in the browser; their contents are not read or analyzed. The profile API stores submitted profile text and structured fields in a local SQLite database.

## Run the website and local API

Requires Python 3.11+. The core uses the standard library.

```sh
cd pipeline
python -m bowow_pipeline ingest grants_gov --limit 30 --keyword education
python -m bowow_pipeline export
python -m bowow_pipeline serve --port 8000
```

Open <http://localhost:8000>. Ingestion requires internet access. The database and exported runtime catalog are generated locally and are not committed. A fresh database must be populated before searching. The website's current form provides only basic profile information; the API supports additional structured project and applicant fields described in [the pipeline README](pipeline/README.md).

To view the static website alone, run `python3 -m http.server 8000` from the repository root. Static hosting cannot run the Python profile API. A generated `data/opportunities.json` export is needed for the static fallback; its rankings do not use all the API's eligibility and project-purpose checks.

## What changed

Project and applicant context can now be stored separately. Source-backed requirements distinguish passed, failed and unknown checks. Matching adds specialist-purpose safeguards, explicit purpose evidence, conservative broader-remit concept links, and separate potential-match/needs-verification/low-fit/ineligible states. These are rule and lexical improvements, not a trained or fine-tuned model.

See [evaluation and release notes](docs/evaluation-notes.md) for measured results, unsuccessful experiments and remaining gaps. Evaluation fixtures contain fictional organizations and historical public-source snapshots; they are not a current production grant catalog.

## Verify and replay

```sh
cd pipeline
python -m pip install pytest
python -m pytest tests -q
cd ..
python evaluations/run.py --case-set cycle7 --output /tmp/bowow-cycle7.json
```

The evaluation replay is offline and makes no paid model calls. Use any writable output path on Windows. CI runs tests on Linux/Python 3.11–3.13 and Windows/Python 3.12.

No accounts, production authentication, document understanding, scheduled source refresh or multilingual semantic model are provided by this change. Do not expose the local prototype API as a public service without adding appropriate access controls and data handling.
