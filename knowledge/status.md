---
title: Current Project Status
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: maintained
language: en
created: 2026-09-05
updated: 2026-12-28
---

# Current project status

The Wiki bibliography is public on Stefan Zweig Digital as `o:szd.klawiter`, with a German and an English page, searchable data (RDF) and the TEI. The file in production is the delivery of 24 December 2026. A newer file with more publications and corrected values is checked and waits for its ingest by the operator. No person has checked the data yet, and every value is marked as not reviewed, as a proposal or as contested. The print strand, the merge of wiki and print and the human verification round are deferred under the operator decision of 2026-12-18 ([Governance](governance.md#operator-principles)).

This snapshot records the current verified evidence and its limits. [Plan](plan.md) owns milestones, [Governance](governance.md) owns acceptance, and [Journal](journal.md) records the chronological work and open findings.

## Delivery to Stefan Zweig Digital

| | In production since 28 December 2026 | Next file, waiting for ingest |
|---|---|---|
| Source state of this repository | `949eea4` | `567ecd2` |
| SHA-256 of `SZDKLA.xml` (LF) | `8f8b95f63ed933576ccaad0b837af5fba417fa524066a06638b2470e78540d0e` | `5d21d138e5580bfaa268dbfc6b23d55d448916ece7f7b7b6bc3120a60fc7d84e` |
| Commit in `SZD` (`data/Klawiter/SZDKLA.xml`) | `65befa5f` | `835efd3d` |
| Publications | 5,054 | 6,919, all 5,054 earlier identifiers kept |
| Publications without a title | 29 | 29 |
| RDF triples built by `szd-TORDF.xsl` | 48,851 on 24 December, before the stylesheet was corrected | 71,656, including 351 entries without a publication |
| Source text a value points to | 39.4 % | 44.7 % |

The new publications are the plain citations on the pages of secondary literature by author ([report](../snapshots/author-page-rule-2026-12-28/report.md)). The corrected values follow the kinds of errors that the first measurement named ([report](../snapshots/publication-readings-2026-12-28/report.md)), and the gaps that were left open there ([report](../snapshots/closing-measurement-2026-12-28/report.md#corrected-before-the-measurement)).

The RDF in production comes from the `szd-TORDF.xsl` released on 28 December and has the same triples as the local build with that stylesheet (`SZD/knowledge/plan.md`, Production ingest). It names the authors of the author pages. The query `query:szd.fulltext` does not include the bibliography yet, and the search of Stefan Zweig Digital answers HTTP 500 because of a fault in GAMS. What the operator does next stands in [Plan](plan.md) under D4.

### Checks of the next file

| Check on 28 December | Result |
|---|---|
| Regular and semantic test suite, Ruff lint and format, `verify_committed_evidence.py` | passed |
| Leak check of `p14_gate.py` (`check_leaks`), with the print data present | passed |
| `pipeline/szd_preflight.py` against clean checkouts of `SZD` `6677cd10` and `gams-www` `1c99105` | passed: 18 TEI checks including the full TEI P5 schema, the data check of `SZD`, a German and an English page, RDF with 6,919 manifestations that conforms to its shapes |
| Unit, page and RDF tests and `check_data.py` in `SZD` with the file in place | passed |
| Title, year, place, publisher and extent of the 5,054 earlier identifiers, compared with the file in production | none missing, no year changed, larger changes of a title only complete a shortened one |
| `pipeline/acceptance.py` | 22 checks passed, `harness-render` open, because no saved rendering of the pages lies in the `SZD` checkout. The page tests above cover it |

### Links and review states in the next file

| | Count |
|---|---:|
| External `@ref` on places / persons / publishers / organisations | 7,752 / 722 / 593 / 1 |
| `sameWorkAs` / `describes` / `seeAlso` | 58 / 8,110 / 1,102 |
| `#not-reviewed` / `#proposed` / `#contested` / `#confirmed` | 114,589 / 9,841 / 18 / 0 |
| Values filled by the language model (`#app-llm`) | 27, of which 26 places and 1 extent |

## What is known about the correctness

- The [first measurement](../snapshots/gold-standard-2026-12-28/report.md) compared the file in production with two readings by LLM agents. The rates come from 150 pages drawn at random, 50 difficult pages were read beside them. About 0.8 % of the recorded values are wrong or belong to another publication (interval 0.2 to 1.6 %), and about 8 % of the values the source gives for a recorded publication are missing or incomplete (5 to 11 %).
- The [closing measurement](../snapshots/closing-measurement-2026-12-28/report.md) compared the next file with two readings of 150 pages that were kept unread until then. About 0.9 % of the recorded values are wrong (0.4 to 1.5 %), about 1.0 % are a page label in place of the title, and about 4 % of the values the source gives for a recorded publication are missing or incomplete (2.4 to 5.4 %). Of the 137 pages that describe a publication, 7 have no record at all. In the first measurement it was 41 of 138. The errors found stay in the file and are listed there.
- The overall share hides differences between the fields. Edition statements are the weakest field, and titles often carry a page label. The table gives the plain counts of the closing measurement, not weighted to the bibliography (`fields.sealed` in [rates.json](../snapshots/closing-measurement-2026-12-28/rates.json)).

| Field | Recorded | Wrong | Page label or open to interpretation | Missing or incomplete |
|---|---:|---:|---:|---:|
| Title | 150 | 1 | 9 | 0 |
| Year | 150 | 0 | 1 | 0 |
| Place | 133 | 3 | 0 | 12 |
| Publisher | 77 | 0 | 3 | 2 |
| Translator | 61 | 2 | 0 | 4 |
| Editor | 26 | 0 | 0 | 4 |
| Edition | 13 | 3 | 0 | 5 |
| Extent | 60 | 0 | 1 | 0 |
| Language | 141 | 0 | 0 | 5 |

- The [blind audit of 24 December](../snapshots/data-review-2026-12-24/agent-audit.md) on 50 publications is an agent review as well.
- All readers were LLM agents, so a misreading they share stays invisible. No figure here is a scholarly validation.

## Current Wiki corpus metrics

Figures of the production run of 28 December (`567ecd2`), from the artifacts named in the table.

| Population | Current count | Source artifact |
|---|---:|---|
| Current source pages / canonical records | 6,725 / 6,725 | [quality-report.json](../data/output/quality-report.json), [census-report.json](../data/output/census-report.json) |
| Redirects / non-redirect frontend records | 1,538 / 5,187 | [quality-report.json](../data/output/quality-report.json) |
| Alternative titles that lead to an entry | 1,598 | `_meta.redirectCount` in [klawiter.json](../docs/data/klawiter.json), redirects and page labels that differ from the title read |
| Content bibliography entries (namespace 0) | 4,758 | [quality-report.json](../data/output/quality-report.json), [klawiter.json](../docs/data/klawiter.json) |
| Gate 1 works / editions / annotations | 463 / 2,130 / 2,130 (1 candidate work, 3 moved IDs) | [editions/manifest.json](../data/output/editions/manifest.json) |
| Confirmed / contested editions (Gate 1) | 0 / 1 | [editions/manifest.json](../data/output/editions/manifest.json) |
| Prioritized edition / reconciliation review cases | 372 / 946 | [editions/manifest.json](../data/output/editions/manifest.json), [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Publishable location / work / agent links (Gate 2) | 0 / 0 / 0 | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Proposed / contested reconciliation decisions | 481 / 17 (0 confirmed) | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Open authority / source-revision / edition claims | 17 / 10 / 1 | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Pages / publications / contributions in the publication layer | 2,625 / 5,246 / 16,069 (502 review flags) | `_meta.publicationCoverage` in [klawiter.json](../docs/data/klawiter.json) |
| Translation statements / print address citations | 3,007 (181 pages) / 177 (29 pages) | `_meta` in [klawiter.json](../docs/data/klawiter.json) |

The TEI holds more publications than the layer, because an edition page without a layer gives one publication from its flat record ([TEI profile](tei-profile.md#state-of-the-export)).

| Flat main-namespace field (4,758 content entries) | Populated | Coverage |
|---|---:|---:|
| Title (`name`) | 4,757 | 100.0% |
| Year (`datePublished`) | 4,412 | 92.7% |
| Language (`inLanguage`) | 4,560 | 95.8% |
| Place (`locationCreated`) | 3,902 | 82.0% |
| Publisher (`publisher`) | 2,045 | 43.0% |
| Numbered extent (`numberOfPages`) | 1,632 | 34.3% |
| Translator (`translator`) | 1,645 | 34.6% |

Known source limits remain unchanged:

- Four current pages lack text in the delivered dump; only page 2979 is bibliographic. Eight current pages are published from the compiler's last revision before a Redirect-fixer overwrite (`data/reconciliation/source-revision-decisions.json`). Deleted wiki titles absent from the current page table are excluded from version 1.0 ([Governance](governance.md#release-scope)).
- Two unresolved `See`-references (pages 679 and 7232) name titles no current page carries and stay open.
- Flat field coverage is not extraction recall or scholarly accuracy; flat fields left empty where no rule binds them to the described publication are gaps by rule ([Data](data.md)). `quality-report.json` counts ISO `inLanguage` (4,560) and still lists a key `languageCode` that is always 0, while `docs/data/klawiter.json` `_meta.fieldCoverage.language` counts the human label (`4,561`).

## Deferred strands (print, merge and local explorer)

Outside the active Wiki-only SZD delivery, the following local components remain verified in place and deferred per the 2026-12-18 operator decision:

- **Print strand (`data/print/`, gitignored)**: The print pipeline covers 2,877 PDF pages and 31,613 structured bibliographic objects across the three volumes; `pipeline/print_volumes/p14_gate.py --export` passes all checks including the field-aware leak scan over published data. Human review logs contain 0 effective decisions, so corpus-level field and concordance precision remain unmeasured ([Print pipeline](print-pipeline.md)).
- **Local joint TEI corpus and pilots**: The private joint Wiki/print TEI corpus (`data/print/derived/tei/joint/klawiter-wiki-print.xml`, 6,764 native identity proposals) and the case pilots (212, 54, 5746, 529, role pilot) remain local verification artifacts ([TEI profile](tei-profile.md#local-joint-research-corpus)).
- **Local RDF explorer and Rescue Tool**: The four-destination local explorer (`bestand.html`, `felder.html`, `netz.html`, `index.html`) passes its data, smoke and density checks locally; operator acceptance of the explorer pages, the curation surface (C1) and the merged-bibliography identifier scheme remain deferred ([Plan](plan.md)).

## Historical evidence pointers

Dated reviews, snapshots and evaluations are preserved without rewriting history:

- **2026-12-24 two-agent blind audit**: [Independent blind agent audit](../snapshots/data-review-2026-12-24/agent-audit.md) (`snapshots/data-review-2026-12-24/agent-audit.json`), measuring per-field error and omission rates with 95% Wilson CIs on 50 fresh publications (agent review only; 10-item selection prepared for human cross-check).
- **2026-11-29 data reviews**: [Wiki review](../snapshots/data-review-2026-11-29/wiki.md) and [Exports review](../snapshots/data-review-2026-11-29/exports.md) (`snapshots/data-review-2026-11-29/`); the deterministic Wiki and export findings and both operator decisions of 2026-11-29 were implemented on 2026-12-16 and 2026-12-18 ([Journal](journal.md)). Local print and concordance reviews stay under `data/print/derived/reviews/2026-11-29/`.
- **2026-11-28 semantic source review**: [Wiki semantic source review](../snapshots/semantic-source-review-2026-11-28.md) (18 recorded deviations on 13 pages checked against the pinned SQL/BLOB dump).
- **2026-09-05 project review and evaluations**: [Project review](../snapshots/project-review-2026-09-05.md), [five-case owner worksheet](../snapshots/evaluations/2026-09-05/owner-evaluation.md) (cases 1–4 accepted under delegation on 2026-09-22; case 5 withdrawn on 2026-09-23), [validation details](../snapshots/evaluations/2026-09-05/validation.json) and [dashboard QA](../snapshots/evaluations/2026-09-05/dashboard-browser-qa.json).
- **Chronology**: Earlier snapshots (including the 2026-10-24 corpus snapshot and November pilot verifications) remain recorded in [Journal](journal.md) and, in full wording, in [Journal archive](journal-archive.md).
