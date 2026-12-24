# Independent Blind Agent Audit of TEI Publications (2026-12-24)

This document records an independent two-agent blind audit (*Agentenprüfung*) of 50 publications from the Klawiter Stefan Zweig Bibliography TEI export (`data/output/tei/klawiter-all.xml`, built from commit `4854c75`). All ratings below are agent proposals based on reading the verbatim MediaWiki source text; they confirm nothing in the data and require human scholarly review for confirmation.

## Protocol and Sampling

The sample, exclusion rules and scoring rubric were fixed before any sampled page was read (`seed = 20261224`).

- Excluded pages: 388 pages used in rule development, unit or regression fixtures (`tests/test_sample_20.json`, `tests/wiki_ground_truth.json`, `tests/publication_cases.json`, `tests/record_sources.json`, `tests/wikidata_ground_truth.json`, `tests/test_contradiction_fixes.py`, `tests/test_uncaptured_fixes.py`, `tests/test_publication_title_rules.py`, `tests/test_record_invariants.py`, `tests/test_record_regressions.py`), all pages named in `snapshots/data-review-2026-11-29/wiki.md`, and the reconstructed 60-page sample drawn with `random.Random(20261129)`.
- Eligible fresh pools: 2,820 `edition-page`, 26 `work-hub`, 156 `author-page`, and 107 `other`/`undetermined` pages carrying at least one exported `SZDKLA.<page>.<n>` publication.
- Stratified sample: 50 distinct fresh pages (15 `edition-page`, 15 `work-hub`, 10 `author-page`, 10 `other`/`undetermined`), one publication chosen deterministically per page (350 field judgements across 7 fields).
- Blind reading: Two independent read-only subagents (`Blind Auditor A` and `Blind Auditor B`) received identical 10-item JSON chunks containing only the verbatim raw source text (plus the publication's `sourceSlice` where layered), page metadata (`pageTitle`, `categories`), and the exported TEI values. Neither auditor saw pipeline rules, audit flags or the other auditor's output.
- Scoring rubric: `correct` (populated and faithful to source wording for this publication, including verbatim source typos), `absent-correct` (empty and absent in source for this publication), `wrong` (populated but factually wrong, foreign-block, wrong entity type, or truncated), `missing` (empty despite an explicit unambiguous statement in source), `debatable` (genuinely ambiguous scope or wording), and `page-label` (for `title` only, when the wiki page label or disambiguator stands in place of a body title).
- Verification: Every non-`correct` rating and every inter-agent disagreement was checked by the coordinating agent against the verbatim raw source text.

## Inter-Agent Agreement

- Total field judgements: 350 (50 publications x 7 fields).
- Exact agreement: 344 / 350 (98.29%), Cohen's kappa = 0.958.
- Disagreements: 6 field judgements across 3 publications (`SZDKLA.5528.1` title, year, place, translator; `SZDKLA.1700.1` translator; `SZDKLA.2269.2` language). Every disagreement is a boundary judgement (`debatable` against `correct`, `absent-correct` or `wrong`), not a factual contradiction about what the source says.

## Per-Field Results (Agentenprüfung)

Confidence intervals are two-sided 95% Wilson intervals (`n = 50` per field). Consensus counts require both auditors to agree; conservative upper bounds count cases flagged by either auditor.

| Field | Wrong (consensus) | 95% Wilson CI (wrong) | Missing (consensus) | Wrong + Missing | 95% Wilson CI (wrong + missing) | Debatable (either) | Page-label |
|---|---:|---|---:|---:|---|---:|---:|
| title | 0 / 50 (0.0%)* | 0.0% – 7.1% | 0 / 50 (0.0%) | 0 / 50 (0.0%) | 0.0% – 7.1% | 1 | 2 |
| year | 0 / 50 (0.0%) | 0.0% – 7.1% | 0 / 50 (0.0%) | 0 / 50 (0.0%) | 0.0% – 7.1% | 1 | 0 |
| publisher | 2 / 50 (4.0%) | 1.1% – 13.5% | 0 / 50 (0.0%) | 2 / 50 (4.0%) | 1.1% – 13.5% | 0 | 0 |
| place | 2 / 50 (4.0%) | 1.1% – 13.5% | 3 / 50 (6.0%) | 5 / 50 (10.0%) | 4.3% – 21.4% | 1 | 0 |
| extent | 2 / 50 (4.0%) | 1.1% – 13.5% | 0 / 50 (0.0%) | 2 / 50 (4.0%) | 1.1% – 13.5% | 2 | 0 |
| translator | 1 / 50 (2.0%) | 0.4% – 10.5% | 1 / 50 (2.0%) | 2 / 50 (4.0%) | 1.1% – 13.5% | 3 | 0 |
| language | 0 / 50 (0.0%) | 0.0% – 7.1% | 5 / 50 (10.0%) | 5 / 50 (10.0%) | 4.3% – 21.4% | 1 | 0 |

*For `title`, Auditor A rated `SZDKLA.5528.1` as `wrong` (omits subtitle from body quote, using shorter `pageTitle`) while Auditor B rated it `debatable`. Two further flat records (`SZDKLA.5684.1`, `SZDKLA.6132.1`) carry documented wiki page labels (`Balzac, Honoré de / Spanish`, `Yifeng mosheng nüzi de laixin / Individual Story`).

### Aggregate Across Six Core Fields (Excluding Title, Comparable to 2026-11-29)

- Raw blind-packet consensus (as presented to the auditors): **7 / 300 = 2.33%** wrong (95% Wilson CI: **1.13% – 4.74%**), **9 / 300 = 3.00%** missing, combined **16 / 300 = 5.33%** (95% CI: **3.31% – 8.49%**).
- **Corrigendum after TEI/RDF verification (2026-12-24)**: Inspecting the exported TEI and RDF during root-cause remediation showed that the blind-packet extractor had two lookup omissions of its own (`monogr.find("textLang")` missed `<analytic>/<textLang>` on the four containerized entries `SZDKLA.323.1`, `2517.2`, `4490.1`, `5293.1`, and `monogr.find("imprint")` read only the first of three `<imprint>` elements on `SZDKLA.1700.1`). All six of those fields were already present and accurate in both `SZDKLA.xml` and `SZDKLA.rdf.xml`. Adjusting for those six packet artifacts yields the true pre-fix TEI rates on the 50 fresh publications: **5 / 300 = 1.67%** wrong (95% Wilson CI: **0.71% – 3.84%**), **5 / 300 = 1.67%** missing (95% CI: **0.71% – 3.84%**), combined **10 / 300 = 3.33%** (95% CI: **1.82% – 6.03%**).
- Debatable (either auditor): **8 / 300 = 2.67%**.
- **Follow-up remediation (2026-12-24)**: The five concrete parser defects confirmed in the fresh sample (`SZDKLA.792.2` `261p/(3)p.`, `SZDKLA.4490.1` `This is a review of`, `SZDKLA.3563.1` `Ring-Film [Wien] / Kammerspiel-Film [Hamburg]`, `SZDKLA.1660.1` `Source:` citation and `Translated and edited with a foreword by`, and the bonus `SZDKLA.323.1` `See:` container) were fixed at their reading rules with real-record tests in `tests/test_audit_2026_12_24_fixes.py`.

### Results by Stratum (Six Core Fields)

| Stratum | Publications | Field judgements | Wrong | Missing | Wrong + Missing | Debatable (either) |
|---|---:|---:|---:|---:|---:|---:|
| edition-page | 15 | 90 | 1 (1.1%) | 2 (2.2%) | 3 (3.3%) | 3 |
| work-hub | 15 | 90 | 2 (2.2%) | 1 (1.1%) | 3 (3.3%) | 2 |
| author-page | 10 | 60 | 3 (5.0%) | 4 (6.7%) | 7 (11.7%) | 2 |
| other-or-undetermined | 10 | 60 | 1 (1.7%) | 2 (3.3%) | 3 (5.0%) | 1 |
| All | 50 | 300 | 7 (2.3%) | 9 (3.0%) | 16 (5.3%) | 8 |

Compared with the 2026-11-29 review (`20 / 360 = 5.6%` to `6.1%` wrong, with `extent` wrong on 11 of 60 pages), factual field errors in this fresh sample dropped to **1.67%** pre-fix TEI wrong after the Corrigendum above (95% CI **0.71% – 3.84%**; `2.33%`, 95% CI `1.13% – 4.74%` on the raw blind packet), with zero page-locator extents and zero wrong years. Strata are unweighted; weighted corpus totals would lean closer to the `edition-page` rate because edition pages form the majority of the holding.

## Documented Defect Classes Found in the Fresh Sample

1. **Co-imprints with multiple `/` places or bracketed production places**: On `SZDKLA.3563.1` (`Ring-Film [Wien] / Kammerspiel-Film [Hamburg]`), the parser retained `[Wien]` inside the publisher string while dropping both places (fixed in `949eea4`). *Corrigendum on `SZDKLA.1700.1`*: the apparent loss of the second/third publishers and `Philadelphia` in the blind packet came from `monogr.find("imprint")` reading only the first of three `<imprint>` elements; `SZDKLA.xml` and `SZDKLA.rdf.xml` already emitted all three imprints and places.
2. **Inline `Source:` or `This is a review of ...:` citations inside a block**: On flat page `SZDKLA.1660.1`, `Frankfurt am Main` was read from `Source: Stefan Zweig. [[Auf Reisen]]... Frankfurt am Main: S. Fischer Verlag, 2004` rather than `Locarno: Armando Dadò Editore, 2009`, and `Translated and edited with a foreword by Mattia Montavani` was missed (fixed in `949eea4`). On `SZDKLA.4490.1`, the extent `78p.` and translator `Saḥar Sattālah` belonged to the reviewed book under `This is a review of ...:`, not to the newspaper review (fixed in `949eea4`).
3. **Malformed double-`p` unnumbered extent (`261p/(3)p.`)**: On `SZDKLA.792.2`, the no-dot extent rule read `261p` and dropped `/(3)p.` (fixed in `949eea4`).
4. **Missing language on South Slavic multi-category pages**: `SZDKLA.1854.1` carries three South Slavic categories (`Croatian`, `Serbian`, `Serbo-Croatian`) where automatic selection is intentionally withheld, although the body states `Translated into Serbo-Croatian by Vladislav Šarić`. *Corrigendum on `SZDKLA.323.1`, `2517.2`, `4490.1`, `5293.1`*: these four entries already carried their language in `<analytic>/<textLang>` in `SZDKLA.xml` and `SZDKLA.rdf.xml`; the blind packet missed them because it queried `monogr.find("textLang")` only.
5. **Missing container places**: `SZDKLA.2517.2` (`in ''The Observer'' [Dunkirk, N. Y.], 10 March 2013`, date without `[YYYY]` brackets) and `SZDKLA.6132.1` (`in"` typo before `<lst>`).
6. **Host-book extent/credit on foreword or preface entries (debatable scope)**: `SZDKLA.3224.1` (`72p.`) and `SZDKLA.5293.1` (`158/(2)p.`, translator credit) attach host-volume attributes to an analytic contribution.
7. **Bonus observation outside the 7 scored fields**: On `SZDKLA.323.1`, `containerTitle` was read from a `'''See:''' ... in ''Börsenblatt für den Deutschen Buchhandlung / Frankfurter Ausgabe''` reference after the book statement (fixed in `949eea4`).

## Recommended Selection for Human Cross-Check (10 Publications)

1. `SZDKLA.1660.1` (page 1660) — flat page with `Source:` citation (fixed in `949eea4`; verify `Locarno`, `Armando Dadò Editore`, `Mattia Montavani`).
2. `SZDKLA.1700.1` (page 1700) — auditor disagreement on `Nathan Haskell Dole` translator credit (*Corrigendum*: all three imprints and `Philadelphia` were already present in `SZDKLA.xml`).
3. `SZDKLA.3563.1` (page 3563) — film header `Ring-Film [Wien] / Kammerspiel-Film [Hamburg]` (fixed in `949eea4`; verify parallel co-imprint split).
4. `SZDKLA.4490.1` (page 4490) — Arabic review article inheriting extent `78p.` and translator from `This is a review of ...:` (fixed in `949eea4`).
5. `SZDKLA.792.2` (page 792) — `261p/(3)p.` extent (fixed in `949eea4`).
6. `SZDKLA.5528.1` (page 5528) — main inter-agent disagreement (4 fields: flat page listing three co-equal Spanish anthology printings and subtitle omitted by `pageTitle`).
7. `SZDKLA.3224.1` (page 3224) — scope judgement: should a foreword entry carry the host book's `72p.` extent or stay empty?
8. `SZDKLA.5293.1` (page 5293) — scope judgement: Esperanto preface entry carrying host book's `158/(2)p.` and translation credit.
9. `SZDKLA.1854.1` (page 1854) — South Slavic multi-category page with explicit body text `Translated into Serbo-Croatian`.
10. `SZDKLA.323.1` (page 323) — `See:` journal read as container (fixed in `949eea4`; *Corrigendum*: German language was already present in `<analytic>/<textLang>` in `SZDKLA.xml`).
