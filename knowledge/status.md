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
updated: 2026-12-24
---

# Current project status

The Wiki bibliography has been public on Stefan Zweig Digital since the operator's direct production ingest of 2026-12-19. A newer delivery file waits for its ingest, and three things on the server are open. The file, the read-back and the open points stand in the next section, the order of the operator's steps in [Plan](plan.md) under D4. The print strand, Wiki/print merge and human verification round are deferred under the operator decision of 2026-12-18 ([Governance](governance.md#operator-principles)).

This snapshot records the current verified evidence and its limits. [Plan](plan.md) owns milestones, [Governance](governance.md) owns acceptance, and [Journal](journal.md) records the chronological work and open findings.

## Wiki-only SZD delivery on 24 December 2026

The delivery file is older than the data of this repository, which since 2026-12-28 also hold the publications on the pages of secondary literature by author ([report](../snapshots/author-page-rule-2026-12-28/report.md)) and the corrections after the first measurement ([report](../snapshots/publication-readings-2026-12-28/report.md)). The figures below describe the delivery.

The delivery file is `SZD/data/Klawiter/SZDKLA.xml` on `master` (`65befa5f`, pushed to `origin/master`), exported in a fresh clone from `949eea4` with `sha256: 8f8b95f63ed933576ccaad0b837af5fba417fa524066a06638b2470e78540d0e` in its LF form. It keeps all 5,054 `SZDKLA.<page>.<n>` identifiers unchanged against the 23 December delivery (`d99771d3...`), incorporating both the contradiction/coverage fixes (350 changed publications in `4854c75`) and five blind-audit parser fixes (41 further changed publications in `949eea4`: 29 places, 20 credits, 3 extents, 2 analytic/monogr titles, 2 languages, 2 notes and 1 publisher). The 29 publications that remain without a title wait for a person's decision in the local [title review](../data/corrections/README.md#missing-publication-titles).

| Check on 24 December | Result |
|---|---|
| Fresh-clone full pipeline and `CLAUDE.md` suite | passed: `test_source_inventory.py` green, `1,267` regular tests collected (`1,256` passed, `7` print-only skips, `3` xfail, and `1` `record_coverage.test.js` wrapper timing out at 60s under pytest load and passing `3/3` individually via `node --test`), `171` semantic tests, Ruff lint and format (`185` files), `verify_committed_evidence.py` |
| `pipeline/szd_preflight.py` in a fresh clone (`949eea4`) | passed: 18 TEI checks including pinned `tei_all` 4.12.0, SZD data gate (`0` findings), DE and EN HTML renders (`SZDKLA.212.1`), RDF with 5,054 manifestations and 48,851 triples (`shacl: conforms` with typed `szdo:Person`/`szdo:Organisation` blank nodes, emitted under XSLT prefix `szd:`) |
| Delivered TEI authority links and review states (`SZDKLA.xml`) | `7,403` external `@ref` links (`pubPlace`: 6,168; `persName`: 700; `publisher`: 534; `orgName`: 1), `58` `sameWorkAs`, `6,245` `describes`, `1,117` `seeAlso`; review states `#proposed`: 7,022, `#not-reviewed`: 97,690, `#contested`: 17, `#confirmed`: 0 (Gate 2 `publishable-links.json`: 0 confirmed links) |
| `SZD/scripts/check_data.py` on the placed file | exit 0, 0 unexpected, 0 findings on `SZDKLA.xml` (checks `@ref`/`@target`; `<relation passive>` `sameWorkAs` links are outside `check_data.py`) |
| `SZD/ontology/validate.py` and `local-test-build/test/tordf.strict.mjs` | passed: `SZDO` v2.1.0 / `nachlass:` v0.3.0 with 0 errors, strict OWL 2 DL profile + OWL 2 RL closure over RiC-O 1.0/LRM-ER/CRM axioms, 21/21 TBox+ABox Competency Questions; 6 non-Klawiter SZD RDF files byte-identical to `e2b13a5` |
| TEI source-text coverage baseline (`.github/tei-coverage-baseline.json`) | `39.44%` covered (`1,548,549 / 3,926,202` word chars); `60.56%` uncovered partitioned across 14 deterministic domain categories (`tests/test_tei_coverage.py`) |
| Independent two-agent blind audit (`snapshots/data-review-2026-12-24/agent-audit.md`) | agent review on 50 fresh publications (388 pages excluded): `98.29%` agreement (Cohen's kappa `0.958`); adjusted for six blind-packet lookup omissions (`<analytic>/<textLang>` and secondary `<imprint>` already present in TEI/RDF), pre-fix TEI rates across 6 core fields were `1.67%` wrong (`5/300`, 95% Wilson CI `0.71–3.84%`), `1.67%` missing (`5/300`), `3.33%` combined (`10/300`, 95% CI `1.82–6.03%`); five confirmed defects subsequently fixed in `949eea4`; proposals only, not human confirmed |
| Public GAMS state (`o:szd.klawiter`, `query:szd.fulltext`, live search) | awaits operator D4 steps (`SZDKLA.xml` ingest, RDF regeneration, `QUERY` update); GAMS HTTP 500 is an existing platform issue left aside per operator |

The preflight ran against `SZD@cdd600e2` and `ZIMLAB/gams-www@041254c` (which adds typed `szd:Person`/`szd:Organisation` blank nodes and maps `cmn` to ISO 639-2 `chi` on top of the stylesheets matching live GAMS `e2b13a5`). The leak check of `p14_gate.py` was not performed because local print data are absent on this machine.

## Earlier Wiki-only SZD deliveries (18 and 23 December 2026)

The initial Wiki-only delivery candidate of 18 December (`0f1ea485...`, ingested directly to production on 19 December) and the intermediate delivery of 23 December (`d99771d3...`, adding 15 titles and dropping 18 review/excerpt hosts and six extents) are superseded by the 24 December delivery above. Their detailed check tables, hashes and server diagnostics (the older `szd-TORDF.xsl` fallback RDF and missing `FROM <o:szd.klawiter>` in production `query:szd.fulltext`) are preserved in [Journal](journal.md).

## Current Wiki corpus metrics (24 December 2026)

Figures below come from the regenerated production artifacts (`data/output/quality-report.json`, `data/output/editions/manifest.json`, `data/output/reconciliation/manifest.json` and `docs/data/klawiter.json`) after the 2026-12-16 through 2026-12-24 Wiki extraction, contradiction, coverage and blind-audit fixes.

| Population | Current count | Source artifact |
|---|---:|---|
| Current source pages / canonical records | 6,725 / 6,725 | [quality-report.json](../data/output/quality-report.json), [census-report.json](../data/output/census-report.json) |
| Redirects / non-redirect frontend records | 1,538 / 5,187 | [quality-report.json](../data/output/quality-report.json) (`_meta.redirectCount` in `docs/data/klawiter.json`: 1,536 main-namespace targets) |
| Content bibliography entries (namespace 0) | 4,758 | [quality-report.json](../data/output/quality-report.json), [klawiter.json](../docs/data/klawiter.json) |
| Gate 1 works / editions / annotations | 463 / 2,130 / 2,130 (1 candidate work, 3 moved IDs) | [editions/manifest.json](../data/output/editions/manifest.json), `data/output/editions/id-mapping.json` |
| Confirmed / contested editions (Gate 1) | 0 / 1 | [editions/manifest.json](../data/output/editions/manifest.json) |
| Prioritized edition / reconciliation review cases | 373 / 946 | [editions/manifest.json](../data/output/editions/manifest.json), [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Publishable location / work / agent links (Gate 2) | 0 / 0 / 0 | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Proposed / contested reconciliation decisions | 481 / 17 (0 confirmed) | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Open authority / source-revision / edition claims | 17 / 10 / 1 | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Pages / publications / contributions in publication layer | 1,714 / 3,381 / 15,302 (171 review flags) | `_meta.publicationCoverage` in [klawiter.json](../docs/data/klawiter.json) |
| Translation statements / print address citations | 3,007 (181 pages) / 177 (29 pages) | `_meta` in [klawiter.json](../docs/data/klawiter.json) |

| Flat main-namespace field (4,758 content entries) | Populated | Coverage |
|---|---:|---:|
| Title (`name`) | 4,757 | 100.0% |
| Year (`datePublished`) | 4,415 | 92.8% |
| Language (`inLanguage`) | 4,560 | 95.8% |
| Place (`locationCreated`) | 3,691 | 77.6% |
| Publisher (`publisher`) | 1,950 | 41.0% |
| Numbered extent (`numberOfPages`) | 1,613 | 33.9% |
| Translator (`translator`) | 1,577 | 33.1% |

Known source limits remain unchanged:

- Four current pages lack text in the delivered dump; only page 2979 is bibliographic. Eight current pages are published from the compiler's last revision before a Redirect-fixer overwrite (`data/reconciliation/source-revision-decisions.json`). Deleted wiki titles absent from the current page table are excluded from version 1.0 ([Governance](governance.md#release-scope)).
- Two unresolved `See`-references (pages 679 and 7232) name titles no current page carries and stay open.
- Flat field coverage is not extraction recall or scholarly accuracy; flat fields left empty where no rule binds them to the described publication are gaps by rule ([Data](data.md)). Note that `quality-report.json` counts ISO `inLanguage` (4,560) and still carries a stale `languageCode: 0` key in `06_validate.py`, while `docs/data/klawiter.json` `_meta.fieldCoverage.language` counts the human label (`4,561`).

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
