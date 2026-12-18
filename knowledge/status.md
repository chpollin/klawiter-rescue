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
updated: 2026-12-18
---

# Current project status

The Wiki build and the local print pipeline have executable checks. Joint curation has been exercised on one publication. Scholarly confirmation across the corpus, acceptance of the editorial interface and ingest into Stefan Zweig Digital remain open.

This snapshot records current evidence and its limits. [Plan](plan.md) owns milestones, [Governance](governance.md) owns acceptance, and [Journal](journal.md) records the work and received findings.

## Wiki-only SZD delivery candidate on 18 December 2026

Following the operator decision of 2026-12-18 to prepare a Wiki-only Stefan Zweig Digital delivery without a human verification round, the export, authority reconciliation and local SZD preflight reached a verified state while keeping provenance honest (`0` `#confirmed` statements):

- **Export completeness**: `pipeline/export_tei.py` has 0 pending D2 publication or contribution fields. All 4,758 content Wiki pages project to 5,054 `biblStruct` publications in `data/output/tei/klawiter-all.xml` (`sha256: 0f1ea485a0b0998b686efe2873c115e7b824f99062d5257d1376ddd799f68954`).
- **Frozen edition register**: `data/provenance/szd-edition-ids.json` freezes all 5,054 `SZDKLA.<page>.<n>` identifiers.
- **Authority links under two-agent consensus**: Two-agent-consensus reconciliation (`data/reconciliation/agent-decisions.json`, `location-decisions.json`, `work-decisions.json`) emits 7,373 external `@ref` links (`pubPlace`: 6,154; `persName`: 684; `publisher`: 534; `orgName`: 1) and 58 `sameWorkAs` work relations alongside 6,245 `describes` and 1,117 `seeAlso` relations. Review states remain unconfirmed (`#proposed`: 6,996; `#not-reviewed`: 96,924; `#contested`: 17; `#confirmed`: 0), and `publishable-links.json` stays at 0 confirmed links in Gate 2.
- **SZD preflight and sync**: `pipeline/szd_preflight.py` passed PID (`o:szd.klawiter`), `docs/schema/klawiter-tei.rng`, pinned TEI P5 (`tei_all`), unmodified `SZD-split/scripts/check_data.py` (0 findings on `SZDKLA.xml`), DE and EN HTML renders (`szd-klawiter.xsl`), and RDF projection (`szd-TORDF.xsl`, 5,054 manifestations). `klawiter-all.xml` is synced to `SZD-split/data/Klawiter/SZDKLA.xml`. GAMS Staging Cirilo ingest and read-back remain open.

## Verified status on 28 November 2026

| Strand | What has been shown | What remains open |
|---|---|---|
| Wiki | The JSON-LD census preserves all 6,725 current page identities. The source review checked 18 recorded deviations on 13 pages against the pinned SQL/BLOB dump. The current frontend sample passes all 70 field checks, and the rule-extraction sample passes all 100. Page 4133 remains an author page with a separately sourced dissertation publication. [Source review](../snapshots/semantic-source-review-2026-11-28.md), [Testing](testing.md#semantic-sample), [Census](../data/output/census-report.json) | Four current-page text bodies are absent from the delivered dump. These selected samples do not estimate corpus-wide accuracy. [Data and model](data.md#source-scope) |
| Print | The input inventory covers 2,877 PDF pages and the structure report counts 31,613 bibliographic objects. The non-space character counts of the parser input and line output agreed on every page. In the independent image pilot, the pipeline matched 252 of 265 Terra starts and 256 of 265 Sol starts on 48 evaluation pages. [Print validation](print-pipeline.md#pdf-verification-boundary), [Image pilot](print-pipeline.md#independent-image-comparison) | A visual check of Addendum II pages 147 and 564 showed incorrect glyph mapping in the imprint of the entry-212 witnesses. The full image comparison and a corpus-level estimate of field accuracy are open. The human review report records zero effective decisions. [Source review](../snapshots/semantic-source-review-2026-11-28.md#what-the-source-checks-establish) |
| Joint curation | Entry 212 has source-bound statements, proposed identities, a local decision journal and revision-matched JSON-LD and TEI exports. Trial decisions exercised correction, reload and stale-save rejection. The merge replay shows a split after withdrawal and blocks conflicting identity groups. [Review journal](data.md#local-review-journal), [Merge experiment](print-wiki-merge.md#local-merge-experiment) | The separate comparison page was judged unsuitable for editorial work. The field-centred alternative is a proposal. The regenerated local case graph fingerprints the current Wiki projection. The editorial journal still contains zero decisions. The published production join and stable group identifiers are open. [Design](design.md#local-review-for-entry-212) |
| Concordance | The local run proposes an edition identity for 3,538 of 30,137 eligible print objects (11.7%). The separate stratified agent pilot reviewed 90 objects and produced 48 review tasks. The handoff packages the evidence and provides a blank decision sheet with an import validator. In the group without an identity proposal, three of 30 blind searches found a plausible counterpart. In the group with one proposal, six of 30 readings gave a previously unproposed part-whole relationship. [Blind pilot](print-wiki-merge.md#blind-agent-pilot-for-publication-identity) | The agent pilot identifies classes of cases to check. It gives no estimate of corpus-wide precision or recall. A human review and a release decision remain open. [Measurement](print-wiki-merge.md#measurement) |
| Statistical exploration | The local analyses compute counts and denominators and use the same aggregates for figures. Year, place, publisher and extent are all present on 519 of 1,017 Wiki book pages (51.0%) and in 3,847 of 6,848 print book objects (56.2%). [Analysis contract](data.md#statistical-exploration) | The two counts use separate source populations. Field presence, agreement in selected pairs and scholarly correctness answer different questions. [Testing](testing.md#limits-of-what-is-asserted) |
| Delivery | The Wiki TEI is checked against the project profile and the pinned TEI P5 schema. The local SZD preflight builds the transfer file and checks the rendered publication category in both languages and the RDF publication inventory. The entry-212 projection exercises decision history and retains references to the print witnesses. [TEI profile](tei-profile.md#state-of-the-export) | The sample for profile acceptance, canonical propagation of released editorial decisions, identifiers and a tested staging ingest remain open. [Plan](plan.md#program-from-2026-10-30) |

## Delivery pilots verified on 29 November 2026

- The Wiki selection for entries 212, 54 and 5746 produces TEI and separate standards and search RDF. Edition identifiers, titles and years agree within the selected export. The standards graph includes the authority link for the translator in 212. [Edition pilot](tei-profile.md#registered-editions-and-selected-values)
- The separate roles pilot for entries 212, 11 and 2035 produces TEI and BIBFRAME/MARC Turtle. It exercises the two cover credits, distinct text and production roles and a documented SZD person IRI. Its proposed role readings and other local person identifiers have pilot scope. [Role pilot](tei-profile.md#role-pilot)
- These are local verification results. The GAMS Staging ingest and read-back, corpus editorial acceptance and the design choice for a broader roles export remain open. [Delivery checks](tei-profile.md#local-szd-preflight) [Discovery trials](specification.md#szd-discovery-trials)

The local 529 export validates the real Wiki and print witnesses, retention of the terminal print notation as an unresolved literal and the open assignment proposal. It produces equivalent Turtle and JSON-LD and a private IRI migration map. The SZD registry assignment, the publisher authority and the permanent curation namespace remain open. [Data model](data.md#source-bound-rdf-pilot) [Delivery boundary](tei-profile.md#local-case-529-and-the-szd-boundary)

The local explorer opens on a dashboard with a filter column and four linked panels and has deep pages for the holdings, the field route and the proposal network. Smoke tests, data tests and the density check pass, and an independent review recomputed the panel figures in several states without a numerical difference. The operator has accepted none of the pages yet, and the merge of the pages into four destinations that he decided is in progress. [Design](design.md#dashboard) [Explorer checks](testing.md#local-rdf-explorer)

## Data review on 29 November 2026

Four independent agent reviews asked whether the data are captured completely and correctly. Their readings are evidence and confirm nothing.

| Strand | Holds | Does not hold | Review |
|---|---|---|---|
| Wiki | every current page of the dump present once, slice hashes reproducible, no mojibake in any value | about one field judgement in twenty wrong in a stratified sample of 60 pages, worst for extent; page locators read as extents; headers outside the supported grammar on 90 pages; flat records that join two publications; some LLM values verbatim but the wrong thing | [wiki](../snapshots/data-review-2026-11-29/wiki.md) |
| Exports | completeness and value fidelity between projection, JSON-LD and TEI, no confirmed state or `sameAs` from an agent, valid and reproducible | LLM values unmarked in the flat JSON-LD; Zweig's historical studies without Zweig as author (doubted); contested places lost in the TEI by string equality; imprints missing in the edition graph; leak scope blind to published data | [exports](../snapshots/data-review-2026-11-29/exports.md) |
| Concordance | pairs and fans mostly right at the Wiki line | whole-page targets, over-general title keys, token counting and year pairing build the large component | local under `data/print/derived/reviews/2026-11-29/`, summary in [Merged bibliography](print-wiki-merge.md#agent-review-of-the-concordance-29-november) |
| Print | text and lines complete, entry boundaries right in the sample | glyph substitutions in the text layer of both addenda, damaged diacritics in the main volume PDF, entries without objects, sets and reprint lists as one object, bracketed imprints assigned to the wrong publication | local under `data/print/derived/reviews/2026-11-29/`, summary in [Print pipeline](print-pipeline.md#agent-review-of-29-november) |


## Promptotyping handoff on 29 November 2026

### Research workspace

Klawiter has two working surfaces. The loopback RDF Explorer supports corpus-level exploration. The Rescue Tool is the intended working surface for source comparison, editorial corrections and decisions about publication identity. The former individual record view remains reachable through its existing links. Browser observations stay in the browser or JSON download. The editorial journal records decisions.

The Explorer links the Wiki field matrix, extraction method and evidence, exact field patterns and the distribution and overlap of print proposals. Its book comparison adds a joint view of recorded publication periods and four fields across Wiki, the main volume, Addendum I and Addendum II. Selecting a period compares the four source populations with that period applied. Selecting a source shows its exact field patterns. An unknown year is its own category. The denominator belongs to each source, and Wiki pages and print objects retain their units. The source classification in print can depend on available imprint or extent evidence, so the comparison describes the projections. See [counting rules](data.md#book-comparison-in-the-explorer).

In the checked snapshot Addendum I has 465 of 681 classified book objects in 1980–1999. Of those, 335 have year, place, publisher and extent. The browser trial checked both scales, an unknown date, a zero-member selection, exact patterns and restoration through the URL. Open the [example](http://127.0.0.1:8774/?zeitraum=3&quelle=A1#quellenvergleich) after starting the [local explorer](../README.md#local-rdf-explorer).

### Local corpus and SZD delivery

The private TEI corpus joins the supplied structured Wiki and print inventories under one corpus root. It retains source files with checksums, separate bibliographic descriptions and stand-off proposals. The pinned TEI P5 validation, pointer checks and archive read-back passed. The local output is `data/print/derived/tei/joint/klawiter-wiki-print.xml` with its manifest. The joint XML and print-derived payloads stay in the ignored print tree. The separate Wiki-only candidate passed the local project schema, pinned TEI P5, PID and SZD data checks, both language renders and the RDF publication-inventory check. [Local corpus and staging scope](tei-profile.md#local-joint-research-corpus)

The corpus's 6,764 native identity proposals retain the exact print subject, Wiki publication or page target, rule and proposed state. The print gate passed and the review report has no effective decisions. Its rule authorisations need review against the current code fingerprints. A verified source reading and an accepted identity support different editorial decisions, as the 529 pilot demonstrates. [Model and record states](data.md#source-bound-rdf-pilot)

### Open work

The order of the remaining work stands in the proposed [route to version 1.0](plan.md#route-to-version-10-proposed-on-2026-11-29), and what waits for the operator in the Open section of the [Journal](journal.md). The data reviews of 29 November give the reading step its work, and two operator decisions block part of it.

## Historical data snapshot — 24 October 2026

The historical assessment from 24 October was approximately 6/10 as a completed scholarly research product. The snapshot follows commit 64cbaea of that date. Since 71a0fe0 every decision of an LLM agent is a proposal, so no link is published and no edition or claim is confirmed until a person or an exact rule decides, flat values no rule binds are gaps by rule, and 181 pages carry translation statements. 64cbaea dates every page by its first and last human revision, keeps a gap by rule apart from a source gap, resolves redirects in the main namespace and reports 74 broken ones in `data/output/unresolved-redirects.json`, and moves Gate 1 to algorithm 1.5, which takes page 3757 out of the multi-edition corpus. Earlier rounds stand in the [Journal](journal.md).

| Population | Result on 24 October | Evidence |
|---|---:|---|
| Current source pages / canonical records | 6,725 / 6,725 | [quality](../data/output/quality-report.json), [census](../data/output/census-report.json) |
| Redirects / frontend records | 1,538 / 5,187 | redirects from the [quality report](../data/output/quality-report.json); the frontend's `_meta.redirectCount` reads 1,517: the map merges title aliases, resolves in the main namespace only and leaves out the redirects whose target no current page carries, which the [unresolved-redirects report](../data/output/unresolved-redirects.json) lists with their kind |
| Bibliography entries visible in the interface | 4,758 | namespace 0, excluding redirects |
| Work / edition / source annotation nodes | 446 / 2,054 / 2,054 (and 1 candidate work) | [Gate 1 manifest](../data/output/editions/manifest.json) |
| Confirmed / proposed / contested editions | 0 / 2,053 / 1 | same manifest and graph |
| Prioritized edition / reconciliation review cases | 332 / 929 | [Gate 1](../data/output/editions/manifest.json), [Gate 2](../data/output/reconciliation/manifest.json) |
| Publishable location / work / agent links | 0 / 0 / 0 | [Gate 2 manifest](../data/output/reconciliation/manifest.json); the twenty places decided only by the test fixture are proposed again |
| Open authority / source-revision / edition claims | 17 / 10 / 1 | same manifest |
| Decided authority / edition claims | 0 / 0 | same manifest |
| Pages restored from before a Redirect fixer overwrite | 8 | `data/reconciliation/source-revision-decisions.json` |
| Unresolved See-references | 2 (pages 679, 7232) | [frontend dataset](../docs/data/klawiter.json) |
| Pages / publications / contributions in the publication layer | 1,665 / 3,273 / 13,884 | `_meta.publicationCoverage` in the [frontend dataset](../docs/data/klawiter.json), records under `docs/data/publications/` |
| Publication review flags (missing place / unresolved imprint / pagination) | 159 (68 / 65 / 26) | same field, `reviewFlags` per publication |

Four current pages lack text; only page 2979 is bibliographic. Earlier revisions, absent archived titles and uploaded image bytes are outside the current extracted content scope. The titles that the wiki recorded as deleted and that are absent from the current page table are excluded from version 1.0 ([Governance](governance.md#release-scope)). See [Data](data.md).

| Flat main-namespace field | Populated | Coverage |
|---|---:|---:|
| Year | 4,425 | 93.0% |
| Language code | 4,478 | 94.1% |
| Place | 3,749 | 78.8% |
| Publisher | 2,066 | 43.4% |
| Numbered extent | 2,335 | 49.1% |
| Translator | 1,743 | 36.6% |

In the evening of 23 October the fields fell further where values came from the wrong passage: publishers that were editor credits or prose, years from titles, glosses and life spans, page counts of later editions and LLM page counts without a source token, and translator credits from the translations section of German pages. Language rose because category languages now map through the vocabulary. These are corrections, not losses: a gap is a valid result, and a value from the wrong passage is not. Population is not extraction recall or accuracy. On 23 October translator rose because credit names with Latin Extended letters are read by rule, publisher fell because prose fragments are no longer read as labels and LLM values without a source occurrence are rejected, and extent changed on 119 pages because the earliest extent in the text wins over a later edition's. These flat values still describe one publication per page; the publication layer says which publication each fact belongs to, and 237 entries with an empty flat translator document a translation credit there. No flat publisher, place or translator value carries mojibake any more.

## Implementation evidence through October

- Complete source fixtures, exact semantic inventories and mutation tests prevent false green results from missing inputs, lost sample coverage or arbitrary title suffixes.
- Source-reviewed parser repairs, language code mappings and redirect-chain resolution are regenerated into the dependent artifacts.
- Nested edition-summary and contested source evidence survive RDF conversion; the vocabulary publishes the missing terms.
- Correction replay validates document shape, target IDs and actual timestamp order and refuses partial frontend persistence after batch failure.
- Missing-language and multiple-value filter handover, repeated queue listeners, mobile navigation, result headings and badge contrast are repaired.
- The CI reproduction contract now checks committed stable gate manifests and every referenced input/artifact, including previously omitted candidate/queue files.
- Project knowledge is consolidated by responsibility; stale completion claims, archive counts, patch semantics and CI claims are corrected.
- Publication- and contribution-scoped facts reach the frontend record for every page whose source carries a publication header, with roles, imprint, language, extent notation, contributions and per-field provenance bound to their own source slice. The four owner cases are covered by source-bound fixtures. The records live in per-page files under `docs/data/publications/`, so the main dataset stays at 2.1 megabytes gzipped.
- The flat publisher follows the publication imprint, a contribution credit is refused as a publisher, and enrichment values that arrived as a misreading of UTF-8 bytes are repaired or dropped, each repair carrying a field-scoped review hint.
- The Explore dashboard is implemented: linked entry/coverage counts, decade and language/type filters, year controls and entry preview. Map and Connections retain the shared selection; malformed date URLs and keyboard focus are covered.

## Work recorded in October

- Wiki data. The defect classes of the review round of 23 October are fixed at their root causes, each with a real-record test and an invariant over all records. Every content page states its wiki page kind and the print addresses its text cites. Under the operator principles of 24 October, flat fields that no rule binds to the described publication become gaps and decisions of LLM agents are proposals; the batch that implements both is committed (71a0fe0), and what remains of the milestone stands in [Plan](plan.md). Open received findings wait in the Open section of the [Journal](journal.md).
- Print strand. Every object and every apparatus item of the three volumes is a validated, span-bound record, exported locally as JSON-LD with one provenance chain per value, under a local gate. The measurement design is corrected and its samples are frozen while the review log is empty. No person has reviewed yet, so field correctness is unmeasured ([Print pipeline](print-pipeline.md), Structured objects). The concordance runs on two routes and is projected for the viewer with its claim states.
- Interfaces. The reader has Overview, Records and Documentation (increment 1, 53b9397). Records is the first cut of the record desk: one card component for wiki and print records with a visible provenance chain per value, print records only through the review server (cb13e6c); its browser review and remaining gaps are open in [Plan](plan.md). The local page check tool shows a PDF page beside every line and value read from it. The research coordinator builds the interface ([Governance](governance.md#roles)).
- Acceptance. What the operator accepts and decides is listed in [Governance](governance.md), What the operator accepts.

The verification history of each round stands in the [Journal](journal.md), the September closeout in its entry of 2026-09-05.

Browser QA passed at 320, 390 and 1440 pixels, with exact filter handover/reload, keyboard selection, year validation and no horizontal overflow or page errors. Independent review checked 120 real-corpus filter combinations and rechecked the corrected date/focus edge cases. See [validation details](../snapshots/evaluations/2026-09-05/validation.json) and [dashboard QA](../snapshots/evaluations/2026-09-05/dashboard-browser-qa.json). This is targeted evidence, not complete accessibility certification or a measured mobile performance budget.

## Work ahead

The work still to be done, in its order and with its exit conditions, lives in [Plan](plan.md).

The two remaining unresolved See-references name titles no current page carries and stay open. The Maria Stuart case showed that a technically resolved reference can still point to the wrong page, so a resolution rests on the source revision history, never on a guessed target.

The [five-case worksheet](../snapshots/evaluations/2026-09-05/owner-evaluation.md) records the responses to cases 1 to 4. Case 5, the operator's own research task on the interface, was withdrawn by the operator on 23 September and is not a release condition. The decisions of 22 and 23 September were taken under delegation and stay revisable; the release itself remains an acceptance decision.
