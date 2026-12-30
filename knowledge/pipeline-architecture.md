---
title: Pipeline Architecture
aliases: [pipeline, extraction, transformation, production runner]
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: maintained
language: en
version: 1.1
tags: [pipeline, reproducibility, provenance]
created: 2026-03-29
updated: 2026-12-30
authors: [Christopher Pollin]
template:
  name: Vorlage Architecture
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [data, testing, frontend-architecture, governance]
---

# Pipeline architecture

## Execution

The pinned environment and the complete production run are established with the following commands:

```bash
python -m pip install uv==0.12.5
python -m uv sync --locked
python -m uv run python pipeline/run_pipeline.py
```

The default run uses the versioned LLM cache, requires no API key and executes no network request. `--llm-mode off` disables the frozen enrichment. `--llm-mode live` is an explicit recomputation with `GEMINI_API_KEY`; its working cache becomes productive only after review and adoption into `data/provenance/`.

Partial ranges are selected via stage identifiers:

```bash
python -m uv run python pipeline/run_pipeline.py --from-stage 03 --to-stage gate2 --no-postprocess
```

The runner terminates on the first error. Paths come exclusively from `pipeline/lib/config.py`.

## Stages

| Stage | Input | Task | Main output |
|---|---|---|---|
| `01` | SQL and BLOBs | extract pages, slots, text addresses and revision dates | `01_extracted.csv`, `01_pagelinks.csv`, `01_revision_dates.csv` |
| `01v` | dump and extract | enforce row identity dump = extract (stage 01 census, hard failure) | census check |
| `02` | extracted texts | repair UTF-8-as-Latin-1 mojibake | `02_encoding_fixed.csv` |
| `03` | repaired texts | parse wiki markup and bibliographic fields | `03_parsed.csv` |
| `03b` | parse result, frozen cache | fill missing fields only | `03b_llm_enriched.csv` |
| `03c` | enriched values | normalize values and discard inadmissible values | `03c_normalized.csv` |
| `04` | normalized values | classify entry types and periods | `04_classified.csv` |
| `gate1` | classified source, modelling decisions | produce work/edition graph and queue | `data/output/editions/` |
| `gate1v` | Gate 1 artifacts | check schema, selectors, IDs, queue and determinism | validation and EARL |
| `gate2` | Gate 1, location data, SZD index, decisions | produce candidates, claims and publishable links | `data/output/reconciliation/` |
| `05` | classified data, publishable links | produce JSON-LD and frontend data | `klawiter.jsonld`, `klawiter.json` |
| `06` | JSON-LD | produce schema and quality report | `quality-report.json` |

Thereafter follow round-trip verification, census, provenance projection, triage, page patch replay, local title queue generation, the generation of the dereferenceable vocabulary term pages together with the index page (both deterministic from the term register `docs/vocab/klawiter.ttl`, grouped by its banner sections) and the final Gate 2 check.

## Extraction and Encoding

Stage 01 reads MediaWiki tables and external text stores directly. A database server is not required. The extractor preserves page, text and BLOB IDs so that every later statement can be traced back to the source. It decodes the page-link titles as UTF-8, which earlier arrived misread as Latin-1 and left every non-ASCII link target unresolvable. It also detects the pages the wiki's Redirect fixer account overwrote, walking back from `page_latest` over the fixer's revisions to the last human revision, and compares the result with `data/reconciliation/source-revision-decisions.json`. A restored page is extracted from that human revision, and any disagreement between detection and decisions stops the run. [Data](data.md#pages-overwritten-by-the-redirect-fixer) holds the rule and the cases. From the same revision table it writes the first and last revision of each page without the fixer's revisions, with the parent of the first one, to `01_revision_dates.csv`, which stage 05 reads ([Data](data.md#revision-dates)).

Stage 02 repairs known mojibake sequences section by section and idempotently, decodes HTML character entities (`&nbsp;`, `&#91;`, `&#93;`), and strips stray Arabic kasra combining marks (U+0650) that the source places before Latin letters. The repair is adopted only where the byte sequence validates as UTF-8, and the repair takes no block whitelist, because one would discard legitimate repairs of non-Latin text. Because of entity decoding, all downstream publication and Gate 1 slice offsets and SHA-256 hashes address the stage 02 text rather than the raw SQL dump bytes.

Stage 03 combines structural wiki parsing and evidence-bound patterns. With bold-set edition headers such as `[1939]` or `[ca. 1965]`, the MediaWiki page title stays authoritative; the header is not emitted as a work title. The same fallback applies where the first line is a statement rather than a title, meaning a citation of an article in its container, a cross-reference, a credit, an extent, an imprint, an annotation, a label such as "Volume:" or a wiki heading (`NON_TITLE_CLASSES` in `03_parse_entries.py`). The corpus writes quotation marks escaped, so the quoted-title pattern rarely applies, and before this rule every article page carried its full citation as title. Empty source pages keep their page title as a stub. An author page keeps its page title as record title even where the compiler titled it by a reviewer's initials, because the interface marks such a title as an author name and the article title stays in the publication layer.

Stage 03 reads year, publisher, extent, location and translator of a page with a publication layer from its first publication (`publications.first_publication_fields`), so the flat record never mixes publications. This includes the cited publications of author pages, whose thesis citations alone keep the binding check, because they state no imprint. A page without a publication header that opens with the citation of a text in a volume or journal takes its title, year and place from that citation (`publications.page_citation`, `labelled_title`, `cited_year`, `cited_place`), not from a remark after the page numbers. Other headerless pages bound extents to `first_statement_span` and cut location/statement binding before `. Source: ` citations. Years skip quoted and linked titles, glosses after a title, life spans, issue numbers, URLs and printing counts; publishers skip editor credits and prose; a bracket gloss yields no place; the original title is the bracket after a translation header. The dump's quote escape stays in stage 01, because the reviewed Gate 1 selectors and hashes are defined on the dump form, and is resolved once at value level (`encoding.unescape_dump_quotes`) in stage 03c and in the publication layer. Each extractor also returns the raw span it read its value from, and stage 03 writes these spans to the `field_spans` column, which stages 03b to 04 pass through.

## Frozen Enrichment

Stage 03b fills empty fields only. It overwrites no parser value. The production cache contains result, source identifier and model provenance. The output is checked again for type, whole-word occurrence in the source (page counts need a page token) and encoding: a value that arrived as a Latin-1 or CP1252 misreading of UTF-8 bytes is repaired by the byte round-trip and recorded under `encodingRepairs` in the enrichment report, one the round-trip cannot restore is dropped, and a publisher value stating a contribution credit is refused. `inject_provenance.py` turns each recorded repair into a field-scoped review hint on the entry it reached. The separate local working cache is not part of the reproducible input.

Stage 03c brings every flat value out of the dump form (`encoding.source_value`, quote escape and whitespace runs) and empties a value that keeps a letter whose bytes were lost (`encoding.has_damaged_letter`), naming the field in `encoding_damaged_fields`. It then normalizes places of publication, translators and pagination and discards values whose form or value range violates the documented contract. Lower coverage is admissible where it removes an undocumented statement.

## Gate 1: Segmentation

`pipeline/lib/editions.py` selects the ratified multi-edition corpus via the supported header schema. Since algorithm version 1.3 its header split keeps a place qualifier with its place and divides a co-imprint into publisher/place pairs, the same rule the publication layer applies, so edition nodes such as `54-1981-a` no longer carry a bare country as their place. Since version 1.5 it reads the reviewed location stock `docs/data/locations.json`, recorded with its hash under `placeEvidence` in the manifest, to take a lone attested segment as a place, its values leave the dump form, and a year heading before a page locator is no edition header. The change removed the 23 nodes of page 3757 with that page and changed publisher, place or description of 64 nodes, among them `4101-1947-a` and `4353-1931-a`. Since algorithm version 1.6 (`data/output/editions/manifest.json`), `pipeline/lib/editions.py` widens bold year headers to ranges, lists, approximate, uncertain, reprint, copyright, full dates, decades and bounds (`HEADER_YEAR`), handles body imprints on date-only headers and multi-volume `&` / `p. and ` extents without inheriting Vol. 1 extents onto sets, and writes moved identifiers to `data/output/editions/id-mapping.json`. Each block begins at an edition header and ends at the next header or at the end of the page. `pipeline/segment_editions.py` produces works, editions, exact text selectors, annotations, documented carriers and statement states.

The 76-case sample was reviewed by two independent agents and reconciled by an independent stronger verification agent. Corrections and the adaptation case are held under `data/reconciliation/edition-modeling-decisions.json`, where the delegated adaptation reading on page 4916 is stored as an agent proposal (`propose`) and the claim stays open until a person decides. No uncertain case is confirmed automatically, and a decided claim is applied only from a recorded `resolution` by a confirming producer.

## Gate 2: Reconciliation

`pipeline/lib/reconciliation.py` forms candidates from four frozen sources, historical location candidates, independent location review, the SZD work index and the Wikidata comparison for translator and publisher names (`data/provenance/agent-reconciliation.json`, threshold five occurrences). Decision inputs under `data/reconciliation/` stay separate from these. The refreezing tools `reconcile_locations.py` and `reconcile_agents.py` contact the network only with the explicit switch `--i-am-refreezing`; the production run stays network-free.

The publication rule reads as follows. Only a documented `confirm` or `correct` decision produces a relation in `publishable-links.json`. `unresolved` produces a source-bound `klawiter:ContestedClaim`. `reject` preserves the negative decision, yet publishes no link.

In `docs/data/locations.json` the field `wikidataId` keeps the QID of the first automatic matcher, which Gate 2 lists as a candidate also when a decision refused it. The coordinates belong to the decided QID, which `coordinatesFrom` names where it differs. `pipeline/reconcile_locations.py --i-am-refreezing --coordinates-only` sets them from `data/provenance/location-coordinates-wikidata.json` without network. A reader who needs the identity of a place takes it from the decision. A place whose decision names no QID stays off the map.

Source occurrences are documented from `04_classified.csv` with page ID, text ID, line number, exact text and SHA-256. Multi-part location values use a documented component-set match, which counts only where one imprint contains every component. The same scan collects the occurrences of translator and publisher names via the field carrying the name, and names the field name in every occurrence; the Gate 2 check requires, for every agent subject with a candidate, either an occurrence or a spelled-out null finding. New curation patches replace no history; the previous decision is preserved in `supersedes`.

## Export and Interface

Stage 05 adopts from Gate 2 exclusively confirmed links. The flat JSON-LD file preserves all current page records and emits `klawiter:fieldProvenance` (`regex` or `llm`) per valued tracked field, validated by `data/schema/flat-shapes.ttl`; stage 05 also writes `docs/data/overview.json` for fast public landing-page startup. Its dataset description states the release scope, the compiler as creator, the responsible editor, the CC BY 4.0 licence and the version, which it reads from `pyproject.toml`, the single version source. A redirect withheld under a source-revision decision resolves no reference, and a restored page carries its decision as `sourceRevision` in the frontend record. References and redirects resolve in the main namespace, and the redirects that resolve nowhere go to `data/output/unresolved-redirects.json`. A record carries the `revisionDates` of its page wherever a counted revision exists, and a field a rule emptied stands in `ruleGaps`. The frontend file removes redirects and adds a redirect map. `inject_provenance.py` adds field provenance from exactly the selected LLM mode.

Stage 05 also builds the publication- and contribution-scoped layer of the frontend record. `lib/publications.py` segments the page's source text with `lib.editions.segment_page`, so the layer shares Gate 1's boundaries, identifiers and extents without changing the Gate 1 artifacts. It reads one further frozen input, the reviewed location stock `docs/data/locations.json`, which attests the place names that let a header with more than two comma segments be split into a publisher and several places. Stage 03 reads the same stock for the flat publisher, which follows the publication imprint. The records are written one file per source page into `docs/data/publications/`; the directory is rewritten on every run, so a page that loses its layer leaves no file behind. The main dataset keeps only the page-level summary, and `klawiter.jsonld` is unaffected. [Data](data.md) holds the field contract. Stage 05 maps the `field_spans` of a record and the regions the publication layer holds into the displayed text (`lib/value_spans.py`) and writes the position of every value as `fieldEvidence` and `valueSpans` ([Data](data.md#value-positions)). It fails where its replay of stage 03's markup removal does not reproduce a page's delivered text. A released field patch replaces the position of the value it sets by the gap `editor-value`. Stage 05 also classifies each content page (`lib/page_kinds.py`) and reads the print addresses its text cites (`lib/print_addresses.py`), both into the flat JSON-LD and the frontend record ([Data](data.md) names the frontend schema).

`docs/data/reconciliation.json` is a deterministic projection of candidates, decisions, open claims and edition claims. Run timestamps are held only in audit and manifest artifacts and do not alter this public data file.

## Patch Replay

Stage 05 binds [released publication titles](../data/corrections/README.md#missing-publication-titles) to the fresh publication layer before writing the page files. An accepted title gets its own span and editor provenance. The TEI export records confirmation on the title while preserving the publication’s status and any applicable dispute. The original Wiki text and page heading stay intact. The `titles` step rebuilds the local queue from publications still missing a title. Suggestions in `pipeline/data/title-suggestions.json` are agent proposals bound to a source hash. They never enter the export by themselves.

`pipeline/apply_patches.py` applies released field corrections from `data/corrections/`. Reconciliation patches are read in during the Gate 2 rebuild. Field replay checks the versioned envelope, permitted fields/actions, positive integer targets and timezone-aware timestamps. Malformed inputs or unknown targets fail before frontend persistence; old-value drift is reported but remains authoritative replay. It does not independently verify a field patch against source evidence. Reconciliation has its separate subject/evidence contract. See the [patch-store contract](../data/corrections/README.md). Canonical field-correction propagation remains open.

## Downstream delivery and audit modules

Outside the core stages `01`–`06` of `run_pipeline.py`, the active Wiki-only Stefan Zweig Digital delivery and quality-assurance chain consists of nine standalone modules documented in [pipeline/README.md](../pipeline/README.md), [TEI profile](tei-profile.md) and [Testing](testing.md):

- `pipeline/export_tei.py`: projects the canonical Wiki data and frozen `SZDKLA.<page>.<n>` register (`data/provenance/szd-edition-ids.json`) into `data/output/tei/klawiter-all.xml`.
- `pipeline/link_rule.py`: decides by fixed conditions and from frozen evidence which Wikidata links count as confirmed by rule, into `data/reconciliation/link-rule-decisions.json`, which the export reads.
- `pipeline/szd_register_links.py`: links names and titles of the export to the registers of Stefan Zweig Digital by fixed rules, into `data/reconciliation/szd-register-links.json`.
- `pipeline/tei_delivery.py`: derives the delivery file `data/output/tei/SZDKLA.xml` from the export and compares the two ([TEI profile](tei-profile.md#export-and-delivery-file)).
- `pipeline/lib/tei_coverage.py`: measures exact word-character coverage of `<standOff>/<quote>` via `@source` segments and `string-range()` pointers, partitions uncovered lines into 14 deterministic domain categories and guards `.github/tei-coverage-baseline.json` (`tests/test_tei_coverage.py`).
- `pipeline/publication_audit.py`: audits publication records corpus-wide for structural contradictions (contents pagination exceeding extent, duplicate edition/note strings, place-equals-publisher collisions, empty imprints and missing titles).
- `pipeline/acceptance.py`: verifies the TEI export over all content pages against expectations from the canonical data ([what this shows and what not](testing.md#limits-of-what-is-asserted)), `klawiter-tei.rng`, pinned `tei_all` and `pipeline/tei_mutations.py`.
- `pipeline/szd_preflight.py`: builds a Wiki-only `SZDKLA.xml` delivery candidate, validates it against the SZD data gate, DE/EN HTML renders, `szd-TORDF.xsl` RDF projection and `data/schema/szd-pilot-shapes.ttl`, and compares saved GAMS datastreams with the TEI (`--readback`).
- `pipeline/gold_standard.py`: draws samples, writes source packets without extracted values and compares two independent readings with the export or the publication layer.

Inside stage 05, `pipeline/lib/passages.py` marks what a block says about other publications ([Data](data.md#passages-about-other-publications)), also for the extents of Gate 1. `pipeline/lib/citations.py` reads the plain citations on author pages, from which `lib/publications.py` makes publications.

## Repeatability

Both gates rebuild their core documents inside the validators, and CI compares the result with the reviewed manifests of Git HEAD ([Testing](testing.md#ci-reproduction-boundary)).

Historical repeated-run evidence remains in the journal and run audits. [Status](status.md) records the current verified state. Two consecutive full runs reproduce every compared deterministic file, including the ignored candidate and queue artifacts and the vocabulary files. A local success is not a claim that remote CI has already run.

## Limits

- Four source pages have no delivered text body; one of them is bibliographic.
- On pages without a publication layer, flat fields can mix publications, including compound pages outside Gate 1 selection.
- Frozen enrichment coverage is reported in `data/output/llm-enrichment-report.json`; it is not a guarantee of semantic completeness.
- Live enrichment is deliberately not a component of the default run.
- External expert review can extend the agentic evidence, yet does not change the technical repeatability.

Current results are held in [[status]], the operator's acceptances in [[governance]], the check commands and the limits of what is asserted in [[testing]].
