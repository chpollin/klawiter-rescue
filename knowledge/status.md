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
updated: 2026-12-30
---

# Current project status

The Wiki bibliography is public on Stefan Zweig Digital as `o:szd.klawiter`, with a German and an English page, the data for the search (RDF) and the TEI. The search itself fails because of a fault in GAMS. The file in production was built and ingested on 29 December 2026, and a newer one [waits for its ingest](#file-waiting-for-ingest). A third is [held back](#next-delivery) for the delivery after it. Its titles, persons and publishers lead to the registers of the site. No person has checked the data systematically, and every value is marked as not reviewed, as a proposal or as contested. Links that a rule confirms are marked as confirmed by that rule. One link, from the translator on page 212 to the person register of Stefan Zweig Digital, was assigned by the operator. The print strand, the merge of wiki and print and the human verification round are deferred under the operator decision of 2026-12-18 ([Governance](governance.md#operator-principles)).

This snapshot records the current verified evidence and its limits. [Plan](plan.md) owns milestones, [Governance](governance.md) owns acceptance, and [Journal](journal.md) records the chronological work and open findings.

## Delivery to Stefan Zweig Digital

| | In production since 29 December 2026 | Before it, built on 24 and ingested on 28 December |
|---|---|---|
| Source state of this repository | `4d2a1ce` | `949eea4` |
| SHA-256 of `SZDKLA.xml` (LF) | `3e879b67b079f4a0c04b587e4a527435c06ea57cb8e7a1353487ce99983774b8` | `8f8b95f63ed933576ccaad0b837af5fba417fa524066a06638b2470e78540d0e` |
| Commit in `SZD` (`data/Klawiter/SZDKLA.xml`) | `5f6389dc` | `65befa5f` |
| Publications | 7,106, all 5,054 earlier identifiers kept | 5,054 |
| Publications without a title | 29 | 29 |
| RDF triples built by `szd-TORDF.xsl` | 72,738, including 185 entries without a publication | 48,851 on 24 December, before the stylesheet was corrected |
| Source text a value points to | 46.0 % | 39.4 % |

Most of the new publications are the plain citations on the pages of secondary literature by author ([report](../snapshots/author-page-rule-2026-12-28/report.md)). The corrected values follow the kinds of errors that three measurements named ([first](../snapshots/publication-readings-2026-12-28/report.md), [closing](../snapshots/closing-measurement-2026-12-28/report.md), [second](../snapshots/second-measurement-2026-12-28/report.md#a-change-after-the-readings)).

The read-back of 29 December compared the TEI on GAMS with the delivered file element by element and found no difference. The RDF on GAMS has the same number of triples as the local build, 7,106 publications and 185 entries without one. The query `query:szd.fulltext` includes the bibliography since that day, but the search of Stefan Zweig Digital answers HTTP 500 because of a fault in GAMS. What is left stands in [Plan](plan.md) under D4.

The file is the short form derived from the export ([TEI profile](tei-profile.md#export-and-delivery-file)). About a thousand texts cited in a volume or journal are contributions in it and name their volume, number and pages. Between the two files of the table stands a version built on 28 December (`b944786`), which was never ingested. The second measurement and one check below refer to it.

### File waiting for ingest

Built on 29 December 2026 from `8179f0c`, SHA-256 (LF) `aa2bf2e2e08e8965ff2f3ba14ab925f69adeb5727fbf2e90d30a644082931cf8`, in `SZD` as `data/Klawiter/SZDKLA.xml`. It holds the publications and identifiers of the file in production. Compared with it, the file has

- editors, writers of forewords, other contributors and series in 94 publications ([TEI profile](tei-profile.md#contributors-and-series-of-pages-without-a-publication-layer));
- the day or month of about a thousand dates ([TEI profile](tei-profile.md#dates-with-day-or-month));
- the volume or journal of about 370 further texts, the number of a text in its volume or of the journal, and the editor of a volume with the volume ([TEI profile](tei-profile.md#contributions-in-volumes-and-journals));
- the town of about a hundred volumes and journals;
- a mark on 86 pages that only refer to another page.

The local RDF has 73,139 triples, 401 more than production, with 7,106 publications and 185 entries without one. All checks of `pipeline/acceptance.py`, the preflight, the leak check and the test suites pass, the page and data tests of `SZD` included. LLM agents that had not written the rules read all contributors and series of the first step, 143 entries with new dates and numbers, and 150 records with new towns, volumes and moved persons against the Wiki text ([journal](journal.md#2026-12-29-independent-reading-of-the-new-values-documents-curated-and-condensed)). The corrections made after that reading were compared with the Wiki text by the agent that wrote the rules. No person has read any of them. The operator ingests it into `o:szd.klawiter` ([steps](plan.md#program-from-2026-10-30), D4). It replaces the files from `b728810`, `fb82c17` and `f17be56`, which were never ingested.

### Next delivery

Built on 30 December 2026 from the state that adds `pipeline/lib/passages.py`, SHA-256 (LF) `c86629a4d23d7c14939b297d9b0b67efa671347721454bd42d568538a1daa80e`. It is held back in this repository until the file above is ingested and compared, and `SZD` keeps the file above until then. `python pipeline/export_tei.py` and `python pipeline/tei_delivery.py` build it from the committed data. The film and the blog article quote the figures of the file in production and of the one that waits, and the number of publications is the same in all three.

It holds the same 7,106 publications under the same identifiers. Compared with the file that waits, about 240 entries differ. The file has

- the author of a volume with the volume, and the further authors of a text on the pages of secondary literature by author;
- the volume, the number of a text or issue, the pages and the columns of further contributions;
- about twenty volumes less, and as many persons, extents and edition statements, which belonged to another publication named in the same block, such as a review or an excerpt ([Data](data.md#passages-about-other-publications)). The two older files still show them.

The local RDF has 73,220 triples with 7,106 publications. On 30 December all checks of `pipeline/acceptance.py`, the preflight, the leak check and the test suites passed, the page and data tests of `SZD` included. That suite skipped its two tests of the prototype pages.

The gaps that remain stand in [Plan](plan.md#after-the-rebuilt-file), together with the change the page of Stefan Zweig Digital needs first.

### Checks of the file in production

| Check on 29 December | Result |
|---|---|
| Regular and semantic test suite, print tests, Node tests, Ruff lint and format, `verify_committed_evidence.py` | passed |
| Leak check of `p14_gate.py` (`check_leaks`), with the print data present | passed |
| `pipeline/szd_preflight.py` against clean checkouts of `SZD` `cc5487b5` with the new file and `gams-www` `a5974d7` | passed: the TEI checks of the export, the comparison of the delivery file with it, the full TEI P5 schema, the data check of `SZD`, a German and an English page, RDF with 7,106 manifestations that conforms to its shapes |
| RDF built from the file and from the version of 28 December with the same stylesheet | no statement and no word of a search text is lost, the search texts of contributions gain the title and number of their volume |
| Unit and page tests, the test of the Klawiter search data and `check_data.py` in `SZD` with the file in place | passed. The two tests of the prototype pages were skipped by the suite |
| `pipeline/acceptance.py` | all closed checks passed, `harness-render` open, because no saved rendering of the pages lies in the `SZD` checkout. The page tests above cover it |

For the version of 28 December, which was never ingested, title, year, place, publisher and extent of the 5,054 earlier identifiers were compared with the file in production before. None was missing. 21 years changed from the first year of a multi-volume edition to the year of the volume, and 25 values were gone, nearly all of them publishers of a reviewed or containing book.

### Links and review states in the file in production

The counts describe the export, in which every value states its producer and state.

| | Count |
|---|---:|
| Wikidata `@ref` on places / persons / publishers / organisations | 7,984 / 724 / 597 / 1 |
| of these confirmed by rule (`#app-link-rule`) / proposed (`#app-agents`), spellings | 269 / 88 |
| `sameWorkAs` / `describes` / `seeAlso` | 58 / 8,297 / 1,027 |
| Values `#not-reviewed` / `#proposed` / `#contested` | 118,884 / 10,270 / 18 |
| Values filled by the language model (`#app-llm`) | 11, of which 10 places and 1 extent |

The delivery file adds links to the registers of Stefan Zweig Digital, 1,846 on titles to the works, 702 on names to the persons and 71 on publishers to the organisations. They come from identical names and are proposals, except for persons that Zweig's library names in the same function.

## What is known about the correctness

- The [first measurement](../snapshots/gold-standard-2026-12-28/report.md) compared the file of 24 December with two readings by LLM agents. The rates come from 150 pages drawn at random, 50 difficult pages were read beside them. About 0.8 % of the recorded values are wrong or belong to another publication (interval 0.2 to 1.6 %), and about 8 % of the values the source gives for a recorded publication are missing or incomplete (5 to 11 %).
- The [second measurement](../snapshots/second-measurement-2026-12-28/report.md) compared the version of 28 December that was never ingested with two readings of 150 newly drawn pages. About 0.6 % of the recorded values are wrong (0.1 to 1.2 %), and about 2.4 % of the values the source gives for a recorded publication are missing or incomplete (1.3 to 3.7 %). No page label stood in place of a title. Of the 137 pages that describe a publication, 2 have no record at all. In the first measurement it was 41 of 138. The two shares cover the publications the export and both readings have in common. Outside them are eight publications missing on five pages that have others, further publications on nine pages whose correctness was not measured, and 50 pages that were not drawn because they have no text or a very long one. The errors found stay in the file and are listed there. The [closing measurement](../snapshots/closing-measurement-2026-12-28/report.md) before it had found 0.9 % and 3.8 %, and the intervals of the two overlap.
- The overall share hides differences between the fields. Editors and translators are the weakest. The table gives the plain counts of the second measurement, not weighted to the bibliography (`fields` in [rates.json](../snapshots/second-measurement-2026-12-28/rates.json)).

| Field | Recorded | Wrong | Open to interpretation | Missing or incomplete |
|---|---:|---:|---:|---:|
| Title | 166 | 0 | 1 | 0 |
| Year | 165 | 1 | 0 | 0 |
| Place | 153 | 1 | 0 | 5 |
| Publisher | 85 | 0 | 1 | 1 |
| Translator | 50 | 1 | 2 | 6 |
| Editor | 17 | 1 | 0 | 3 |
| Edition | 25 | 0 | 2 | 1 |
| Extent | 64 | 1 | 0 | 4 |
| Language | 158 | 0 | 1 | 2 |

- The [blind audit of 24 December](../snapshots/data-review-2026-12-24/agent-audit.md) on 50 publications is an agent review as well.
- All readers were LLM agents, so a misreading they share stays invisible. No figure here is a scholarly validation.

## Current Wiki corpus metrics

Figures of the pipeline run of 29 December for the file that waits for its ingest, from the artifacts named in the table.

| Population | Current count | Source artifact |
|---|---:|---|
| Current source pages / canonical records | 6,725 / 6,725 | [quality-report.json](../data/output/quality-report.json), [census-report.json](../data/output/census-report.json) |
| Redirects / non-redirect frontend records | 1,538 / 5,187 | [quality-report.json](../data/output/quality-report.json) |
| Alternative titles that lead to an entry | 1,740 | `_meta.redirectCount` in [klawiter.json](../docs/data/klawiter.json), redirects and page labels that differ from the title read |
| Content bibliography entries (namespace 0) | 4,758 | [quality-report.json](../data/output/quality-report.json), [klawiter.json](../docs/data/klawiter.json) |
| Gate 1 works / editions / annotations | 463 / 2,130 / 2,130 (1 candidate work, 3 moved IDs) | [editions/manifest.json](../data/output/editions/manifest.json) |
| Confirmed / contested editions (Gate 1) | 0 / 1 | [editions/manifest.json](../data/output/editions/manifest.json) |
| Prioritized edition / reconciliation review cases | 370 / 946 | [editions/manifest.json](../data/output/editions/manifest.json), [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Publishable location / work / agent links (Gate 2) | 0 / 0 / 0 | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Proposed / contested reconciliation decisions | 481 / 17 (0 confirmed) | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Open authority / source-revision / edition claims | 17 / 10 / 1 | [reconciliation/manifest.json](../data/output/reconciliation/manifest.json) |
| Pages / publications / contributions in the publication layer | 2,806 / 5,433 / 16,069 (445 review flags) | `_meta.publicationCoverage` in [klawiter.json](../docs/data/klawiter.json) |
| Translation statements / print address citations | 3,007 (181 pages) / 177 (29 pages) | `_meta` in [klawiter.json](../docs/data/klawiter.json) |

The TEI holds more publications than the layer, because an edition page without a layer gives one publication from its flat record ([TEI profile](tei-profile.md#state-of-the-export)).

| Flat main-namespace field (4,758 content entries) | Populated | Coverage |
|---|---:|---:|
| Title (`name`) | 4,757 | 100.0% |
| Year (`datePublished`) | 4,411 | 92.7% |
| Language (`inLanguage`) | 4,560 | 95.8% |
| Place (`locationCreated`) | 4,071 | 85.6% |
| Publisher (`publisher`) | 2,048 | 43.0% |
| Numbered extent (`numberOfPages`) | 1,630 | 34.3% |
| Translator (`translator`) | 1,640 | 34.5% |

Known source limits remain unchanged:

- Four current pages lack text in the delivered dump; only page 2979 is bibliographic. Eight current pages are published from the compiler's last revision before a Redirect-fixer overwrite (`data/reconciliation/source-revision-decisions.json`). Deleted wiki titles absent from the current page table are excluded from version 1.0 ([Governance](governance.md#release-scope)).
- Two unresolved `See`-references (pages 679 and 7232) name titles no current page carries and stay open.
- Flat field coverage is not extraction recall or scholarly accuracy; flat fields left empty where no rule binds them to the described publication are gaps by rule ([Data](data.md)). `quality-report.json` counts ISO `inLanguage` (4,560) and still lists a key `languageCode` that is always 0, while `docs/data/klawiter.json` `_meta.fieldCoverage.language` counts the human label (`4,561`).

## Deferred strands (print, merge and local explorer)

Outside the active Wiki-only SZD delivery, the following local components remain verified in place and deferred per the 2026-12-18 operator decision:

- **Print strand (`data/print/`, gitignored)**: The print pipeline covers 2,877 PDF pages and 31,613 structured bibliographic objects across the three volumes; `pipeline/print_volumes/p14_gate.py --export` passes all checks including the field-aware leak scan over published data. Human review logs contain 0 effective decisions, so corpus-level field and concordance precision remain unmeasured ([Print pipeline](print-pipeline.md)).
- **Local joint TEI corpus and case 529**: The private joint Wiki/print TEI corpus (`data/print/derived/tei/joint/klawiter-wiki-print.xml`, 6,764 native identity proposals) and case 529, which the RDF explorer reads, remain local ([TEI profile](tei-profile.md#local-joint-research-corpus)).
- **Local RDF explorer and Rescue Tool**: The four-destination local explorer (`bestand.html`, `felder.html`, `netz.html`, `dashboard.html`) passes its data, smoke and density checks locally; operator acceptance of the explorer pages, the curation surface (C1) and the merged-bibliography identifier scheme remain deferred ([Plan](plan.md)).
