---
title: Journal
aliases: [work diary, sessions]
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: active
language: en
version: 0.6
tags: [journal]
created: 2026-03-29
updated: 2026-12-23
template:
  name: Vorlage Journal
  version: 0.6
  url: https://dhcraft.org/Promptotyping/promptotyping-document/journal
---

# Journal

## Open

Results that arrived from agents, sessions or research and still wait to be checked, integrated or rejected. Before using a point, check its source and its current target, integrate durable content into the responsible document, record the transition in a new entry below and remove the point. Accepted future work goes into [Plan](plan.md).

Deferred (outside the 2026-12-18 Wiki-only SZD delivery):

- Decision `E6` of the acceptance view (`pipeline/acceptance.py`, human content check on sample pages 212 and 3) has no recorded human reading; under the 2026-12-18 operator decision, the Wiki-only delivery proceeds via parallel multi-agent audits without a human verification round.
- Print-strand concordance and identifiers: the edition-versus-printing cases of the concordance review need a domain decision ([Merged bibliography](print-wiki-merge.md#agent-review-of-the-concordance-29-november); local review under `data/print/derived/reviews/2026-11-29/`). The 2026-10-24 identifier-scheme recommendation (opaque group identifier under a host-independent namespace, printed catalogue numbers as cited aliases, RISM precedent) remains deferred for the merged bibliography ([Merged bibliography](print-wiki-merge.md), Record model; [Plan](plan.md#m2-merged-and-accepted), Identifiers), while Wiki-only delivery uses the frozen `SZDKLA.<page>.<n>` register (`data/provenance/szd-edition-ids.json`).
- Print-strand leftover from a parallel session of 2026-11-29: `pipeline/print_volumes/curation_amok.py`, `pipeline/print_volumes/test_curation_amok.py` and one added line in `pipeline/print_volumes/conftest.py` (projecting competing Amok proposals to RDF) were secured unchanged in `e6cb3f4`; whether to keep them remains open under the deferred print strand. `.claude/launch.json` is local preview configuration and stays unversioned.
- Local RDF explorer acceptance: the four explorer destinations ([Design](design.md#local-rdf-explorer)), including the zoom of Bestand and the icon-led Vorschläge page, await the operator's acceptance one page at a time. Open design questions from the building agents (whole-page targets beside publications, multiple print objects per target, small Felder combinations remainder, overlapping print selection, initial timeline selection, Bestand search header, collapsible active filter lines, 60-entry pagination, small Wiki section names, tooltip-only class icons) and unchecked accessibility checks (200 percent zoom, contrast measurement, screen reader, touch, independent whole-explorer reader) remain open outside Wiki-only delivery.
- Proposed plan variant: the [route to version 1.0](plan.md#route-to-version-10-proposed-on-2026-11-29) awaits the operator's acceptance for the merged track, after which the superseded order of the milestones is harvested and removed.
- External session drafts: drafts from the 2026-10-30 session (`audit-pipeline/`, outside the repository) for the Promptotyping case study, chapter 3, DIA-XAI proposal (RQ3 to RQ5) and observation log await review as statement lists if still present there. Target: [Plan](plan.md#program-from-2026-10-30).

## Entries

### 2026-12-23 — The page of a searched name comes first

- Trigger: the review of the entry below. "Rilke, Rainer Maria" listed the first page of that name in fourteenth place and "Kleist, Heinrich von" in eighth, where the published search had them first.
- Found: several words are ranked by the longest of them, here the forename. Neither name has a page of its own, only sub-pages such as "Rilke, Rainer Maria / Essays".
- Changed: the page of a name in the form "Surname, Forename" comes first when the query is that name, otherwise its sub-pages.
- Rejected: the same rule for every title. "Amok" then listed nine translations of that title before the German edition.
- Also changed: a word is cut after a thousand letters, because a pattern of fifty thousand threw an error. The help says that the spellings are equal for whole words ([Frontend](frontend-architecture.md)).
- Evidence: a new case in `tests/search_logic.test.js` fails on the previous code. With every person title of the holding as a query, none stands lower than in the published search. Three do not come first in either, because a page with another spelling of the same name precedes them.

### 2026-12-23 — One word index for every spelling of a letter

- Trigger: an independent review of the two search corrections below. "Œuvres", "Strauß" and "Löffler" lost most of their hits against the published search when typed as the source spells them, "Kobenhavn" and "Swiatlowska" missed the source, "Verwirrung der Gefuehle" listed unrelated entries first, and a lone "ß" matched the placeholder of the second index.
- Found: the charset `latin:simple` takes combining marks off and leaves ß, œ, æ, ø, ł, đ and ı as they are. The second index held written-out forms of the source only and could not be ranked together with the first.
- Changed: `docs/js/app.js` keeps one index of the words of the holding and compares the typed word with all spellings of a letter ([Frontend](frontend-architecture.md)). FlexSearch and the second index are removed. The rank formula is the one FlexSearch used.
- Consequence: the published search also matched some other spellings of a name through its consonant folding. "Stephan" and "Tolstoy" now find only the entries that write the name so, and not "Stefan" or "Tolstoj".
- Evidence: in `tests/search_logic.test.js` each title word of the holding and every tenth title find exactly the entries of an independent word-start search. Three cases fail on the previous code. Against FlexSearch over a text with the special letters spelled out, the order of hits was the same for every compared word and title that does not also spell an umlaut word and has no apostrophe.

### 2026-12-23 — Written-out umlauts in the search

- Trigger: with the charset of the entry below, "Mueller" no longer found "Müller", the spelling of readers without an umlaut key.
- Found: written-out forms appended to the indexed text changed the order of hits for about a third of the title words compared, because FlexSearch ranks by the position of a word among all words of its text.
- Changed: `docs/js/app.js` keeps the written-out forms of words with ä, ö, ü or ß in a second index and appends its hits to the ranked ones ([Frontend](frontend-architecture.md)).
- Evidence: a new case in `tests/search_logic.test.js` fails on the previous code. Over the holding no compared title word loses a hit or changes its order, and no hit lacks the word. "Mueller" finds every entry of "Müller" except page 4849, which spells the name "Muller".

### 2026-12-23 — Search hits without the search term and the label of the batch export

- Trigger: an evaluation of the published page. A search for "Rilke" listed "Relgis, Eugen" first, and "Zettl" returned records of which none contained the word. The button "Export 171 as BibTeX" for Schachnovelle in German wrote 379 citations.
- Found: the FlexSearch charset `latin:advanced`, in use since `e520700`, folds consonants and digraphs beside diacritics. The export follows the documented rule of one citation per publication of each listed page ([Frontend](frontend-architecture.md#export)), so the label was wrong and the content was not.
- Changed: `docs/js/app.js` uses `latin:simple`, and the button, its question above a thousand entries and the documentation page say that all publications of the listed entries are exported. "Mueller" no longer finds "Müller", because the undocumented folding of "ue" went with the consonants.
- Evidence: two new cases in `tests/search_logic.test.js` fail on the previous code. Run over the holding, each of the 90 hits for "Rilke" contains the name. In Chromium at 1440, 1280 and 390 px "Zettl" shows the empty state, and the export still writes 379 citations.

### 2026-12-23 — New delivery file and the causes of the missing RDF

- Trigger: milestone D4. The public TEI predates the titles of `3db6252` and the corrected hosts and extents of `5bd3885`.
- Changed: exported the TEI in a fresh clone and placed it in `SZD-split` (`0c791927`). The comparison with the previous delivery shows 38 publications with changed values, namely 15 new titles, 18 removed hosts, six removed extents and the corrected extent of page 3353, where one publication can carry two of these. A further 108 publications on the same pages differ only in the numbers of their source segments. The footer now links the legal imprint of the provider as "Legal notice" beside the existing "Imprint", whose target `tests/routing_guard.test.js` fixes.
- Found, RDF: the public RDF equals, after canonicalization, the output of the older `szd-TORDF.xsl` (`gams-www` `bb9c6ee`, without a Klawiter template) for the public TEI. The stylesheet served now yields 5,054 manifestations from the same TEI. The object was created on 2026-12-19 at 08:08:51 UTC, the served stylesheet dates from 08:20:12 UTC, and the object was last modified at 08:32:58 UTC. The RDF was therefore generated with the older stylesheet, most likely before the new one was in place. A cached copy would explain it as well, and the public side cannot separate the two.
- Found, search: two causes add up. The empty RDF gives the index nothing to find, and the production query `query:szd.fulltext`, whose version dates from 2026-10-09, lacks the line `FROM <o:szd.klawiter>` that the template in `SZD-split/gams/query/` has. Regenerating the RDF alone would not make the bibliography searchable. A local replay of the final filter passes the 5,025 publications with a title and drops the 29 without one.
- Found, server: on 2026-12-23 between 14:35 and 14:43 UTC the full-text, person and repository queries answered HTTP 500 for every tested term. They fail in the GAMS component `queryToXML`, which the Klawiter object does not touch.
- Corrected: the entry of 2026-12-19 called the time of the served stylesheet unknown. Its `Last-Modified` header gives it.
- Not performed: the leak check of `p14_gate.py` without the print data, a comparison with the `gams-www` repository, whose GitLab server did not answer, and a live search.
- Evidence: in the fresh clone the full pipeline reproduced the same TEI, `verify_committed_evidence.py` matched both gate manifests, `acceptance.py` passed 21 of 21 checks, and the semantic suite, ruff and the format check passed. The regular suite failed only in the footer assertion of `routing_guard.test.js` against a first version of the footer; after the correction the tests touching interface, data projection and knowledge passed. The delivery results are tabulated in [Status](status.md#wiki-only-szd-delivery-on-23-december-2026), the operator's steps stand in [Plan](plan.md) under D4.

### 2026-12-19 — Publication scope and search readback

The parser now stops at review and excerpt headings when locating hosts and extents. A list following the main description can refer to a different volume. The change removed 18 unrelated hosts and six unrelated extents. Page 3353 now records seven unnumbered pages instead of the 63 pages of the book containing an excerpt. These changes affected 24 publications with stable source slices and identifiers. The source on page 4058 still includes the pagination of the individual volume.

The [reader](frontend-architecture.md#eil-curation-interface) exposes the publication title evidence even for a title matching the page heading. Measured publication values without a visible chain fell from 2,124 to 283. A full rebuild starting with the page parser removed the four obsolete numeric counts from the flat projection as well. Page 3353 records seven unnumbered pages in the publication layer. The flat field holds only numbered pages. The [preflight](../pipeline/README.md#comparing-szd-with-a-saved-export) now detects stale values even when identifiers and SHACL conform.

### 2026-12-19 — Source review and publication boundaries

The [card coverage test](testing.md) measures 15 additional publication values. On pages 999, 4129 and 4376 the new title matches the page heading. The public card suppresses the repeated title and its separate provenance disclosure. The measured baseline records these three gaps. The publication files and TEI retain the evidence.

The new opening-title rules supplied 15 of the 44 missing titles. The affected publication files changed only in title, producer and source spans. The local [review desk](frontend-architecture.md#eil-curation-interface) shows 29 remaining gaps and 63 structural findings. Two independent readings agree on 11 further strings. Seven have a unique match. Four cassette labels recur within their passages. No agent reading was recorded as a human decision.

The [AI correction pilot](tei-profile.md#ai-correction-pilot) separates the disputed title readings on pages 2521 and 4058 from proposed changes to the publisher and extent. The [audit](../pipeline/publication_audit.py) flagged 722 distinct publications for inspection across the full register. The public reader now loads an overview before the full dataset.

### 2026-12-19 — Local review of missing publication titles

The first [title queue](frontend-architecture.md#eil-curation-interface) contained 44 publications on 42 Wiki pages. Five agent readings had a unique literal match in the publication passage. On page 760 the heading “Volumes” separates the proposed title from the extracted publication block. It remains a source-boundary question. For page 4376 the title appears in plain text where the parser expects markup or quotation marks.

An isolated trial replayed a browser export through stage 05 for the Stockholm volume. The new title pointed to its source segment in TEI and appeared in the local RDF. The review queue fell to 43. No trial decision entered the release store in the working repository. The public bibliography and the operator’s GAMS object still require a separate release of any real corrections.

### 2026-12-19 — Loading the public reader

The public dataset matched the local file. The reader now preloads the dataset and displays a status until the record maps are ready. The [startup check](frontend-architecture.md#architecture) used delayed delivery on desktop and a mobile HTTP 503 followed by a keyboard retry. The requested page 4376 opened without a second request for the same attempt. An independent clean checkout reproduced the archived source inventory. On the laptop the raw files differed only in line endings and were left unchanged.

### 2026-12-19 — Wiki bibliography on production

The operator confirmed the direct ingest. The German and English views responded. The production TEI matched the SZD branch `gams-www-split` at `ab451ca5` after XML parsing and whitespace normalization. The saved production RDF response contained the fallback message and yielded no triples. The linked stylesheet already contained the Klawiter template. The time at which the server applied that stylesheet remains unknown.

The [read-back check](testing.md#szd-read-back) rejects this response. The local transform yielded 5,054 manifestations, all with search text and collection membership. SHACL passed. The 44 untitled publications on 42 pages would all fail the production query’s final filter in a local replay with the candidates supplied directly. The live query did not yet include the graph.

The source passage for `SZDKLA.4376.1` names the volume *Schack, Amok och andra noveller* before its contents. The edition title is empty in TEI. A page heading alone is insufficient evidence for a correction. Compare the individual publication against the passage and preserve the original source. [Plan](plan.md) records the remaining server work.

### 2026-12-18 — Wiki-only SZD delivery candidate, D2 completion, authority consensus and preflight

- Trigger: operator decision of 2026-12-18 to prepare a Wiki-only Stefan Zweig Digital delivery without a human verification round, using parallel multi-agent audits and two-agent consensus for authority links, keeping honest provenance (`0` `#confirmed` statements), and freezing the `SZDKLA.<page>.<n>` edition register.
- Changed:
  - Wiki extraction fixes: tightened parsing, page-kind classification, publication layer extraction, value-span binding and Wiki parser edge cases (`pipeline/03_parse_entries.py`, `pipeline/lib/page_kinds.py`, `pipeline/lib/patterns.py`, `pipeline/lib/publications.py`, `pipeline/lib/value_spans.py`, `pipeline/lib/wiki_parser.py`, `tests/test_audit_2026_12_18_fixes.py`, `tests/record_coverage_expected.json`), regenerated flat, edition, reconciliation and frontend outputs.
  - TEI D2 completion and `check_data.py` compatibility: completed all remaining D2 publication and contribution fields in `pipeline/export_tei.py`, `docs/schema/klawiter-tei.rng`, `pipeline/acceptance.py` and `pipeline/tei_mutations.py` (`0` pending publication or contribution fields in `FIELDS`). Removed `@from` and `@to` on contribution `<biblScope unit="page">` (retaining the exact page range as text content) so `klawiter-all.xml` passes unmodified `SZD-split/scripts/check_data.py` with `0` findings.
  - Frozen edition ID register: created `data/provenance/szd-edition-ids.json` freezing all `5,054` `SZDKLA.<page>.<n>` identifiers across all `4,758` content Wiki pages.
  - Two-agent-consensus authority links: recorded two-agent-consensus decisions in `data/reconciliation/agent-decisions.json` (58 decisions), `location-decisions.json` (382 decisions) and `work-decisions.json` (58 decisions) with registered producers in `pipeline/lib/producers.py`. The TEI export (`data/output/tei/klawiter-all.xml`, `sha256: 0f1ea485a0b0998b686efe2873c115e7b824f99062d5257d1376ddd799f68954`) emits `7,373` external `@ref` links (`pubPlace`: 6,154; `persName`: 684; `publisher`: 534; `orgName`: 1) and `58` `sameWorkAs` work relations alongside `6,245` `describes` and `1,117` `seeAlso` relations, while preserving honest review states (`#proposed`: 6,996; `#not-reviewed`: 96,924; `#contested`: 17; `#confirmed`: 0) and keeping Gate 2 `publishable-links.json` at `0` confirmed links.
  - SZD sync and documentation: copied `data/output/tei/klawiter-all.xml` to `SZD-split/data/Klawiter/SZDKLA.xml` and updated [Status](status.md) and [TEI profile](tei-profile.md).
  - Knowledge-base curation: recorded operator decisions `E5` and `E7` in `pipeline/data/acceptance-decisions.json` (leaving `E6` open), added the 2026-12-18 operator decision block to [Governance](governance.md#operator-principles), pruned resolved items from Open above, consolidated [Status](status.md) around the 2026-12-18 verified state with pointers to `snapshots/`, and marked D1–D3 completed and print/human-round tracks deferred in [Plan](plan.md).
- Evidence:
  - `python -m uv run python pipeline/szd_preflight.py`: passed all 18 TEI acceptance checks (`well-formed`, `ids-unique`, `header-title`, `header-provenance`, `source-text`, `pointers`, `segs-pointed`, `publications`, `values`, `producers`, `states`, `passages`, `work-relations`, `record-types`, `field-ledger`, `no-print-text`, `profile-schema`, `tei-all`), PID `o:szd.klawiter`, unmodified `SZD-split/scripts/check_data.py` (`0` findings), DE and EN HTML renders (`szd-klawiter.xsl`, `kla.essays.volumes.rumanian`, entry `SZDKLA.212.1`), and RDF projection (`szd-TORDF.xsl`, `5,054` manifestations, organizational translator probe on `SZDKLA.5746.1`) against `SZD-split@21da2dd` and `ZIMLAB/szd@2d95106`.
  - `python scripts/check_data.py` in `SZD-split` with synced `data/Klawiter/SZDKLA.xml`: exit `0`, `0` unexpected across `SZD-split` and `0` findings on `SZDKLA.xml`.
  - `python -m uv run pytest -q --require-test-inputs`: `1192 passed, 171 deselected, 3 xfailed`.
  - `python -m uv run pytest -q -m semantic --require-test-inputs`: `171 passed, 1195 deselected`.
  - `python -m uv run ruff check pipeline tests` and `ruff format --check pipeline tests`: clean (`171 files already formatted`).
  - `python -m uv run python pipeline/print_volumes/p14_gate.py --export`: `OK inputs`, `OK leaks`, `OK rebuild`, `OK validate`, `OK samples`, `OK export`, `OK gate`.
  - `git diff --check`: clean.

### 2026-12-16 — Decided 2026-11-29 data-review fixes (Batch A and Batch B)

- Trigger: operator decisions of 2026-11-29 (widened publication header grammar, Stefan Zweig as author and primary work type for Historical Studies) and the deterministic Wiki and export review findings ([Wiki review](../snapshots/data-review-2026-11-29/wiki.md), [Exports review](../snapshots/data-review-2026-11-29/exports.md)).
- Changed:
  - Flat JSON-LD provenance: added `klawiter:fieldProvenance` (`provenanceField`, `provenanceClass` in `{"regex", "llm"}`) in `pipeline/05_to_jsonld.py`, `pipeline/lib/vocabulary.py`, `docs/vocab/klawiter.ttl` and `data/schema/flat-shapes.ttl`, keeping `_provenance` in the frontend projection.
  - Historical Studies: set `schema:Book` beside `klawiter:HistoricalStudyEntry` and emitted `schema:author` = Stefan Zweig on all 535 `historical-study` entries (`pipeline/05_to_jsonld.py`, `pipeline/lib/vocabulary.py`, `docs/vocab/klawiter.ttl`); left `translation` and `film` rules untouched.
  - Widened bold year header grammar (Gate 1 algorithm 1.6): added `HEADER_YEAR` in `pipeline/lib/patterns.py` and `read_header_year` / `LEGACY_EDITION_HEADER_RE` / `legacy_id_mapping` in `pipeline/lib/editions.py`, allowed optional `schema:datePublished` beside required `klawiter:yearRaw` in `data/schema/work-edition-shapes.ttl`, and emitted `data/output/editions/id-mapping.json` from `pipeline/segment_editions.py` (463 works, 2,130 editions, 3 moved identifiers recorded with exact offsets and header lines).
  - Wiki reading fixes: dropped the `p. N`/`pp. N` locator fallback in `pipeline/lib/patterns.py` and bound headerless extents to `first_statement_span`; scoped flat `location` and `translator` to `first_publication_fields` on layer pages (`pipeline/lib/publications.py`, `pipeline/03_parse_entries.py`); added parenthesized-place support to `_LOOSE_IMPRINT_RE`; applied stage-03 checks (publication scoping, absence marks, italic periodical titles after `in`, `unbound_flat_fields`) in `pipeline/03b_llm_enrich.py` (frozen mode only, 231 merged LLM values); widened `find_explicit_language` to dramatic readings, repeated identical lines, bracketed notes and Mandarin (`cmn`); classified page 6415 (`Stefan Zweig Bibliography`) as `other` (`main-page`) without extracted publication fields (`pipeline/lib/page_kinds.py`, `pipeline/03_parse_entries.py`); kept `(N)p.` unnumbered and summed `&` multi-volume extents (`pipeline/lib/editions.py`, `pipeline/lib/publications.py`); documented stage-02 entity decoding and kasra stripping in [Pipeline architecture](pipeline-architecture.md#extraction-and-encoding).
  - Export and gate fixes: moved `body_imprint` into `pipeline/lib/editions.py` so Gate 1 carries the same body imprints as the publication layer; matched TEI layer review states against open reconciliation claims and place readings in `pipeline/export_tei.py` with independent claim-based expectations in `pipeline/acceptance.py` (`Tyresö, Sweden` on page 4269 now carries `ana="#contested"`); extended `pipeline/print_volumes/p14_gate.py` with a field-aware leak scan over `docs/data/`, `data/output/`, `data/provenance/` and `data/reconciliation/`.
  - Baselines and tests: added `tests/test_data_review_fixes.py`, updated `.github/baseline-metrics.json` and `tests/record_coverage_expected.json` with reviewed updates.
- Evidence: full production pipeline in default frozen mode (Gate 1 and Gate 2 SHACL, census, provenance, vocab, reconciliation validation), `pipeline/acceptance.py` (18/18 TEI export checks including `tei_all` and mutation suite), `p14_gate.py --export` (including field-aware published data leak scan), `pytest --require-test-inputs`, `pytest -m semantic --require-test-inputs`, `pytest pipeline/print_volumes`, `ruff check`, `ruff format --check`, `git diff --check`, `check_render.mjs`, `check_review.mjs`, and `pipeline/verify_committed_evidence.py`.

### 2026-12-12 Selection by bibliographic relation

An agent compared the complete bibliographic entries for [pages 3036 and 3678](data.md#selecting-printed-translations-by-work-and-page) in `docs/data/klawiter.json` with the SZD title matches and the review dated 2026-12-11. The example distinguishes a translation from a film adaptation. All decisions and source data remain unchanged.

### 2026-12-12 Publication scope in entry 6769

Checked the field selectors against the bibliographic text. The [worked example](data.md#interview-and-commentary-in-entry-6769) separates the newspaper citation from the later edition and commentary. The README links to the comparison. The newspaper and manuscript still need comparison. No source or derived records changed.

### 2026-12-11 Checking a publication against a letter

- The README now uses [wiki record 152](https://chpollin.github.io/klawiter-rescue/#entry=152) to distinguish a page link from an edition identification. The public route resolves a source page ID. In `docs/data/klawiter.json`, record 152 lists several years. No publication link was adjudicated.

### 2026-11-29 — Operator decisions and controlled stop

- Decided by the operator: the header grammar widens, and the historical studies name Zweig as author ([Governance](governance.md#what-the-operator-accepts)).
- Changed: the implementation agent was stopped at the operator's request to end the session. Its partial work was set aside in a named stash, and the working tree was returned to the recorded decisions, so no unverified change is committed.

### 2026-11-29 — Push and session close

- Changed: the operator had the work of the session pushed to origin. Before the push the main session checked that it changes nothing under `docs/` and ran the leak check of `p14_gate.py` over every file it carries, without a finding. The Klawiter entry of ACTIVE-WORK in the vault was rewritten on the operator's instruction with the two open decisions, and the push and the explorer work stand in the vault's Erledigt-Log. Both vault files also carry changes of another session and stay uncommitted for a vault session.
- Evidence: `origin/main` equals the local `main` after the push, and `analyze_vault.py --check` reports nothing for the Klawiter entry.

### 2026-11-29 — Zoom into the collections and a quieter proposal page

- Trigger: the operator asked for a real zoom into the collections, a compact filter column, the legend in the map, and far less text on Vorschläge.
- Changed: two agents on separate files. Bestand zooms in three levels with a breadcrumb, history and the zoom in the address, carries its colour key in the colouring control and draws a filter column of one line per dimension. Vorschläge shows one total, an icon key and the figure, labels classes by icons and opens the causes of the large group as a panel that fills the disc.
- Evidence: on one rebuilt server all seven smoke tests passed and the density check passed for the four destinations and the zoomed section at both sizes. The words of Vorschläge at rest fell to about a quarter. A leak check over every changed explorer and test file found no run of print words. Each agent had a fresh reader who answered the page's question.
- Not carried out: touch pinch on a device, 200 percent zoom, a screen reader.

### 2026-11-29 — Explorer merged into four destinations, session handoff

- Trigger: the operator's decision to merge the explorer pages, and his request to refactor, curate and close the session in a controlled way.
- Changed: three agents built the merge in parallel on separate files. Bestand uses the selection core and filter column of the dashboard, and the unit detail shows the publication timeline of a Wiki page. Felder joins the field route with the combinations and the source comparison of the former overview page. Vorschläge counts in print objects and Wiki pages and cuts the large group into strips by Wiki page. The main session set the navigation to four entries, turned the works page into a forwarding page, removed the works script and stylesheet and the stylesheet rules of the retired overview page, and brought Design, Frontend architecture, Data, Testing and the README to the merged state.
- Found by the proposal agent and kept: clean pairs are most groups but only about a fifth of the proposed print objects, and the large group holds about half of them. This corrects the expectation in the brief that most print objects are clean pairs.
- Evidence: on one rebuilt server all seven smoke tests passed, the four explorer data tests passed, the density check passed for the four destinations at both sizes, and `node --check`, ruff and the format check were clean. The project checks of CLAUDE.md ran before the commit.
- Not carried out: an independent reader of the merged explorer as a whole, zoom, contrast and screen reader checks, grounding of the knowledge against outside sources.

### 2026-11-29 — Data review and curation of the knowledge base

- Trigger: the operator asked whether all data are captured correctly and commissioned critical data reviews, then asked to curate and distil.
- Found: four agent reviews with their own seeded samples outside the held-out material. The Wiki is complete and about one field judgement in twenty is wrong in the sample, with systematic causes in the extent reader, the header grammar and the binding of place and translator. The exports are complete and faithful to each other, and the flat JSON-LD leaves LLM values unmarked. The concordance's large component comes from whole-page targets and over-general title keys. The print review was still running.
- Checked by the main session: the extent fallback in `find_page_count` and page 4183, the joined record of page 6493, the year of page 6415, the missing LLM mark on page 212 in the flat JSON-LD, the author rule in `05_to_jsonld.py` and pages 892 and 2987, the page-target fallback and the title key in `p07_concordance.py`, the share of whole-page targets and the print objects titled only with the author's name. The two versioned review files contain no run of print words (leak function of `p14_gate.py`).
- Corrected (curation against the project): the author rule and the extent statement in [Data](data.md#flat-compatibility-model), the provenance gap of the flat JSON-LD in [Data](data.md#provenance-and-review-scope), the export fault in [TEI profile](tei-profile.md#open), two limits in [Testing](testing.md#limits-of-what-is-asserted), the explorer state and a review table in [Status](status.md#data-review-on-29-november-2026).
- Distilled: the concordance mechanism into [Merged bibliography](print-wiki-merge.md#agent-review-of-the-concordance-29-november), the review work into step 2 of the [route](plan.md#route-to-version-10-proposed-on-2026-11-29), the operator's two decisions into Open.
- Not carried out: grounding against outside sources, and a fresh-context review of the knowledge documents themselves.
- Print review, integrated after its arrival the same day: text and lines complete, the glyph substitutions of the addenda regular and repairable, objects and imprints incomplete where entries hold sets, lists and brackets. The main session reproduced the count of entries without an object and the excess of substitution glyphs in the addenda over the main volume. [Print pipeline](print-pipeline.md#agent-review-of-29-november)

### 2026-11-29 — Dashboard and revised deep pages

- The operator reviewed the five pages, asked for one dashboard without scrolling and gave feedback on each page, recorded in [Design](design.md#operator-feedback). A foundation agent built the dashboard with its selection core, the panel contract, the holdings and time panels and the unit dialog. Two agents then built the field route panel and the proposal panel in parallel and revised their deep pages, and the main session revised the holdings map. [Counting](data.md#dashboard-in-the-explorer) [Design](design.md#dashboard) [Modules](frontend-architecture.md#local-rdf-explorer)
- Checked by the main session on one rebuilt server: all seven smoke tests, the density check of the dashboard with four panels at both sizes, and the fit at laptop size. One smoke test failed once because a redraw on resize dropped the keyboard focus on the field route page, which is fixed. Neither panel agent had measured the dashboard with the other panel present.
- The [route to version 1.0](plan.md#route-to-version-10-proposed-on-2026-11-29) was written on the operator's request (`371914b`).

### 2026-11-29 — Proposal network, field route and works page

- The operator asked to have the further views built by delegated agents and to accept the pages one at a time afterwards. Three agents built `netz.html`, `felder.html` and `werke.html`, each with its own build module, script, stylesheet, data test and smoke test. The main session added the module hook (`56b5903`), the shared navigation and the documentation. [Counting](data.md#proposal-network-in-the-explorer) [Design](design.md#proposal-network-page) [Modules](frontend-architecture.md#local-rdf-explorer)
- Checked by the main session: the agents stayed inside their files, the four data tests and the four smoke tests passed against one server, and the reported totals agree with the counts of the holdings index (valued pairs per producer, pages and publications of the layer, print objects by number of targets). The largest component has as many members as the component the merge experiment of 2026-11-28 reported.
- Observations for the review of the data: one component holds about half of all print objects with a proposal and spans several hundred Wiki pages. Most field values that do not reach the TEI stand on pages that give no publication there. The page with the most publications has no print proposal.

### 2026-11-29 — Holdings page of the explorer

- The operator asked for interactive views of the whole stock that follow from the data and, after the first cut, for a page of its own with combinable criteria. The explorer now has `bestand.html`, with one cell per Wiki content page and per print object, criteria counted per source, colouring and arrangement by criterion, a pulled-together selection, the source text of a unit with its located values and the proposed print links. [Counting](data.md#holdings-map-in-the-explorer) [Design](design.md#holdings-page) [Routes](frontend-architecture.md#local-rdf-explorer)
- Verified: the cell test reconciles the units with the overview counts and checks the Amok proposals, and the browser smoke test passed against the running explorer in Edge at the wide and the narrow size. The project checks ran before the commit.
- The interface plan was not presented before the build, on the operator's instruction to build and let him choose. The first-reader test of the show gate did not run.

### 2026-11-29 — In-browser source comparison and handoff

The Explorer now compares field patterns and recorded appearance years for Wiki book pages and each print volume. The scoped joint counts reconcile with the prior statistical analysis. The tested filter links period and source to visible counts and exact patterns, including unknown years and empty groups. The [handoff](status.md#promptotyping-handoff-on-29-november-2026) consolidates this session's verification and open work.

### 2026-11-29 — Local Wiki and print TEI corpus

- Built and validated one local TEI corpus from the current Wiki and structured print inputs. The native descriptions cover the Wiki content pages, print objects, apparatus and distinct print record anchors. Embedded snapshots preserve the supplied inputs, including the structural Wiki records and all concordance predicate types. Stand-off identity proposals retain their source scope, original claim ID, matching rule and proposed state. [Export profile](tei-profile.md#local-joint-research-corpus)
- Recomputed the statistical exploration, the merge experiment and the print gate with deterministic JSON-LD export. The review report has no effective decisions. Its prior rule-class authorisations are invalid for the current code fingerprints. The integrated editorial round and identifier acceptance remain open under [M2](plan.md#m2-merged-and-accepted).
- The separate Wiki-only SZD preflight passed locally with the full publication inventory, both language renders and the RDF projection. GAMS Staging and read-back remain separate from the local corpus.

### 2026-11-29 — Wiki reach and field patterns

The combinations table now encodes presence in aligned field columns. A second chart compares the reach of print proposals by Wiki page function. In the verified snapshot, 170 Wiki edition pages occur in both proposed-target groups. The chart shows the intersection once and retains the full Wiki denominator for comparison. Selecting a bar changes the page function used by the heatmap and the other analyses. Aggregate tests reconcile the segments against the existing filter populations.

### 2026-11-29 — Exact field combinations in the Explorer

The active print selection now shows its Wiki page count alongside the full Wiki content population. The optional combinations view groups pages by their complete pattern of occupied fields. Filtering by the active field narrows the list and preserves its denominator. The [counting rules](data.md#rdf-explorer-counting-rules) define both the partition and its percentages. The aggregate tests verify that the partition reproduces every matrix numerator and denominator.

### 2026-11-29 — Aggregate RDF explorer and knowledge reconciliation

- Decision: the RDF explorer is for Distant Reading. Record-level comparison, correction and export are requirements for the Rescue Tool. The earlier individual-record prototype remains reachable through its existing links.
- Implementation: `29deb52` introduced the aggregate view. `1ebe9f8` introduced the wide desktop composition, mobile field selection and labelled provenance scales. The prepared snapshot serves the visuals locally.
- Verification: in the local snapshot used for this browser trial, 1,092 print objects had multiple proposed Wiki targets. The selection reached 747 distinct Wiki content pages. Of 453 edition pages, 352 had a publisher value, with 328 rule-based values and 24 LLM additions. The recorded selection, both provenance scales and the full mobile matrix were exercised. The project checks passed with the existing expected failures.
- Knowledge curation against the project: the [specification](specification.md#aggregate-exploration-and-editorial-review) assigns each research task to its surface. The [data profile](data.md#rdf-explorer-counting-rules), [design](design.md#local-rdf-explorer), [architecture](frontend-architecture.md#local-rdf-explorer) and [tests](testing.md#local-rdf-explorer) document the behaviour of code at `1ebe9f8` and its local exports. An independent read-only review checked the tool boundaries, the join and counting logic, and the difference between the flat 529 place field and the scoped pilot. The latter distinction was verified against both local exports.

### 2026-11-29 — Local RDF explorer

The local explorer connects distinct Wiki page counts to field triples and their source-bound curation graph for 529. The browser keeps mapping observations with the selected page, property and snapshot identifiers. Source pointers, local use and the documentable limits of the view are described in the [README](../README.md#local-rdf-explorer). A browser check followed the translator cell through both witnesses and recovered a trial note after reloading.

### 2026-11-29 — Source-bound RDF case 529

- Built a local projection for the Wiki and print witnesses, their independently described editions and their source-backed translation credits. It uses SKOS for the original Wiki category and PROV for the machine-generated publication match. Both serializations implement the same graph, and an IRI migration map preserves the previous export identifiers.
- Kept the unresolved print notation literal. No review event, SZD organisation match for the publisher or registry entry for the edition was created. The [data model](data.md#source-bound-rdf-pilot), [merge profile](print-wiki-merge.md#rdf-proposals-and-provenance) and [local command](../pipeline/README.md#local-rdf-case-529) record the implementation and the rights boundary.

### 2026-11-29 — Cataloguing boundaries and role projections

- Curated the model and delivery documents against the pilot code, the Wiki passages and the cited cataloguing and RDF specifications. The [data model](data.md#manifestation-and-impression) records the distinction between a reprint statement, a documented manifestation and a particular exemplar. The 1910 impression of entry 11 remains a scoped reading.
- Recorded the operator-authorised authority link for 212 and the implemented TEI-to-BIBFRAME projection for 212, 11 and 2035. A direct role property and a provenance-bearing contribution are documented as export options where the requirements differ. The suggested SZDO property and intended discovery trials remain proposed.
- An independent read-only review compared the pilot files with their projections, tests and shapes. Corrected the account of the checks. Per-graph SHACL conformance, comparison with TEI, parity of selected fields between graphs, source validation and actual staging ingest have separate evidence. [TEI profile](tei-profile.md#registered-editions-and-selected-values) [Testing](testing.md#limits-of-what-is-asserted).

### 2026-11-29 — Separate standards and search RDF files

- The operator chose a separate LRM and Dublin Core graph for reuse. The SZDO and GAMS search graph is the output of the existing transformation. Both files use the same selected TEI. Each is validated against its own SHACL profile, and a comparison checks their edition identifiers, titles and publication years. [TEI profile](tei-profile.md#registered-editions-and-selected-values)

### 2026-11-29 — Standard bibliographic terms in the SZD pilot

- The operator approved using the official IFLA LRM manifestation class and Dublin Core title and issuance date alongside the existing SZDO search statements. Both vocabulary views now come from the same pilot TEI. SHACL checks graph conformance, and a graph comparison checks the retained search statements against the original SZD transform. [TEI profile](tei-profile.md#registered-editions-and-selected-values)

### 2026-11-29 — Registered editions and shared SZD selection

- The operator approved an edition-ID register and a Wiki-only delivery pilot for pages 212, 54 and 5746. The pilot persists one release selection, builds the TEI from it and runs SZD's RDF transform on that exact TEI. Source and delivery checks remain in [Testing](testing.md).
- Page 54 exercises stable IDs across reordered source blocks. Page 5746 exercises the organisation translator. Entry 212 uses a read-only journal for the Wiki selection while print proposals remain in the local comparison. A scratch-journal change from 1996 to 1997 reached both formats under the same identifier. The live review journal stayed empty. The [TEI profile](tei-profile.md#registered-editions-and-selected-values) records the mapping and the release boundary.

### 2026-11-29 — SZD identifier and SHACL for entry 212

- The local graph names the edition with the identifier emitted by the SZD RDF transform. Its readings still cite the Wiki revision or a print witness. The print identity claims remain proposed.
- Extraction methods and review statuses now have controlled IRIs. The case's SHACL shapes run during graph assembly and before a review is stored. Corrected readings retain their original reading and source selector and refer to the editorial review plan. [Data model](data.md#joint-provenance-case-for-entry-212)

### 2026-11-28 — Source correction and delivery checks

- The source-backed dissertation on Wiki page 4133 became a publication linked to the author page. The publication preserves the title, year, extent and source spans, and the university stays in the thesis note. The production rebuild changed only this record in the frontend projection. The separate semantic sample now has zero retained mismatches.
- The local entry-212 case was rebuilt against the current Wiki projection and checked against its JSON-LD and TEI contracts. Its editorial journal is empty. The blind-identity handoff packages the diagnostic cases and validates responses against their run and scoped target evidence. A reviewer can add a counterpart found on a Wiki page using a citation checked against the frozen source. The print rights check now covers tests, with explicit checksums for verified Wiki overlaps.
- The local SZD preflight builds a Wiki-only TEI candidate and checks its schemas, source invariants, both locale renders and RDF inventory. The presentation companion change `75e418c` preserves the explicit organisational translator of Wiki page 5746 in HTML and RDF. [TEI profile](tei-profile.md#local-szd-preflight)

### 2026-11-28 — Dataset measurements and push preparation

- The operator asked to curate, commit and push the Klawiter work. Curation against the project updated [Status](status.md), [Data](data.md), [Testing](testing.md) and the [print verification boundary](print-pipeline.md#pdf-verification-boundary) from the current reports and executable calculations.
- The status distinguishes source census, rendered PDF comparison, four-field book coverage and edition identity proposals. It records the merge replay and the blind review queue and points to the remaining human assessment. The PDF documentation now states the exact non-space-count comparison.
- The inspected local pilot inputs and results remain in the ignored print directory. The public build uses the Wiki projection and the release boundary recorded in [Governance](governance.md#release-scope).

### 2026-11-28 — Blind review of proposed print and Wiki identities

- Three agents independently read the rendered print pages and searched the Wiki without the p07 candidates. The draw froze 90 objects, ten per volume and candidate-count group, outside the earlier examples and evaluation samples. The report locates every cited Wiki excerpt after punctuation normalization.
- Three of the 30 objects without an identity candidate had a plausible counterpart in the blind readings, including the Shanghai reprint of 1954 on Addendum II PDF page 527 and Wiki publication 1206-1954-a. Six of the 30 objects with exactly one identity candidate were read as previously unproposed directed part-whole links. For Band I, PDF page 429 and Wiki page 6796 distinguish the whole catalogue from its preface.
- The audit produced a local queue of 48 proposed review actions. Publication scope, identity and part-whole direction have separate actions. Addendum I PDF page 76 relates series 9524 to a later printing than the one described by the scoped Wiki record. Use separate development examples for any parser or matching change.
- The [commands](../pipeline/README.md#blind-comparison-of-proposed-publication-identities) regenerate the trial report and metrics. The results describe this balanced agent pilot. The human concordance review and editorial decisions remain separate.

### 2026-11-28 — Merge experiment across Klawiter sources

- Three independent source checks covered candidates within a source, publication identity across sources and directed containment. The [merge experiment](print-wiki-merge.md#local-merge-experiment) records the resulting safeguards and evidence model.
- The strict blocking rule returned 89 Wiki and 249 print candidate groups. Wiki pages 353 and 2796 contain competing extent and language readings for their 1998 publication. Print records A1/G/141 and A1/G/142 share the four blocking fields and describe different titled objects. The strict rule still needs case review.
- The concordance has 5,839 distinct proposed identity pairs. Transitive closure over these candidates produces a component of 2,561 possible members. The Amok case shows the mechanism, since the same print object would join Wiki editions from 1950 and 1956. The replay blocks that component.
- Entry 212 demonstrates a three-member trial group and its replay after withdrawal of one candidate. The directed contribution-to-anthology example in claim `30ae5bd47d418e37` stays outside grouping. The local report pins the inputs and preserves each claim identifier. The replay creates no editorial decision.

### 2026-11-28 — Blind image comparison of print entry starts

- The operator commissioned the image pilot after the entry-212 discussion. The draw froze 12 calibration targets and 48 separate evaluation targets, with 16 evaluation pages per band and no overlap with either earlier benchmark. GPT-6.1 Terra and GPT-6.2 Sol read all targets independently. A third image reading inspected the nine pages with at least one unmatched clear start and two control pages.
- The frozen automatic comparison linked 260 of the 265 clear starts each image reader marked. It linked 252 Terra starts and 256 Sol starts to the 261 parser starts. The unmatched starts include alignment ambiguities and differing definitions of what counts as an entry. These counts describe the diagnostic sample.
- Verified examples distinguish three remedies. Band I, PDF page 256 has a printed citation at G 818 that p03 preserved as a reference. On PDF page 348, p03 promoted an internal reprint line to a start. Addendum II PDF page 1396 shows two numbered symposium entries held in the apparatus. Including that section in the bibliographic entry inventory remains a scope decision.
- The [protocol](print-pipeline.md#independent-image-comparison) and [commands](../pipeline/README.md#image-comparison-of-print-entry-boundaries) document the local run. Under the ignored image-pilot directory, the frozen manifest, reader files, adjudication, page counts, discrepancy report, directional ratios and input hashes retain the evidence. The comparison makes no editorial confirmations.

### 2026-11-28 — Evidence and acceptance after the entry-212 trial

- Trigger: The operator asked to curate and distil the recent source review, statistical exploration and joint curation trial.
- Found: The October status and delivery wording omitted the checked local export. The operator judged the separate comparison page unsuitable as an editorial workspace. The saved local trial graph fingerprints the earlier Wiki projection, and its journal has no saved decisions.
- Changed: [Status](status.md) now records the current evidence. [Plan](plan.md) keeps the delivery checks and dates its working-mode snapshot. [Data and model](data.md), [Testing](testing.md) and [Print pipeline](print-pipeline.md) distinguish text-layer verification, visual reading and scholarly confirmation. [Design](design.md#proposed-field-centred-review) and [Specification](specification.md#t4-print-and-wiki-side-by-side) record the proposed review route and its acceptance case. The three documentation discrepancies raised in Open on 16 November are settled.
- Evidence: [Wiki semantic source review](../snapshots/semantic-source-review-2026-11-28.md), the exact mismatch inventories, the local print reports and the case graph fingerprint checked against the current Wiki projection.

### 2026-11-28 — Wiki source review of the semantic diagnostics

- Trigger: The operator commissioned a source review and correction of the remaining recorded semantic deviations.
- Changed: Locator forms and correspondence dates are kept out of the flat publication fields, film language can be read from an explicit line, and title and responsibility rules retain the source words in the proper scope. The literal spelling of one imprint supersedes the previous cross-revision oracle.
- Open: The flat expectations for the dissertation on page 4133 still mix the dissertation with the author page and infer an imprint place from the institution name. The complete [source review](../snapshots/semantic-source-review-2026-11-28.md) separates these judgments.

### 2026-11-28 — Reproducible statistical exploration

- Trigger: The operator asked for measured aggregates as CSV and compact statistical plots as PDF.
- Changed: The local command calculates once and renders both formats from those aggregates. The publication-pair comparison now returns its selected page IDs to the analysis without changing its existing reports. The [data contract](data.md#statistical-exploration) records the units, selection boundaries and coverage.

### 2026-11-28 — Local review for entry 212

- Trigger: The operator commissioned a local comparison and decision form for the three readings.
- Changed: The field selector compares individual statements and the two proposed identities. Exact source marks resolve against the wiki or a print record, including an inherited heading. A fingerprinted SQLite journal records the local decisions. Each save validates both exports before committing, and stale decisions cannot replace the current revision.
- Evidence: Browser trials use a separate journal. They exercise wiki and print corrections, rendering of both witnesses, identity acceptance and rejection, persisted revisions and the JSON-LD and TEI projections. [Local review journal](data.md#local-review-journal) documents how to start the application and what the exports contain.

### 2026-11-28 — Shared provenance for entry 212

- Trigger: The operator commissioned the wiki reading and both Addendum II counterparts as one local JSON-LD case and asked to see its TEI projection.
- Changed: The graph relates comparable statements to exact source selectors and producer plans. The named print graphs retain all native values, including their inherited heading context. The actual wiki place proposal, the two print identity proposals and the technical validation evidence have explicit scope. The TEI exporter now accepts resolved inputs, which the trial reads from the saved graph.
- Evidence: The case query returns three individually sourced extents of 248 pages. The local TEI passed the project RELAX NG profile and the pinned tei_all schema, and its bytes match the established one-page local export. The projection rejects a changed source selector. [Joint provenance case](data.md#joint-provenance-case-for-entry-212) records the command and the output paths.

### 2026-11-28 — Source corrections for the joint curation workflow

- Trigger: The operator commissioned one local workspace for the wiki and the three print volumes, with field decisions, source reconciliation and provenance-bearing TEI for Stefan Zweig Digital. [Plan](plan.md#unified-curation-and-reviewed-delivery) holds the scope.
- Changed: The publication reader binds a credit to its publication even when the translation statement names an intermediary edition before the translator. The regression covers the exact name and label passages on wiki page 4426. The wiki rebuild and both full-TEI schema checks passed, and the translator's TEI source pointer resolves to its exact passage.
- Changed: An unprefixed calendar date no longer enters the print address sequence. All three volumes were rebuilt. The phantom main-volume E 5 disappeared and references to that address remain open. Independently numbered AA2 15 became distinct. Inspection of Addendum II PDF page 6 confirmed the split. The affected unanswered blind prompt for AA2 14 uses the corrected source text. Its membership, identifier, stratum and original fingerprint are preserved, and the fingerprint change is recorded in the local rehash list.
- Changed: The local TEI emits one source node per print record, with an XML-safe identifier and the original address in the node. A conflicting fingerprint aborts the export. The full local file was parsed with XML ID checking and every print proposal link was resolved. The local links remain proposals and the export still contains wiki values with print source references.
- Checked: All three pipeline PDFs match the extraction ledger by checksum and page count. The 1965 comparison PDF matches its recorded checksum. Its image shows the entry numbers 2761 to 2769 on PDF page 160, where the embedded OCR gives none of them as exact line starts.
- Checked: The rebuilt print JSON-LD passed every SHACL chunk. The print gate passed input, leak, rebuild, data, frozen-sample and export checks. The renderer and both browser smoke paths passed on the rebuilt data using a separate trial decision log. The diagnostic semantic cases still use byte-identical flat JSON-LD and frontend inputs compared with the saved baseline.
- Open: The title wrap beside the former phantom E 5 and the stretched lines on Addendum II PDF page 296 need separate rule changes. The new local review route, field-level persistence and verified merged delivery remain the next end-to-end slice.
- Evidence: [Data](data.md#publication-fields), [Print pipeline](print-pipeline.md#known-reading-gaps), [TEI profile](tei-profile.md#print-records), and the regression tests in the existing publication, print rule and TEI suites.

### 2026-11-16 — Lessons recorded in Project

- Trigger: An outside reading of the whole knowledge folder on 2026-11-16 found that the project's lessons stood only as incidents in the journal and in the reasons of decisions, and that two sibling projects had drawn the same core lesson without any knowledge folder naming the others.
- Found: Three lessons are documented at their sources, that a value present in its source can come from the wrong passage, that decisions of LLM agents are proposals, and that a check has to be able to fail. The reading also reported three inconsistencies between INDEX, Status, Plan and TEI profile, each checked against the file and entered under Open without a fix.
- Changed: [Project](project.md) gains the section What the project has learned, with the sibling projects marked as unchecked here, and [INDEX](INDEX.md) names it in the responsibility of Project.
- Evidence: the cited journal entries of 2026-10-23, 2026-10-24 and 2026-10-30, [Merged bibliography](print-wiki-merge.md), How results are checked, [Governance](governance.md#operator-principles), [Data](data.md#statement-states) and [TEI profile](tei-profile.md), State of the export.

### 2026-11-14 — Handoff inbox dissolved into the journal

- Trigger: The operator's decision of 2026-11-14 that Promptotyping repositories no longer keep `knowledge/handoff.md` and that the journal opens with what is open.
- Decided: The four open matters of the handoff file stand under Open: decisions E5 to E7, the drafts awaiting acceptance as statement lists, the audit of the GAMS and Stefan Zweig Digital requirements with its next action, and the identifier recommendation awaiting the operator's decision. The audit findings and the identifier recommendation are marked as still to be placed in their documents. Not carried over, because recorded elsewhere: the answers to E1 to E4 and E8 (`pipeline/data/acceptance-decisions.json`, [TEI profile](tei-profile.md), be9a72d), the pipeline audit's findings and its smallest checks (test suite, 4bbc9fe), and the placement of source entries outside the header (`standOff`, entry of 2026-10-30).
- Changed: `knowledge/handoff.md` removed; `CLAUDE.md`, `README.md`, [Index](INDEX.md), [Plan](plan.md), [Status](status.md) and [Specification](specification.md) route to Open instead of the inbox; two sentences of Specification that pointed to handoff points processed on 2026-10-24 now point to the journal and the plan.
- Evidence: this commit.

### 2026-11-10 — Standing notice on the start page and in the README

- Trigger: The operator's request of 2026-11-10 that every public demo of the research tools says on its first view and in the first paragraph of its README that it is an experiment, what it is, what it is not and where feedback belongs.
- Found: The start page carried no statement of maturity. The README stated the open modelling and acceptance under Purpose, without the limits for reuse or a place for feedback.
- Decided: The notice is plain text under the intro row of the start page, without a box or dialog, and a paragraph after the opening paragraph of the README. Its status sentence follows [Status](status.md): the page inventory is preserved, bibliographic modelling and acceptance remain open.
- Changed: `docs/js/home.js`, `docs/css/styles.css`, `README.md`, [Frontend architecture](frontend-architecture.md), Start page.
- Evidence: `tests/test_frontend_logic.py` green; start page read at 1440 and 390 pixels with the notice inside the first view and no horizontal overflow. The production run and the full suites were not run, because no pipeline input or output changed.

### 2026-10-30 — Faithful export over every page and the acceptance view

- Trigger: The operator asked for a surface on which what is done can be verified and accepted, and then judged the first version a check report nobody would read: too much information, no answer to what the operator must decide.
- Found: Rebuilt from its shared functions, the export is valid against tei_all over all 4,758 content pages, keeps every source text character for character, and carries review states, producers and passages that independent checks recompute from the canonical data. The checks share no code path with the exporter for what they expect; a shared default (unknown producer read as rule) was removed from both. Pages classified as work hubs, author pages or other kinds still yield publications in the publication layer (334 pages; page 54 alone has 31 editions), which the export leaves out until the operator decides. Author pages list a person's contributions, such as forewords in other volumes (page 1605), not publications of their own.
- Decided: Source entries stand in `standOff`, so that the header's first title is the object's (the Dublin Core mapping of GAMS reads it); a passage crossing another gets a `string-range()` pointer; only passages a value points to are marked. Every field of the data is declared exported, pending for a milestone, or excluded with a reason, and an undeclared field fails the report. The acceptance view leads with the operator's decisions, each with its reason, recommendation and sample page; checks and field ledger are for reviewers and stand below. Answers given in the chat are recorded in `pipeline/data/acceptance-decisions.json`.
- Changed: `pipeline/export_tei.py` rewritten; `pipeline/acceptance.py`, `docs/acceptance/` and their tests added; tei_all 4.12.0 pinned by sha256 in an ignored cache; [Plan](plan.md), Program, names the view as the instrument of verification and acceptance.
- Evidence: eff4380, 13873e9; test state of the suites in `snapshots/test-state-2026-10-30.md` (4f91759).

### 2026-10-30 — Review and audit of the first TEI export

- Trigger: An independent TEI review of the profile and an audit of the export over all main-namespace pages, both by read-only agents given the requirements and not the implementer's verdict.
- Found: With the version attribute corrected, both exports of page 212 are valid against tei_all P5 4.12.0 (validated, not reasoned). Over all 4,758 pages the export is valid against the profile schema yet unfaithful: `ET.indent` changes the whitespace of the source text on 2,200 pages (confirmed by the coordinator on pages 3 and 7); 1,479 location values lose their review state (1,460 proposed, 19 contested); 446 pages with several publications become one `biblStruct`, and 1,714 author pages, work hubs and other pages become monographs; 166 exported values lose `@source` to the span of an unexported field; 21 values normalised by rule carry a rule or model producer; 23,864 `seg` elements mark text no exported value was read from. Of 28 hand mutations the profile schema rejects none, and 16 also pass all five tests. The ingest stylesheet of Stefan Zweig Digital has no branch for `o:szd.klawiter`, which by reading of its code would fail the RDF step.
- Decided: The export stays a sample until the checks of [Plan](plan.md), Delivery, hold over all records; the faults are fixed at their shared functions, not per page.
- Changed: [TEI profile](tei-profile.md) states the faults; [Plan](plan.md), Delivery, orders the validation.
- Evidence: review and audit reports of 2026-10-30 (not versioned); export at ebe5ae3.

### 2026-10-30 — TEI as the delivery format, first profile and export

- Trigger: The operator's decision, as the side of Stefan Zweig Digital, that the bibliography is delivered as TEI fitting the data repository of Stefan Zweig Digital, with a RELAX NG schema instead of an ODD.
- Found: Stefan Zweig Digital has no schema; its encoding patterns are documented from its data (`SZD/knowledge/DATA_MODEL.md`, `COLLECTIONS.md`), with `biblFull` and `msDesc` for held items and uncertainty only as `@cert` on dates. A first TEI sketch of the coordinator misused `relatedItem` for source entries, asserted a proposed identity as structure and pointed `@resp` and `@source` at nothing; the profile replaces it.
- Decided: TEI is a projection of the canonical data and is never curated. A publication is a `biblStruct`; every value carries `@resp`, `@source` and `@ana`; Klawiter's entries are the sources in `sourceDesc`; proposed identities are `relation` elements in `standOff`; print records enter as identifier and checksum only, and an export with them stays under `data/print/`. `SZDKLA.<page>.<n>` is provisional ([TEI profile](tei-profile.md)).
- Changed: `pipeline/export_tei.py`, `docs/schema/klawiter-tei.rng`, `tests/test_tei_export.py`, the wiki-only export of page 212 under `data/output/tei/`, `lxml` as a development dependency for the RELAX NG check; [TEI profile](tei-profile.md) joins the index, and [Plan](plan.md) and [Governance](governance.md) record the decided route.
- Evidence: full Python suite and Ruff green; both exports of page 212 valid against the schema. Conformance with tei_all is under independent review.

### 2026-10-30 — Provenance signs, source beside the values, start page counts

- Trigger: The operator's review of the permalink card of page 212 ("too text-heavy", signs instead of words) and of the start page, in a guided session with read screenshots and an independent read-only review agent.
- Found: The start page counted populated flat fields as "fields with passage" and said that every extracted value is bound to its passage; on the wiki 33,604 values carry no located passage (category markup, page title, ambiguous occurrence, gaps) against 45,267 that do. Print citation links were never drawn on a permalink card opened directly, because the card rendered before the print probe answered. The review agent found that the rule sign at rest does not tell a value with a located passage from one without, that grey "not read" text also covers text read into a value whose passage was not located, and that citation links run a full-text search, which misses the cited entry for H 670, H 490 and G 201, addresses absent from the parsed print index.
- Decided: The producer of a value is a sign per kind of evidence with a legend per card, replacing the word on every row ([Design](design.md), State and producer marks; operator). Source text beside the values on the permalink route and on desk cards. A print citation opens Records filtered to its volume and section, as a first cut.
- Changed: `record-card.js` draws the signs, the legend and the two-column card; `detail.js` sets the wiki source beside the values and lists print citations without repeating their passage; `app.js` redraws a permalink card once print records are available; `home.js` counts wiki values with a located passage and labels the main volume as its later working copy; the info text and the rule tooltip no longer claim a passage for every rule value. The coverage test finds the source beside the values and places citation passages in the source.
- Evidence: Node suite and `check_render.mjs` green; screenshots at 1440 and 390 read by the coordinator; review agent report of 2026-10-30 (not versioned).

### 2026-10-30 — AI operator retired, UI package merged into the plan

- Trigger: The operator's decision of 2026-10-30 that the paused AI operator does not return, and a project analysis from the vault that found stale coordination text and a plan step overtaken by the push of 2026-10-25.
- Found: A read-only agent checked the UI work package of 2026-10-24 against 28e9962. Most items are met by 53b9397, 8a01287 and cb13e6c, several of them recorded as open departure rows in [Design](design.md); D3 was assigned to increment 1 but the Documentation page still says LLM agents decided the authority links; `detail.js` gates print-address links on `Edit.isLocal`, which is defined nowhere, so print citations never become links. The coordinator confirmed both in the code. `docs/data/klawiter.json` is served gzipped at about 3.8 MB, so the cost of its size lies in parsing at start, not in transfer.
- Decided: One session works on the repository and delegates to subagents. The handoff point on the renamed comments needs no receiver and closes.
- Changed: [Governance](governance.md#roles) replaces the section on parallel sessions with the roles of coordinator and operator. [Plan](plan.md) drops the orchestration table, names the coordinator as owner of interface and blog post, restates step 6 of increment 2 as an existing state, and takes the open items of the UI package into increments 2 to 5. Both handoff points that addressed the AI operator left [Handoff](handoff.md).
- Evidence: `28e9962`, `cb13e6c`, `53b9397`, `8a01287`

### 2026-10-29 — Working-practice wording, governance citations, stale M1 text

- Trigger: An agent round on the operator's instruction with three items: the footer wording of Promptotyping, a contradiction between Governance and `CLAUDE.md`, and the state of M1.
- Found: Governance, Status vocabulary, cited `CLAUDE.md`, Entry, for Status as the one place of volatile figures, while Entry requires taking volatile figures exclusively from the generated reports and manifests; the sentence that placed counts in Status left `CLAUDE.md` with 3c1bf45, so the 2026-10-28 entry's remark that `CLAUDE.md` keeps volatile figures in Status alone no longer holds. Operator principles, Outward steps, cited `CLAUDE.md` for push, deploy and tag, which it names nowhere since c63ad3d. The M1 item on wiki data still listed as open the root-cause fixes that 64cbaea landed.
- Decided: `CLAUDE.md` is the current statement, because 3c1bf45 is the later commit and routes dated figures to the knowledge base; Governance follows it. Status records figures read from the reports Entry names.
- Changed: The footer of `docs/index.html` and the README call Promptotyping a working practice instead of a method, with the link target kept. [Governance](governance.md) cites `CLAUDE.md` for what it states. [Plan](plan.md), Wiki data true to their source passage, keeps only the second fresh-context review round as open.
- Evidence: `3c1bf45`, `c63ad3d`, `64cbaea`

### 2026-10-28 compacted Journal

- Parent: `3c1bf45`
- Scope: every entry from Sessions 1 to 9 to the unification of 2026-10-28, and the lead paragraph.
- Result: The entries follow the fields of the journal template 0.6, newest first, with their headings unchanged so that links into the journal keep resolving. Operator rulings, delegation formulas, corrections, rejected alternatives, commit hashes and the passages cited outside the journal stay. Each entry gained an Evidence field. The Open fields left the journal. Points still open that no other document held moved into [Plan](plan.md), Taken over from the journal. Re-entry instructions moved nowhere, because [INDEX](INDEX.md) holds the re-entry path. Free labels such as "Changed after the fourth review" became sentences inside the fields.
- Corrected: The lead said the compaction of 2026-10-24 kept its earlier wording at 226c21a. The direct parent of that compaction commit `d7b0bd1` is `47c6a97`, and the journal is identical in both, so the pointer held in substance. The status of the journal moves from `historical` to `active` as the template requires, and [Governance](governance.md#status-vocabulary) no longer names the journal under `historical`.
- Evidence: `3c1bf45`, `d7b0bd1`, `47c6a97`, `226c21a`

### 2026-10-28 — Vereinheitlichung nach Promptotyping-Vorlagen

- Trigger: The operator's authorisation of 2026-10-28 to unify the knowledge base along the templates of the Promptotyping Document convention, carried out by an agent in two commits. The starting state was 2a9dbaa, and it is the pre-unification state that the journal article cites.
- Found: Renaming `print-volumes.md`, `print-pipeline.md` and `print-wiki-merge.md` would change the files of the code identity of `p13_review.py` and invalidate the fixed classes. The comments of `pipeline/lib/editions.py` and `pipeline/lib/producers.py` enter the code hashes of the Gate 1 and Gate 2 manifests, so a changed comment would change committed gate evidence. The vault project overview still named the old document names.
- Decided: The status values `maintained`, `historical` and `implementation-record` stay and are registered as the deviation of this repository in [Governance](governance.md#status-vocabulary), which closed the open point of the curation entry below. [Status](status.md) stays a project-specific document, because the README, the case study and the article cite it and `CLAUDE.md` keeps volatile figures there alone. The print documents keep their names until the refreeze of M1, and the two code comments follow with the next reviewed freeze of their manifests, both held in [Plan](plan.md#m1-ready-for-review), Knowledge and action layer. The hash of the former production readiness document in `data/output/edition-samples/reviews/reconciliation.json` and the path in `data/output/edition-samples/REVIEW.md` stay as generated evidence. No data, generated output or live LLM run was touched.
- Changed: Dated reviews and the evaluation evidence moved to `snapshots/`, with the leak check of `p14_gate.py`, the test of publication cases and the manifest of the September evaluations following the new paths, while `documentation-check.json` keeps its old paths as a historical artifact. [INDEX](INDEX.md), [Project](project.md), [Pipeline architecture](pipeline-architecture.md), [Frontend architecture](frontend-architecture.md) and [Governance](governance.md) replace the former index, About, Pipeline, Frontend, production readiness and coordination documents. The tracks moved to [Plan](plan.md#tracks), the print viewer document dissolved into [Specification](specification.md#card-workbench-requirements) and [Design](design.md#card-workbench), and the validation section of the frontend document joined [Testing](testing.md).
- Evidence: `2a9dbaa`, `e854f24`, `a21859c`

### 2026-10-28 — Curation for the case study

- Trigger: A curation round by an agent on the operator's instruction, preparing the public repository as a case study in a paper on Promptotyping. The operator's line was to fix substance completely, to touch form only where outside readers need it, and to keep every journal entry, review and dated finding as evidence. The round started at 820ef32.
- Found: The September test review (`evaluations/2026-09-05/test-review.md`) linked into a machine-local workspace. No committed version of `reconcile_agents.py` or `reconcile_locations.py` ever carried an e-mail address in the Wikidata User-Agent, so the request of Session 39 was a one-off outside the code and needed no fix.
- Decided: `data/output/audits/final-independent-verification.json` keeps its absolute paths, because it is the hand-written record of an external audit that no script regenerates.
- Changed: Every document directly under `knowledge/` carries the core frontmatter of the Promptotyping convention, with existing dates and status values kept and no `updated` moved for a frontmatter-only edit. The links of the September test review are repository-relative with GitHub line anchors and the evaluation manifest carries its new hash, which closed the Markdown half of the open point of Sessions 39 to 42 and of item 9 of [Review 0.9](../snapshots/release-review-2026-08-27.md). The README gained a section on how the repository was built.
- Evidence: `820ef32`, `59ea67a`, `c8e36e9`, `2a9dbaa`

### 2026-10-25 — Record desk first cut, value positions, handover to another machine

- Trigger: Increment 2 implemented by a workflow of three build strands and the value positions by a pipeline agent, checked and committed by the coordinator after a session restart had stopped the workflow before its browser and integrated reviews.
- Found: Values without a visible chain fell from 17,790 to 4,271 on records and from 16,862 to 2,042 in publications, and `check_render.mjs` finds a visible chain for every print value.
- Decided: The operator had all work merged on main and pushed, so the public site carries the desk in its state of work, and the rule that pushes of `docs/` wait for acceptance is retired ([Design](design.md), Decisions for increment 2).
- Changed: Every published wiki value carries the position of its passage from the parser's own offsets or a named gap, never a first match ([Data](data.md)). One card component renders wiki and print records, every value row opens its own provenance chain through a visible button, the hidden markers are gone, Records replaces the wiki catalogue with redirects, print records load only through the review server, and the workbench draws its cards through the same component. The open steps of increment 2 stand in [Plan](plan.md), One record desk. The print PDFs for another machine come from the SZD repository named in [Print pipeline](print-pipeline.md), Reproducing the strand.
- Evidence: `03bb9de`, `cb13e6c`, `a62b778`, `820ef32`

### 2026-10-24 — Wiki pages dated, gaps by rule, redirects and edition graph corrected

- Trigger: The open M1 wiki items and the root causes of the data reach audit, implemented by an agent on the wiki pipeline and checked by the coordinator with both suites, both gates and a repeated production run whose main outputs were byte-identical.
- Decided: The Redirect fixer's revisions do not date a page, because they are maintenance and never open a human history. Dating truncated histories from the patrol log would be a second rule over another table and stays undone. Unresolved redirects are a report, because an absent target offers no competing interpretations for a claim. Page 3757 left the multi-edition corpus as a consequence of the ratified decomposition rule, without a new ratification.
- Changed: Every page carries its first and last human revision from the dump's revision table, and a record whose history the dump truncates says so. A value with a damaged letter becomes a gap by rule, and flat values are compared and published in the form the wiki showed, which closed the double-space finding of the retired lab (handoff point "Two findings of the retired lab"). A value the binding rule emptied carries the provenance `rule-gap` with its rule, and verification counts it apart from a false negative. Redirects resolve in the main namespace, and those whose target no current page carries are listed in a report with their kind and own page title. The edition graph reads a place as a place in a single imprint, leaves the dump form and no longer forms editions from year headers with a page locator (Gate 1 algorithm 1.5). Structure pages carry no author ([Data](data.md), [Pipeline](pipeline-architecture.md)). The coverage test pins revision dates and gaps by rule until the record desk shows them.
- Evidence: `64cbaea`, `e543942`

### 2026-10-24 — Measurement design, second correction

- Trigger: Implementation by an agent on the measurement code, checked by the coordinator with the gate and a refix of the admissible classes on the final code.
- Decided: The fields keep no blind phase, so their review measures acceptance under proposals. A blind field sheet would add work for the reviewers without the operator asking for it. The object floor and the repeat parameters are design choices of this round and revisable before the first decision.
- Changed: A class confirms only with a minimum of judged objects, a minimum of judged values derived from threshold and the strictest Holm level, and an exact binomial test, so a class without an observed error no longer confirms on any sample size. Agreement of the second reviewer is reported with Krippendorff's alpha and specific agreement, as agreement under proposals with the operator's double role named. The anchoring effect of the proposals is measured on the concordance, and the review queue is frozen in a seeded order with a hidden repeat set ([Merged bibliography](print-wiki-merge.md), Measurement). The admissible classes were fixed again and are unchanged, and no sample was redrawn.
- Evidence: `37c0fb5`

### 2026-10-24 — Data reach audit verified

- Trigger: Handoff point "Data reach audit of 2026-10-24" (workflow run wf_236f71c6-273), each finding remeasured by a read-only agent at 8f86822.
- Found: Every non-redirect record is in the frontend file, but the interface shows namespace 0 only, so category pages whose text remains after their category links reach no card. A value the binding rule emptied reads as a source gap and counts as a false negative of verification. Of the differences between edition graph and publication layer on linked editions, most are co-imprints listed in full, dump-form values in the edition graph or year-only headers read from different passages, and two are real errors where the edition graph reads a place as the publisher. The edition nodes of page 3757 that reach no publication are year headers with a page locator. The redirects that reach no card are withheld with an open claim, broken in the source, blocked by a category page of the same title or resolved into a category page, and the broken ones leave no claim. Stage 05 also gives category pages an author.
- Corrected: The sentence in [Status](status.md) that no key lost its resolution holds for the map change it describes and does not cover these redirects.
- Changed: The root causes became M1 items of wiki data and of the record desk in [Plan](plan.md), and the point left [Handoff](handoff.md).
- Evidence: `8f86822`, `3efaa7a`

### 2026-10-24 — Print conventions verified, print knowledge split by function

- Trigger: Handoff point "Conventions of the print volumes" (read-only research agent), verified against the local lines by a second agent and checked by the coordinator.
- Found: Four claims held against the PDFs. The star marks an excerpt in the one list Addendum I restates, the last four poems of section D in 1991 stand under four earlier numbers of the revised file by their co-citations, three periodical sigla are single-use near-variants of index headings, and the informant residue is listed per volume. The claim that "I," names the main volume in trade citations rests on the trade citation in [Project](project.md) and not on the PDFs, which never cite that way, and stands with that source.
- Changed: The four claims entered [Print volumes](print-volumes.md) paraphrased with PDF pages, and the questions they leave open moved into [Merged bibliography](print-wiki-merge.md), Open questions. Print volumes holds the volumes as domain, and the stages, probes, benchmark, structured objects, reading gaps and reproduction moved into [Print pipeline](print-pipeline.md). The point left [Handoff](handoff.md).
- Evidence: `8f86822`

### 2026-10-24 — Specification and design adopted into the knowledge as drafts

- Trigger: Handoff point "Specification and design drafts with their reviews" (workflow run wf_236f71c6-273), integrated by an agent and checked by the coordinator.
- Decided: The findings of the four adversarial reviews that still held at the current commits were applied, and those the commits of the day had overtaken were dropped. Both documents stay drafts until the operator adopts the tasks, and their open questions wait for the operator.
- Changed: [Specification](specification.md) gives user groups, the basis of each task and the research tasks with their committed state, among them deciding a wiki value as a patch with producer person, the page check tool and data quality as filter and review mode, and no criterion publishes print data. [Design](design.md) describes the record desk, the three-part sitemap and the page check tool, gives token roles instead of values and lists the departures of the committed code by increment. The frontend description no longer names the retired producer words or claims that CSS variables are the only colour source. The point left [Handoff](handoff.md).
- Evidence: `2da2ebf`

### 2026-10-24 — Print data ready for review, action layer routed into the knowledge

- Trigger: Implementation round by an agent on the print strand and one on the action layer, each checked against the files and the gate before commit.
- Found: Two held-out Addendum II objects lost an inherited imprint through the header boundary and could not be inspected, so the human round sees them.
- Decided: A collection header governs its volumes only up to the next heading that is not a cross-reference or an address list, and a print object read by its host's title is contained in the wiki item it matches. A corrected value is confirmed with the review action `correct`, so the vocabulary keeps three states. Locally plain ruff replaces pre-commit, which skips untracked modules.
- Changed: The reading gaps a rule can close are closed, a field match to a contents line states containment, the agreeing second field is named and sought only in the matched wiki item, `p07b_overlap.py` counts per volume and part what the concordance proposes as overlap, and p12 writes data only ([Print volumes](print-volumes.md)). The measurement base was frozen again with the admissible classes refixed and no fingerprint, identifier or sample changed. README and `CLAUDE.md` route into Handoff and Plan, state the producer rule and the rules of the print strand, and [Testing](testing.md) holds the one ordered list of check commands, with the production run first because the suites read its outputs.
- Evidence: `7147b94`, `c63ad3d`, `c4ebddf`

### 2026-10-24 — Agent decisions as proposals, one record desk, knowledge by function

- Trigger: Implementation and consolidation round with parallel agents and research, each result checked against the files before it was committed.
- Found: The card's zero coverage gaps committed in fffcb29 rested on hidden markers the test counted. A literature review found that the decision rule of `p13_review.py` would confirm any class without an observed error, which the second correction of the measurement design closes before the human round. Research settled that the 1965 bibliography is an open-access reissue under a no-derivatives licence, carried as an alias of print records, how research and the trade cite the bibliography ([Project](project.md)), the delivery routes to Stefan Zweig Digital ([Merged bibliography](print-wiki-merge.md)) and the state of the rights question. The print PDFs lie in a public repository of the operator, which the operator accepted.
- Decided: Every decision of an LLM agent is a proposal, so no link is published and no edition or claim is confirmed until a person or an exact rule decides. Flat values no rule binds are gaps, and translations are one statement per printing ([Data](data.md)). The operator decided that development stays local, that the public address redirect and the release tag leave the planning, and that one record desk replaces the wiki catalogue with a sitemap of Overview, Records and Documentation ([Governance](governance.md)).
- Corrected: The coverage claim in the frontend description was corrected, and the test now counts only what a reader sees.
- Changed: The measurement design was corrected (5db70c1) and the workbench repaired (fffcb29). The knowledge gained [Plan](plan.md) as the one place of future work and [Handoff](handoff.md) as the inbox, following the Promptotyping convention, and the milestone sections of the merge document and the work list of Status moved into the plan.
- Evidence: `71a0fe0`, `5db70c1`, `fffcb29`, `4f0f6bc`, `73cd855`, `dfe7549`, `217acef`

### 2026-10-24 — Criterion of done, public print claims, interface ownership

- Trigger: Decision round. The operator delegated the two questions left open at the level of principle and the ownership of the interface to the main instance.
- Decided: The goal of [Merged bibliography](print-wiki-merge.md) is the criterion of done and gained a point on the interface. Print addresses, the compiler's rule-applied notation and evidenced concordance claims join the production run as a frozen file without print text once the containment predicate and the shared claim schema stand, which `CLAUDE.md` records as the one exception to the excluded merge ([Governance](governance.md), Operator principles). The interface of both strands passes to the AI operator once the repair of the card workbench is committed, and the acceptance checks stay with the coordinator ([Governance](governance.md#roles), Paths). These decisions were taken by the main instance under the operator's delegation and are revisable.
- Evidence: `226c21a`, `2d11759`

### 2026-10-24 — Plan with fixed decision rules, page kinds, concordance as a pipeline step

- Trigger: Consolidation after the print export, with an audit of the knowledge folder, an extraction of what the parallel work on the card board had established, and two implementation agents whose results the main agent checked against tests and files.
- Found: The former projection of the concordance had dropped the claim states, called every candidate a match and added matches without a claim.
- Decided: The operator set principles under which details are decided ([Governance](governance.md), Operator principles) and replaced a budget of review hours by an interface people like working in. The uncalibrated live LLM judge and two one-off measurement scripts were removed.
- Changed: The plan of [Merged bibliography](print-wiki-merge.md) gained a goal, a measurement section with the decision rule for automatic confirmation fixed before the human round, one human round in the card board with the blind part first, and interface milestones. Every wiki content page states its kind with rule and evidence, and the print addresses its text cites are typed `cites` references with their passages ([Data](data.md)). A pipeline step now projects the concordance the card board reads, keeping each claim's identifier, route and state ([Print volumes](print-volumes.md)). The print quotations in the print knowledge were replaced by paraphrase with PDF pages. Later the same day the card workbench became the print viewer and closed the findings that endangered the measurement ([Design](design.md#card-workbench)), a local print gate (`p14_gate.py`) began to check inputs, rebuild, validation ledger and frozen sample identifiers, and the frontend meta names the producers behind confirmed editions and LLM labels.
- Evidence: `34c9cb9`, `5f5e0d3`, `3f8c60a`, `e9dde72`, `f7518ef`, `84777eb`, `a91b9dd`, `7129330`, `865c367`, `04c114e`

### 2026-10-24 — Print objects structured, validated, exported as JSON-LD and viewable

- Trigger: Step 5 of the merge plan, with four fresh-context agent reviews (the schema before the readers were written, then three on method, code and data on random non-held-out samples), and the human review layer the operator asked for.
- Found: The second review showed that the first validator could not fail on a verbatim value from the wrong passage and found recurring wrong-value classes (translation typed from language alone in secondary literature, heads, sigla, dealers and dates read as titles, sub-edition variants pooled, host credits unread, bracketed years read as item numbers). Each class was fixed or listed. The object split answers error classes documented for the second benchmark, which therefore measures it as development. The concordance recall on silver pairs fell in Addendum II, partly because old matches rested on years that are no years of publication and partly by real losses that stay open. The fourth review read a stratified random sample against the entry texts and found about twenty further classes of values that are verbatim and in scope but wrong in their context, which no invariant catches. Among them are bracketed authors and credit phrases as original titles of contents items, contents items running past the next volume statement, holdings cut at a month abbreviation, cited authors read as subjects in the letters, event dates from periodicals, life dates or page numbers, imprints swapped or read from notes, host titles in the forms "Initial. Surname. Title", without their year or with the place of a short-title reference, letter-prefixed page and series numbers read as addresses, shared surnames split, unrecognised language labels with a bracket note, and smaller ones, and variants of fixed classes (further edition statements, section codes in periodical titles). A fifth review found no regression but three of the fixes incomplete and about twenty further classes (headings glued to entries in Addendum II, credits, imprints and addresses after a double space, periodicals with a non-ASCII initial, holdings cut at a bracket, general abbreviations read as informants, lost hosts and reprint lists, and smaller ones), with about a quarter of the sampled objects carrying a wrong value in both rounds. A regex edit through a shell heredoc was attempted again against the guardrail. It aborted before writing, and the 0x08 check is clean. The operator sketched an adjudication board with source cards (wiki and print) on the left, claim cards linked to their sources in the middle and the curated, authority-linked entry on the right, with the process replayable step by step. It maps onto records, claims and groups of [Merged bibliography](print-wiki-merge.md) step 9 and is not decided.
- Decided: The operator ruled that schema validity is no correctness, so the verification step belongs in the interface, where it is done as the review layer of the viewer. The live LLM trial waits for the operator's consent. The operator rejected the viewer as unfit for the review, naming explanatory prose in header and review box, schema paths as field names, the values below the first screen, the reviewer's name on every object, a hidden two-step correction and about one click per value. A Questions view was built and withdrawn the same day at the operator's direction, because questions for the operator come to the chat and the interface lets the data speak. The operator judged the index-entry view unfit (one printed line as a tall field table, no review possible) and the card board the right direction for the review step. Three open points were settled by the commission's guardrails without a new decision. A value with a substitute-font defect stays verbatim, because no value stands without its passage. In the print strand an LLM agent's decision is a proposal and never a confirmation. The print-wiki concordance the card board reads is print-derived, so it lives under `data/print/derived/lab/` and `p12_jsonld.py` copies it in beside the page.
- Changed: Every object of the three print volumes is a structured record of `schema/print-object.schema.json` whose values carry their span, producer and rule, with inherited values apart ([Print volumes](print-volumes.md), Structured objects). `p10_validate.py` checks schema, consistency and provenance invariants and shape checks written apart from the readers. `p12_jsonld.py` exports all objects as JSON-LD with one provenance node per value and validates every chunk on terms, RDF round trip and SHACL including an exact-quotation constraint. The LLM stage for objects without a type is built with a frozen trial and has not been run. The viewer records human review decisions through a localhost server into an append-only log, and `p13_review.py` measures field correctness on a frozen review sample of unseen entries. The larger classes of the fourth review and the cheap classes of the fifth were fixed at their rules and pinned by invented cases in `test_print_rules.py`, the refactoring accepted by identical trial builds and the rule changes by their value-level differences, each read. The indexes, front matter and tails are apparatus records (`_apparatus.py`), so the export holds all data, and `p10_validate.py` checks that every line outside the page furniture is held by a record. After the operator's interface review the content and interaction hierarchy stands in [Design](design.md#card-workbench), and the viewer follows it. A sixth fresh review found errors in the apparatus records, which a delegated fix round removed at their roots with entry records byte-identical. A card board in the direction the operator sketched was built beside the viewer the same day. The research answers on the main volume file, D 224 to 227, J 76 to 79 and the sigla stand in [Print volumes](print-volumes.md). The fifth review's classes still open moved to [Plan](plan.md), Taken over from the journal.
- Evidence: `7cf307a`, `601b0a9`, `fa45537`, `2a1591b`, `90aa342`, `1489d95`, `16e56de`, `3b337ad`, `4db72b4`, `5f22dd3`

### 2026-10-23 — Review round on data, interface and tests; plan extended

- Trigger: Seven fresh-context reviews of data fidelity from source to interface, a scholar's review of the production interface, the test suite, the lab against its stories, blog v3, and the proposal drafts v1.4 and "Grounds for Use" (research question, argument and evidence).
- Found: The published wiki values mostly occur in their source, but on pages without edition headers they are often taken from the wrong passage (prose, glosses, translation sections), and five classes run through the whole corpus, namely original titles, truncated translation lists, lost languages, an unresolved SQL escape, and the label `confirmed` on decisions made only by LLM agents. All eight earlier defects had passed the unit tests. The confirmed editions turned out to rest on an agent reconciliation.
- Corrected: Sofija had lost its standalone decision with the fixture and Tyresö was decided while the knowledge base said otherwise, both corrected in the knowledge.
- Decided: The operator decided to implement the plan extension, made the team draft "Grounds for Use" the basis of the proposal, and asked for commit and push (done, CI green at be41766 and later). Both sessions paused.
- Changed: Concordance field matches name the wiki publication through hash-verified slices. [Merged bibliography](print-wiki-merge.md) gains the relation invariant, the rule that fresh-context reviews run after each fix batch, the print-wiki field comparison as a check of both sources and the parallel milestone wiki data true to their source passage. The frontend batch names the producer of authority decisions. The pipeline batch fixes the corpus-wide classes and adds invariants over all records and real-record regressions, verified by the full gate and green CI after push. The print strand gained the field check of both extractors on silver pairs, edition lines read as imprint with the heading's title, language headings scoped to their work, ranked publication candidates and a frozen blind sample.
- Evidence: `a4dbd63`, `3ee082a`, `51afa41`, `86670c8`, `e629538`, `a439e7e`, `0eb0f4c`, `be41766`, `7da1b99`

### 2026-10-23 — Production defects fixed, fixture demoted, concordance widened, reviews of blog and proposal

- Trigger: Fix round on the published wiki data, implementation round on the print concordance, and three fresh-context reviews commissioned for the AI operator's blog and proposal drafts.
- Found: The reviews found the proposal's research questions crossing different axes and its fourth level an outcome rather than a level, and found a blog claim on `confirmed` contradicted by the data.
- Decided: The operator decided that a test fixture confirms nothing, that checks are assigned by kind of task, and that print rights may wait until delivery, with only addresses and claims published until then.
- Changed: Commit 7994ccb fixes the five confirmed pipeline defects with regression tests and removes the twenty fixture place decisions, and [Status](status.md) carries the new snapshot. The print strand gained the wiki revision export, the errata of Addendum I as correction claims and a field route that finds the year near the title, accepts short titles equal to the page title and counts extent and page ranges as a second field, which raised the recall on silver pairs markedly in Addendum II and moderately in the main volume. [Governance](governance.md#roles) records the project tracks.
- Evidence: `7994ccb`, `5e31143`, `0a50354`, `13f8fdf`, `52a408f`

### 2026-10-23 — Overlap experiments, refactoring and production defects

- Trigger: Three agent experiments on print-wiki overlap, refactoring of the print strand, knowledge curation, and verification of production defects reported by the AI operator session.
- Found: An independent agent confirmed the defects reported by the operator session (Gate 2 abort on a UI reject of an open claim, Latin Extended names dropped, no source-occurrence check in 03b, page-count order, a publisher label false positive).
- Decided: Addendum II is aligned with the early wiki character by character, and the other volumes are matched through fields with a second agreeing field. A cited address is a work or containment edge. The operator is project lead and not a data annotator. Subject checks go to a person with domain expertise, whose appointment is an operator decision.
- Changed: Stages of the print strand no longer import from the probes (`_addresses.py`, `_objects.py`), with byte-identical records, claims and scores. [Print volumes](print-volumes.md) records the overlap findings, [Merged bibliography](print-wiki-merge.md) the two concordance routes that follow from them and a blindly annotated part of the human control, and [Data](data.md) the meaning of the review vocabulary.
- Evidence: `8dfcea1`, `9822cf3`, `e00dcda`

### 2026-10-23 — Print records, compiler claims and first concordance

- Trigger: Implementation round toward the first full result of the print strand, after an independent milestone review. From this round on a second session works in parallel as AI operator on a frontend prototype, coordinated as recorded in [Governance](governance.md#roles).
- Found: Five regular expressions of the print rules held a backspace byte instead of a word boundary, introduced by shell editing. Exact title and year equality found wiki candidates for only a small share of print objects and almost none in secondary literature and reviews.
- Decided: Inherited values are context with a link to their source, never the object's own reading. Compiler claims stay `proposed` until their precision is measured. Changes to regular expressions go through the editor, not shell heredocs.
- Changed: The five regular expressions now match as intended. `bench_compare.py` locates gold units in reading order, drops a unit's own address from its references and counts objects page-locally. `p03_records.py` writes entry and object records for all three volumes, with imprints inherited from collection headers of part A kept apart from an object's own fields. `p06_claims.py` writes typed compiler reference claims with resolved targets and print-wiki concordance candidates, all `proposed`. [Print volumes](print-volumes.md) carries the corrected benchmark account and the new stages.
- Evidence: `9ff6d1b`, `f48918e`

### 2026-10-23 — Plan for the merged bibliography revised

- Trigger: Planning round with three agents (constructive, critical, user and infrastructure needs) on [Merged bibliography](print-wiki-merge.md), and rule development for the segmentation milestone from a survey of development pages.
- Decided: The target is called the merged Klawiter bibliography, because the result is no edition. Human confirmation is the throughput limit of the project, so automatic confirmation needs rule classes with measured precision. Delivery to Stefan Zweig Digital is agreed on one sample object before a TEI profile is written. Dropped from the plan: a separate review tool, several readings and three claim classes as separate types.
- Changed: The plan gained a frame step for rights, admission of print and the delivery shape, overlap experiments that decide how much concordance work is needed, resolution tables, work and person links and adjudication through the existing curation interface. The record model gained the group with a stable identifier. Boundary rules for sub-items, gaps and page tops and a scope-based object reader were added, measured on the frozen second sample.
- Evidence: `8177418`, `45ee5ad`, `fb1fd93`, `64c9832`

### 2026-10-23 — Print probes reviewed and benchmarked

- Trigger: Verification round with three agents, one skeptical reviewer of method, code and document and two blind annotators of a held-out page sample, one with the conventions of [Print volumes](print-volumes.md), one with the PDFs only.
- Found: The review found running heads read as entries, letter-suffixed insertions counted as duplicates, a false number start rule in Addendum II, page-granular section starts, two checks that could not fail, a false tolerance claim and an invalid publication count.
- Decided: Reference resolution counts as a check of the numbering and not of the boundaries. The signature shares are withdrawn as a measure of publications per entry. The benchmark pages are no longer held out once rules are tuned on their error classes.
- Changed: The probes treat 12 pt running heads as furniture, key duplicates by number and suffix, list number jumps, let the gap signal abstain at page tops, start sections mid-page where needed, and call their two self-checks invariants. `bench_sample.py` and `bench_compare.py` were added, and the document separates what the reports support from what they do not.
- Evidence: `dd9b3e6`

### 2026-10-23 — Print volumes probed

- Trigger: Implementation round, first stage of the print strand and three deterministic probes, outside the production run.
- Found: The hash check caught that [Print volumes](print-volumes.md) had swapped the hash prefixes of the two addenda. The redirect census test (`test_redirect_count_stable`, 1555 against 1557) failed independently of this round.
- Decided: Entry starts are found by hanging indent plus the longest rising number chain per section, which reproduces the earlier survey count of the main volume. A boundary signal that carries no information in a section is dropped from the comparison there. The wiki is treated as the latest state of the bibliography, and address citations in the wiki count as untyped relations, never as identity.
- Changed: `pipeline/print_volumes/` holds `p01_extract.py` (lossless line extraction with coordinates and font runs), a section map with hash prefixes and the compiler's contents ranges, and three probes. `pdfplumber` entered as the optional uv group `print`. Lines and reports stay local under `data/print/derived/`. The document carries the corrected hash values, the probe results and a section on print and wiki from a read-only agent survey of the wiki revisions spot-checked by the main agent.
- Evidence: `5faa01e`

### 2026-10-23 — Print volumes surveyed

- Trigger: Analysis only, no pipeline code or data touched.
- Decided: The PDFs stay local because of size and unresolved rights. Parsing starts from coordinates (`pdfplumber`), with Docling at most for a reading view. The project has no access to a printed copy of the main volume.
- Changed: The three PDFs of the print volumes (main volume 1991, Addendum I 1999, unpublished Addendum II) were copied from `chpollin/SZD` into `data/print/`, which `.gitignore` keeps out of version control. Three agents surveyed one file each with coordinate extraction, a second round checked the chapter schema independently, and the main agent spot-checked central claims against the PDFs. [Print volumes](print-volumes.md) records structure, conventions, reference system, hazards and the parsing approach.
- Evidence: `894441a`, `80a037b`

### 2026-10-21 — Hosted wiki shut down

- Trigger: Operational change outside the repository, no code or data touched.
- Found: The hosted copy of the MediaWiki (Cloud Run service `klawiter-wiki` in the Google Cloud project `klawiter-szd`) still ran on PHP 8.1, which no longer receives security updates. The wiki was not edited after the 2021 dump in `data/raw/`, so the dump remains the complete source.
- Decided: No PHP or MediaWiki upgrade, and the static interface replaces the wiki. The ingress was set to internal and the whole project was shut down in agreement with the project partner at the Literaturarchiv Salzburg. Google deletes it for good after 2026-11-20. The `wiki_url` values in `tests/wiki_ground_truth.json` and the "live wiki page" wording in `.github/semantic-baseline.json` record where the oracle was taken and no longer resolve, and the tests read only the local file. The redirect of `klawiter.stefanzweig.digital`, then expected from the partners, left the planning by the operator's decision of 2026-10-24.
- Evidence: `538ec08`

### 2026-09-23 to 2026-09-28 — Sessions 39 to 42: Release review, restored pages, place authority and record titles

- Trigger: Four read-only reviews followed by a repair round in parallel worktrees and a release-metadata pass (Session 39), a review of the undecided place subjects by three agents with a repair of record titles and header imprints (Session 40), and two closing data passes (Sessions 41 and 42). The operator approved the recommended course, and the domain decisions carry the provenance "decided by the main instance after delegation by the operator on 2026-09-23, revisable".
- Found: One read-only Wikidata request of Session 39 sent the operator's e-mail address in its User-Agent header, outside the code (see 2026-10-28, Curation). Two dated evidence files carried absolute local paths (closed on 2026-10-28 for the Markdown file, kept for the audit record).
- Decided: The edition departs from `page_latest` only where the Redirect fixer demonstrably overwrote a content page. Systematic false review flags are removed by rule for version 1.0, genuine source conflicts stay open claims, and editing per publication stays outside 1.0 ([Governance](governance.md)). The operator kept the dump public in the Git history as the documented research source, confirmed permission to publish under CC BY 4.0, named the Literaturarchiv Salzburg as the publishing institution, set the title "Stefan Zweig Bibliography", cited as "Stefan Zweig Bibliography (Klawiter)", ruled that the publication is not called a digital edition, and withdrew worksheet case 5, the partner acceptance and the Zenodo deposit. For places, a place that Wikidata models as both town and municipality takes the principal item carrying the English Wikipedia sitelink, as with Amsterdam. A place the source marks with a question mark receives no identity, and a subject without a source occurrence and without a current record receives no decision. A string that names two distinct real places (St. Petersburg, Hyderabad) poses a homonym choice that the compound-place rule does not reach, and deciding it needs source-external evidence the operator would have to admit. The places that need such evidence and the question-marked places stay open by design. An author page keeps its page title as record title even where the compiler titled it by a reviewer's initials, because the interface marks such a title as an author name and the article title stays in the publication layer. Page 1875 keeps its six volumes in one publication, because splitting multi-volume blocks would change ratified Gate 1 editions and needs a new field contract.
- Changed: Stage 01 detects pages the wiki's Redirect fixer account overwrote. Eight of them, page 35 Maria Stuart among them, are published from the compiler's last revision, and ten without a delivered earlier text stay withheld under open claims ([Data](data.md), Pages overwritten by the Redirect fixer). Reference resolution splits at the pipe and collapses whitespace, and Gate 2 counts a component match only inside one imprint. The publication layer and Gate 1 (algorithm 1.3) keep place qualifiers with their place, split co-imprints, compare contents with numbered and unnumbered pages and separate series, volume and gloss, which removed most review flags as parser artifacts. The frontend record (schema 1.5) carries edition state, review scope, co-imprints and the source revision of a restored page. `CITATION.cff`, licence texts and third-party notices were aligned, `pyproject.toml` became the single version source at 0.9, `data/raw` is inventoried by hash and release archives leave out the dump's account tables. Place subjects received decisions in `data/reconciliation/location-decisions.json` with their source occurrences and the agent review beside them, published place links rose from 29 to 352, and occurrence matching counts whole words. Session 41 decided Tyresö (municipality Q113730) and Kuwait as a publisher's seat (Kuwait City Q35178) by the principal-item rule. Stage 03 takes the page title wherever the first line is a statement rather than a title, and Sessions 41 and 42 added further classes of such first lines. The Gate 1 header split no longer reads the period of a single capital initial as a sentence end (page 66).
- Evidence: `bc5e8af3`, `7f458ff`, `0b6dba5`

### 2026-09-22 — Session 38: Four delegated decisions

- Trigger: The operator delegated four open questions to the main instance, whose answers are recorded as "decided by the main instance after delegation by the operator on 2026-09-22, revisable".
- Decided: The owner worksheet accepts cases 1 to 4 in the display of that day. The citation author in `docs/js/export.js` follows the role in the source. The graphic-novel claim on page 4916 is resolved as an adaptation work based on the Schachnovelle work and stays in the graph as a resolved claim. Titles recorded as deleted in the wiki are outside version 1.0. The adaptation work keeps the identifier of its former candidate, so references to the claim's interpretation stay resolvable. The decisions are held in [Governance](governance.md), Decisions requiring domain or publication responsibility, in [Data](data.md), Statement states, and in [Frontend](frontend-architecture.md), Export.
- Changed: `klawiter:reviewNote` entered the vocabulary and the decision date the reconciliation projection (schema 1.2). The publication layer no longer reads the bracket after a "See" cross-reference as a series, except where it names a multi-volume set with a volume number, and reads "A graphic novel by" as an author credit. Contribution translators and page-level anchors in the citations and a triage list of the deleted titles moved to [Plan](plan.md), Taken over from the journal.
- Evidence: `9ba0815`, `0a8f0ae`

### 2026-09-08 — Sessions 35 to 37: Publication layer, side files, interface flattening, citation form

- Trigger: Implementation rounds on the publication-scoped data model, on its side files and the encoding repair, and on the interface after the operator's review on a phone, together with the operator's decisions on citation and publication form taken in the vault session of the day.
- Found: Thirty-four values kept one damaged letter after the repair, because the byte was lost before the cache was frozen (made gaps by rule on 2026-10-24). Gate 2 hashes `docs/data/locations.json` and `data/provenance/locations-reconciliation-log.json` as raw bytes, so a working copy written with CRLF breaks the check ([Testing](testing.md)).
- Decided: The publication layer reaches only the frontend record, and the Gate 1 work/edition graph stays canonical for multi-edition pages, because carrying the layer into the canonical RDF needs a vocabulary extension. A credit is read only where its label names a contribution role, a name variant stays unresolved, a repaired value keeps its class `llm`, and a header without a place yields no flat publisher ([Data](data.md)). The semantic deviation on page 6342 stays a documented failure, because correcting the imprint spelling of the delivered source to the oracle's spelling would be a silent identity change. The operator decided that the citation recommendation names Digital Humanities Craft with the operator as responsible editor and credits the compiler as compiler of the bibliography ([Project](project.md)), and that the operator's own acceptance through the owner worksheet yields version 0.9.1. The conditions this decision set for 1.0 (partner acceptance, Git tag, Zenodo DOI) were reduced on 2026-09-23 to the tag alone.
- Changed: `pipeline/lib/publications.py` structures a source page by publication and contribution through `lib.editions.segment_page`, so identifiers, slices and extents agree with Gate 1 ([Data](data.md), Publication and contribution scope). The records moved into one file per source page under `docs/data/publications/`, each publication names its passage in the delivered text, `lib/encoding.py` repairs Latin-1 or CP1252 misreadings at value level, and the flat publisher follows the publication imprint. The entry card and the rest of the site were flattened, filters and facets read the union values of a page's publications, the batch export writes one citation per publication, and a contested value carries a mark linking to its claim ([Frontend](frontend-architecture.md)).
- Evidence: `5e842bb`

### 2026-09-05 — Sessions 30 to 34: Completion review, complete source fixtures, blind reviews, source repairs

- Trigger: A completion review of extraction, model, frontend and acceptance evidence, a test refactoring, the restoration of complete source fixtures, two blind source reviews of all twenty fixture texts with a separate test review, an autonomous repair round with a linked dashboard and knowledge consolidation, and a controlled closeout with commit and push.
- Found: The remote reproduction gate caught CRLF bytes in a local Gate 2 input.
- Decided: Known semantic failures stay visible diagnostics and may not be replaced by new errors under an unchanged count. Expectations are repaired only against independently reviewed source context, never by copying extractor output, and a known observed value never serves as an expected value ([Testing](testing.md)). A failing assertion does not establish a product data error, because some mismatches reflect competing scalar policies across valid publications, and agent agreement supports source interpretation without replacing scholarly adjudication. Technical resolution is not scholarly correctness, as the Maria Stuart redirect showed. The owner evaluates concrete boundaries, roles and research usability and does not reapprove the ratified work/edition principle.
- Changed: [Project review](../snapshots/project-review-2026-09-05.md) records the product gaps and acceptance criteria. Required committed inputs fail when missing or malformed, and the semantic guard permits only the page, field and value deviations recorded in `.github/semantic-baseline.json`. `tests/test_sample_20.json` holds complete normalized source texts with hashes, selectors and reviewed expectations, and `.github/extraction-baseline.json` protects every field against new or changed failures ([Fixture review](../snapshots/test-fixture-review-2026-09-05.md)). [Independent evaluation](../snapshots/independent-evaluation-2026-09-05.md) consolidates the blind reviews, and the evidence with five owner acceptance cases stands under `snapshots/evaluations/2026-09-05/`. Parser repairs, literal redirect chains, RDF preservation of nested evidence, hardened correction replay and a CI verifier that compares the reviewed gate manifests of HEAD followed ([Technical remediation](../snapshots/technical-remediation-2026-09-05.md)), and Explore became a linked dashboard at `#stats/timeline`. The remaining work went into the work list then held in [Status](status.md), today in [Plan](plan.md).
- Evidence: `d345ee6`, `b1e451f`

### 2026-08-26 to 2026-08-27 — Sessions 26 to 29: Remediation towards 1.0, review projection, frontend redesign, external review

- Trigger: The completion programme the operator approved after five independent reviews, in eight phases and eleven milestone commits, then the registered development points, a four-agent frontend audit with an operator-steered redesign, and a read-only external review of the release candidate.
- Found: Six missing container terms had let SHACL check an almost empty edition graph. After the fix the graph expands to tens of thousands of triples and stage 06 secures lower bounds.
- Decided: Version 0.9 is a technically complete release candidate, and 1.0 arises through operator acceptance and carries the release tag ([Governance](governance.md)). The four user roles rank equally, and genuine conflicts of aim go to the operator. Cross-view brushing was deferred, which the dashboard request of 2026-09-05 reopened. Titles carry `dir="auto"` with a script subtag such as `ar-Latn` instead of a forced right-to-left direction, because the holdings are transliterated throughout.
- Changed: A CI job `reproduce` proves byte-identical reproduction of the deterministic artifacts, refreezing tools contact the network only with `--i-am-refreezing`, categories, cross-references and redirects follow oracles in the dump itself, and the stage 01 census became step `01v`. The modelling round made the edition graph the canonical data publication and the flat layer a derived projection, and added resource nodes for publisher, translator and place, one Zweig entity with a Wikidata IRI, a unified contested claim model across both gates, vocabulary v3 with dereferenceable term pages and frozen Wikidata candidates for translators and publishers. Stage 05 projects review decisions into a `review` field, and the occurrence scan covers translator and publisher names, which unlocked `unresolved` for agent subjects. The frontend gained the Overview, Explore, Data and About architecture, the data quality workbench and diacritic-folding search. The vocabulary properties became `hasContestedClaim` and `hasReviewAction`, which removed a case collision, and the repository documentation became English. [Review 0.9](../snapshots/release-review-2026-08-27.md) holds the findings of the external review.
- Evidence: `148a739`, `aefc5f9`, `1902abc`

### 2026-07-18 to 2026-08-21 — Sessions 20 to 25: Evaluation framing, editor increments, work/edition model, operator gates

- Trigger: Conceptual rounds with the operator, the editor increments 2 and 3, the Gate 1 sample gate, a maintenance round against the committed artifacts (2026-07-30) and the integration of the closed publication lines (2026-08-21).
- Found: The statement that the frontend loads its libraries from a CDN was wrong and was corrected in the maintenance round.
- Decided: Multi-edition is a level error and no extraction error. The wiki page describes a work and its bold year blocks describe editions, so first-match extraction makes publisher, place and year systematically unreliable and manual correction does not heal that. The target model is work and edition in schema.org, with evidence per edition as Web Annotation, provenance as a PROV-O sidecar, validation as SHACL with EARL and DQV, and the stable identifier schema `klawiter:edition/{pageId}-{year}-{letter}`. The four operator gates of 2026-07-18 (decompose, reconciliation in scope, print merge later, versioned patch export canonical) stand in [Governance](governance.md), Ratified scope. Evaluation is hermeneutic and qualitative, and the correction ratio is a documentation basis rather than evidence of success. Triage hints carry no metric or score, a hint expires once its field is adjudicated, and the class order is the documented review priority until a calibration exists. A separate Klawiter paper and blog post produce no tasks of the repository. EQUALIS was removed as evaluation framework.
- Changed: `pipeline/build_triage.py` reduces the verify and census reports to `docs/data/triage.json`, and edit mode shows the value-carrying source passage beside each tracked field. The knowledge folder was consolidated, the `klawiter:` vocabulary was published as Turtle and JSON-LD, and the sample gate ran (`pipeline/segment_editions.py`, `data/output/edition-samples/REVIEW.md`). The neighbourhood check of the publishable PROV profile `llmprov` moved to [Plan](plan.md), Taken over from the journal.
- Evidence: `3fc3789`, `6a52ca7`, `c32ab03`

### 2026-06-12 to 2026-06-21 — Sessions 16 to 19: Refactoring, record census, location and mojibake repair, editing layer

- Trigger: A four-lane refactoring, a round on data integrity and in-tool editing, a milestone round on two fixes, and the first editing increment.
- Found: A shared browser cache had contaminated CORS headers of external dependencies. Page 2979 lost its text at the source three minutes after creation.
- Decided: Linking to authority data is permitted and inventing values is forbidden. The census is a third verification tool beside `verify.py` and `06_validate.py`. Whether to show page 2979 is an editorial matter. The mojibake repair takes no block whitelist, because one would discard legitimate non-Latin repairs. Editor values carry the provenance `editor`, with `expert` read as a legacy alias. The deploying push stays an operator gate.
- Changed: Dead frontend code was removed, `03c_normalize.py` aligned to the step pattern, always-skipped tests activated and the documentation figures unified, and places gained Wikidata URIs as `locationSameAs`. `pipeline/census.py` reconciles records across source, canonical graph and frontend, and `apply_patches.py` overlays released corrections with provenance `editor` and an edit history per field. External JavaScript and font dependencies were vendored. The location fix and a run-wise redecode of mojibake in the transliteration block landed together. `docs/js/edit.js` types every field interaction as Accept, Correct or Add and exports `patchVersion: 2` documents.
- Evidence: `6b6ba19`, `ad270b1`, `037e7d3`, `80a664c`

### 2026-03-31 to 2026-04-12 — Sessions 10 to 15: Regression baselines, data tests, semantic testing, the limit of regex extraction

- Trigger: Implementation and analysis rounds on data quality, tests, JSON-LD validation and exploration views.
- Found: `06_validate.py` and `verify.py` had silently processed no entries. A semantic testing layer against ten pages of the live wiki found about a quarter of the compared fields wrong. The pipeline reached the limit of regex extraction, because a multi-edition page is a container of several publications treated as one flat entry, and the page title is more reliable than an extracted title. Much of the publisher gap is structural, since poems in anthologies and journal articles carry no publisher of their own.
- Decided: Testing functions is not testing data, a silent pass is worse than no test, and inputs are checked for non-emptiness. A constant is defined once, with the pipeline as its source and the frontend mirroring it. Normalization is a separate step, so extraction and cleaning stay separable.
- Changed: System regression tests against `baseline-metrics.json`, `knowledge/testing.md` with completeness, schema and cross-field tests across all entries, JSON-LD validated with PyLD and a playground, the `_provenance` block in the frontend, and the semantic testing layer. Step 03c normalizes through auditable mapping tables, and `reconcile_locations.py` gave places Wikidata identifiers and country codes. Explore gained the geography view and three timeline modes.
- Evidence: `c04fbbc`, `d3699d7`

### 2026-03-29 — Sessions 1 to 9: Repository founded, source verified, LLM gap filler, first interface and vocabulary

- Trigger: Founding and implementation rounds of the first day.
- Found: Two agents verified that the pipeline processes every main-namespace page and that page 2979 lacks its text in the source. An encoding fix that claimed no mojibake remained had left 9.1 percent.
- Decided: Only the latest revision of each page is extracted, and pages outside the main namespace are excluded by design. The LLM fills gaps and never overwrites a rule value, and mojibake repair belongs to stage 02. Verification must be broader than the repair. An entry carries a Schema.org type beside its `klawiter:` type, which gives interoperability without loss. MediaWiki-familiar users navigate by category tiles, so the landing page is orientation and no dashboard. Localhost-only editing is the security model of a static site without authentication.
- Changed: The repository took its current structure (`data/raw`, `docs` for Pages, one path module) and an English knowledge base. `verify.py` checks every field against the raw wiki, and stage `03b_llm_enrich.py` fills only empty fields with a model (Gemini) through a cache. A test suite with twenty hand-labelled entries and an LLM judge was built. The frontend took the SZD visual language and the GAMS palette, the landing page became a category portal, and `inject_provenance.py` with a localhost-only edit mode introduced the provenance classes `regex`, `llm` and `missing`. The vocabulary maps the entry types onto Schema.org with Dublin Core and the `klawiter:` namespace, and the namespace URI was corrected to the project page under the operator's account.
- Evidence: `930fae2`, `ca339ba`
