# Review of the delivered outputs, 29 November 2026

This review asks whether the delivered outputs carry the canonical data completely and unchanged, with their provenance, and whether they leak anything they must not carry. It covers the flat JSON-LD `data/output/klawiter.jsonld`, the edition and reconciliation gates under `data/output/`, the frontend projection under `docs/data/`, the Wiki TEI `data/output/tei/klawiter-all.xml` with the SZD preflight package built from it, the local joint TEI corpus under `data/print/derived/tei/joint/` and the explorer indexes of run `run-z0b7bwjq`, the newest run under `data/print/derived/rdf-explorer/`. It was written by an independent review agent. Its findings are evidence for the operator and confirm nothing.

The state reviewed is commit `54cc490` with the working tree of the evening of 29 November. The figures below are a snapshot of that state. All checks were run read-only, with scripts in a scratch folder outside the repository, and no exporter, gate or pipeline stage was run with its write path. The fidelity sample uses the seed `20261129`.

## Findings

### 1. The flat JSON-LD carries LLM values without any producer mark

`data/output/klawiter.jsonld` holds 735 values that the frontend labels `llm` in `_provenance`: 258 publishers, 240 places, 236 translators and one page count. In the JSON-LD these values are indistinguishable from rule values. No entry carries a provenance term, and the dataset node carries no statement that a Large Language Model (LLM) enrichment took place, neither model, cache nor freeze date. The review state of the agent place decisions (1,457 pages `proposed`, 19 `contested`) is equally absent. Only the 19 contested places are marked, through `klawiter:hasContestedClaim`.

Page 212 shows the case. The frontend record gives publisher "Editura Ştiinţifică" and place "Bucureşti" with producer `llm`, and the TEI marks both `resp="#app-llm"`. The JSON-LD entry `klawiter:entry/212` states both as plain `schema:publisher` and `schema:locationCreated`.

The public site links the file as "the flat entry layer as JSON-LD" (`docs/js/pages.js`, line 414) without a note on unmarked values. [Data and model](../../knowledge/data.md), Provenance and review scope, already records that provenance injection happens after the JSON-LD export and is not propagated into the flat graph. The review confirms that gap and measures its reach: every consumer of the canonical flat graph receives 735 model values as if a rule had read them, which conflicts with the rule that an LLM value stays marked in every output (`CLAUDE.md`, Data Integrity).

### 2. Zweig's historical studies are typed as scholarship and lose their author

Stage 05 treats the entry type `historical-study`, derived from Klawiter's category "Historical Studies", like secondary literature. Such a record receives the type `schema:ScholarlyArticle` with `klawiter:HistoricalStudyEntry` and no `schema:author` (`pipeline/05_to_jsonld.py`, lines 480–489, and `pipeline/lib/vocabulary.py`, line 141). In the JSON-LD this affects 535 content pages (501 edition pages, 32 undetermined, 2 other). A seeded draw of these pages returns Zweig's own books, among them page 892 *Three Masters: Balzac - Dickens - Dostoeffsky*, page 2987 *Balzac. (A Biography)*, page 3081 *Macellan*, page 5031 *Svedomie proti násiliu: Castellio proti Kalvinovi* and page 1569 *Les grandes vies: Fouché - Marie-Antoinette - Marie Stuart - Magellan*. The category in the source is therefore a genre of Zweig's work, and the omission of his authorship together with the article type misstates these records. This reading rests on the category labels and the titles drawn, and a person who knows the bibliography should confirm it before the rule changes.

Two smaller cases point the other way. The 26 author pages of entry type `translation` (Klawiter's "Translations by Zweig") assert Zweig as `schema:author`, while he translated the works these pages list, and the 93 film pages (91 of kind `other`, 2 undetermined) assert him as author of a film. The frontend skips `author` (`_FRONTEND_SKIPPED_KEYS` in `pipeline/05_to_jsonld.py`) and the TEI emits no author on a publication, so the reach is the JSON-LD.

### 3. The TEI drops the contested state of five of the nineteen contested place statements

The frontend and the JSON-LD agree on 19 pages whose place stands under an open claim. The TEI marks a value `ana="#contested"` on 14 of them, plus the contested edition `klawiter:publication/4916-2016-b`.

- Page 4269 carries the flat place "Tyresö" (producer `llm`) under the open Tyresö claim. Its publication layer reads the place as "Tyresö, Sweden", and the TEI gives that `pubPlace` with `ana="#not-reviewed"`. The exporter transfers a flat review state to a layer value only where both strings are equal (`pipeline/export_tei.py`, the `put` helper of `_publications_from_layer`, around line 709). The open claim therefore leaves no trace in the delivery for this page.
- Pages 4880, 4920, 5001 and 5349 are author pages without a publication layer, whose contested place ("Jakarta?", "Kuwait", "Tashkent?", "Tirana?", each an LLM value) the TEI does not export at all, by its documented rule.

The TEI has no representation of a claim as such. None of the 17 authority claims and 10 source-revision claims of `docs/data/reconciliation.json` appears in it with its interpretations, which [TEI profile](../../knowledge/tei-profile.md), Open, lists as future work. A consumer of the SZD delivery can thus read the Tyresö place of page 4269 as an unreviewed rule value, although the project holds it open.

### 4. The canonical edition graph lacks imprints that its projection and the TEI carry

For 27 publications the publication layer and the TEI give publisher and place, while the corresponding edition of the Gate 1 graph `data/output/editions/work-editions.jsonld` gives neither and keeps the review flag `missing-location`. They lie on pages 165 (2), 279 (10), 500 (3), 793 (3), 2569 (8) and 2886 (1), for example `klawiter:edition/165-1976-a` against `klawiter:publication/165-1976-a` with "Niemeyer Verlag" and "Tübingen". The layer reads the "Place: Publisher, YEAR" statement on the first body line of a date-only header (`_body_imprint`, `pipeline/lib/publications.py`, line 417, called at line 1243), and the edition graph does not (`pipeline/lib/editions.py`, line 590). All 2,054 editions correspond one to one to a publication with the same suffix, the same year and the same review state, so the divergence is confined to these imprints. The flat JSON-LD declares the edition graph canonical for multi-edition pages (`klawiter:authorityNote`), and here the canonical graph is the less complete of the two.

### 5. The leak gate does not scan the published data

The leak check of `pipeline/print_volumes/p14_gate.py` passes: none of the 309 tracked files in its scope repeats twelve consecutive words of the print. Its scope (`LEAK_SCOPE`, line 430) leaves out `docs/data/`, `data/output/`, `data/provenance/` and `data/reconciliation/`, which are the files that reach readers. An extended scan with the gate's own functions over every tracked file outside that scope finds twelve-word matches in 273 files. Every match lies in a field that carries wiki source text (`fullBibliographicEntry`, `contentItems`, `reprints`, the value spans and `derivedFrom` of the publication files, the source excerpts of the reconciliation evidence, the three wiki excerpts of the edition samples) or in the external SZD work index. This is consistent with the early wiki having taken text from the print verbatim, which the gate's own comment states, and no field derived from the print strand was found. The gate would nevertheless not notice a print-derived value that entered the public data, because the published files are never scanned.

### 6. The TEI leaves out the flat values of 1,379 pages by its documented rule

Pages without a publication layer give a `biblStruct` only when they are edition pages. The other 1,379 pages (1,016 author pages, 139 work hubs, 131 other, 93 undetermined) carry 2,706 flat values of year, publisher, place, translator and page count in the frontend and the JSON-LD, of which 279 are LLM values, and none of them reaches the TEI. The [TEI profile](../../knowledge/tei-profile.md), State of the export, documents this. The 93 undetermined pages hold 57 years and 52 places. Since the kind rules leave a page undetermined chiefly when it names several category languages (for instance Bosnian, Croatian, Serbian), many of these are probably edition pages whose publication data the SZD delivery will lack. The exclusion is documented, and its reach was so far not stated.

### 7. Agent dispositions stand in the public data under the word "confirm"

The frontend `review` object of 1,476 records carries `fields: {"location": "confirm"}` beside `status: "proposed"` and `producer: "llm-agent"`. In the edition graph, 57 editions carry `klawiter:reviewDecision: "confirm"` and 7 `"correct"`, with `klawiter:reviewStatus: "proposed"`. The edition node names no producer for its decision. The agent origin stands only in the dataset's `klawiter:reviewContract` and in `reviewProducer` of the frontend layer. No status in any output says `confirmed`, so the states hold. A consumer reading the action rather than the state, or reading a single edition node out of its dataset, can take an agent disposition for a confirmation.

### 8. One frontend redirect key keeps a damaged title

`tests/test_record_invariants.py` passes with one expected failure: the redirect map of `docs/data/klawiter.json` holds the alias "Estasi di libertÃ" for page 2364, the page title whose byte the dump lost. The record itself empties that title by the rule `damaged-letter`, while the redirect key keeps the damaged form. The case is pinned as known (measured 2026-10-30).

### 9. The explorer data use German labels

The explorer indexes name the six fields "Jahr", "Sprache", "Verlag", "Übersetzer", "Ort" and "Seitenzahl" (`fields.json`, `cells.json`), and the dashboard shows them. The project holds that interface text is English. The counts are unaffected.

### 10. The acceptance check of states cannot see the loss of finding 3

`check_export` of `pipeline/acceptance.py`, run on the current export, passes its check `states`, and the mutation suite passes as well. The check recomputes the expected state of a layer value from the flat record under the same condition the exporter applies, equal strings (`pipeline/acceptance.py`, line 470), so the Tyresö case of page 4269 is expected to be `#not-reviewed` and passes. A check whose expectation copies the exporter's rule confirms the rule and cannot reveal that a contested statement left the delivery.

## Checks that passed

### Completeness

- The JSON-LD holds 6,725 records, one per current page, without duplicates, and 1,538 of them are redirects. The frontend holds exactly the 5,187 non-redirect records, without duplicates and without a redirect. `census-report.json` states the same identities.
- The 1,666 publication files correspond one to one to the records with `publicationCount`, each file names its own page, the counts agree, and the 3,274 publication identifiers are unique, as `_meta.publicationCoverage` states.
- The TEI holds one source `bibl` for each of the 4,758 content pages and no other page. Each of the 3,274 layer publications stands in exactly one `biblStruct`, each of the 1,713 edition pages without a layer in exactly one `biblStruct` from its flat record, and each of the 1,189 author pages as exactly one `person`. No `@corresp` occurs twice.
- The 2,054 editions of the Gate 1 graph and the 2,054 publications with an `editionId` correspond one to one, with equal suffix, year and review state.
- The contested-claim graph and the frontend projection hold the same 27 claim identifiers.

### Fidelity

- All thirteen flat fields shared by the frontend and the JSON-LD (title, year, publisher, place, translator, page count, language name and code, categories, full entry text, all years, all places, original title) agree on all 5,187 records, 67,431 field comparisons without a difference.
- For all 1,713 flat-record `biblStruct` elements, every flat value of title, year, publisher, place, translator, page count, language and language code stands in the TEI with the frontend's producer as `@resp` and its field state as `@ana`, 9,157 values without a difference.
- For all 3,274 layer publications, title, publisher, places, language, credits and year stand in the TEI (18,247 values), and the `biblStruct/@ana` equals the publication's `reviewStatus` throughout.
- The text of every TEI source `quote` equals the record's `fullBibliographicEntry` on all 4,758 pages.
- The seeded sample of 192 values (98 flat values in twelve strata of producer and page function, with twelve per LLM stratum, and 94 publication values in strata of page function and field) compared value, producer, review state and source passage between projection, JSON-LD and TEI. It found no difference in value, producer or state. Seven differences between a language value and the category its `@source` points to ("English" against "Secondary Literature / Authors (English)") are derivations from the category and no fault.

### Provenance

- The TEI marks all 304 LLM values it carries `resp="#app-llm"`, and no LLM value appears under a rule producer. Of the 431 LLM values it does not carry, 110 lie on pages whose layer reads the same string by rule, 42 on layer pages whose layer reads another value, and 279 on pages without a `biblStruct` (finding 6).
- No output contains a `schema:sameAs` triple, and the RDF expansion of both graphs during the SHACL run yields none. `publishable-links.json` is empty, the reconciliation summary reports no confirmed decision and no published link, every location decision of an agent is `proposed` or `contested` with `decisionProducer: "llm-agent"`, and no `@ref` in the TEI names an authority for a value (the one external `@ref` is the GND identifier of the editing archive in the header).
- No record, publication, edition or TEI value carries the state `confirmed`. The one open work binding, `klawiter:edition/4916-2016-b`, is contested in the edition graph, the publication layer and the TEI.
- The joint TEI corpus carries 6,764 `samePublicationAs` relations, all `ana="#local-proposed"`, as its manifest states.

### Leaks

- The leak check of `p14_gate.py`, run through its own functions without the rebuild and export stages, passes on its 309 files.
- No public output under `docs/` names a print object identifier, a concordance claim or a print record. The print addresses it carries are those the wiki text cites.
- The versioned TEI holds wiki data only, and the export with print records exists only under `data/print/derived/tei/`.

### Validity and determinism

- The flat JSON-LD conforms to `data/schema/flat-shapes.ttl` (240,020 triples) and the edition graph to `data/schema/work-edition-shapes.ttl` (53,879 triples), validated in memory with pySHACL.
- `pytest` over `test_census`, `test_rdf_field_preservation`, `test_schema`, `test_record_invariants`, `test_tei_export`, `test_source_inventory` and the four explorer data tests: 118 passed, one expected failure (finding 8).
- `check_export` of `pipeline/acceptance.py`, called on the existing `klawiter-all.xml` with the project profile and the pinned TEI P5 4.12.0 schema from `data/cache/`, passes all seventeen checks (well-formed, tei-all, deterministic, unique identifiers, header, source text, pointers, pointed segments, publications, values, producers, states, passages, field ledger, no print text, profile schema), and the mutation suite catches every mutant. Two in-memory builds are byte-identical to each other and to the file on disk (SHA-256 `9467354…`), so the export is current and deterministic. The tracked samples `klawiter-212.xml` and `klawiter-212-3-1010.xml` equal their in-memory rebuilds.
- The SZD preflight package of 29 November (`data/cache/szd-preflight/szdkla-3e8t7gw0`) has the same SHA-256 as the current `klawiter-all.xml`, and its report records the profile, tei_all and SZD data gate as passed. The preflight itself was not rerun, because it renders in the SZD checkouts.
- The joint TEI corpus matches the hash its manifest records, and its four archived inputs, among them `docs/data/klawiter.json` and the concordance, are byte-identical to the current files. It has no duplicate identifier.

### Explorer indexes

- `cells.json` holds the 4,758 content pages once each, with the page kinds of the canonical data, and 31,613 print objects once each, and its years equal the flat years on every page.
- `fields.json` covers the same 4,758 pages. Its LLM counts per field (140 publishers, 106 places, 57 translators, one page count) add up to the 304 `#app-llm` values of the TEI, and its freshness check compares 5,756 values with none differing.
- `network.json` reads the concordance whose hash the joint corpus archives. Its 1,074 components hold 3,538 print objects and 2,004 targets, each once, and its shape and class counts add up to these totals for components, objects and targets. The overview classes (28,075 without, 2,446 with one, 1,092 with several targets) add up to the 31,613 objects and agree with `cells.json`.
- `works.json` covers exactly the 1,666 pages with a layer, with the publication count and the number of translation statements of each page.

## What this review could not check

- The SZD preflight and the GAMS rendering were not rerun. The review relies on the recorded report and the identical package hash.
- The print-side contents of the joint corpus and the explorer (print values, print spans) were checked only for counts and identities, not against the PDF pages.
- That the overlaps with the print (finding 5) are wiki text in the sense of the source, and no text an earlier pipeline copied from the print into wiki fields, was inferred from the field names in which they stand. The matched words were not inspected, to keep them out of this file.
- Scholarly correctness of any value beyond its agreement across the outputs.

## Recommendations, ordered by effect

1. Carry the producer into the flat JSON-LD (finding 1). Stage 05 already holds `_provenance` per field when it writes the frontend. Emitting it in `klawiter.jsonld`, for instance as a `klawiter:fieldProvenance` node per entry with the field and producer class, or at least a dataset-level `prov:wasGeneratedBy` for the enrichment run with the list of affected fields, would close the gap that `knowledge/data.md` records. Until then, `docs/js/pages.js` should say beside the link that model values in the JSON-LD are unmarked. Code: `pipeline/05_to_jsonld.py`, `pipeline/inject_provenance.py`.
2. Have a person confirm the reading of "Historical Studies" and, if it holds, give `historical-study` the author and a book or work type of Zweig's primary works (finding 2). Code: `pipeline/05_to_jsonld.py`, lines 480–489, `pipeline/lib/vocabulary.py`, line 141. Review the author assertion for `translation` author pages and film pages in the same step.
3. Bind a flat review state to the layer value by the claim subject or the place reading instead of string equality, and give the TEI a stand-off representation of open claims (finding 3). Code: `pipeline/export_tei.py`, `_publications_from_layer`. A check in `pipeline/acceptance.py` that derives its expectation from the claims rather than from the exporter's equality rule, so that every contested page of the projection carries `#contested` in the export or is named with its reason, would make the loss visible (finding 10).
4. Let the edition graph read the body imprint the layer reads, or record the difference as a declared divergence (finding 4). Code: `pipeline/lib/editions.py`, line 590, and `pipeline/lib/publications.py`, `_body_imprint`.
5. Extend the leak check to the published data with a field-aware scan that exempts the fields carrying wiki source text by name and fails on a match anywhere else (finding 5). Code: `LEAK_SCOPE` and `versioned_texts` in `pipeline/print_volumes/p14_gate.py`.
6. State the reach of the TEI exclusion in the TEI profile and put the undetermined pages to the operator, since they are the group most likely to hold publications (finding 6).
7. Name the producer on each edition node that carries an agent disposition, and rename the frontend `review.fields` action or put the state beside it, so that "confirm" cannot be read as a state (finding 7).
8. Translate the explorer field labels (finding 9) and repair or drop the damaged redirect key of page 2364 (finding 8).
