# Klawiter SHACL & Vocabulary Register

This directory holds SHACL shape files for the Klawiter Bibliography (`klawiter-rescue`). Only the three production contracts govern live pipeline outputs and Stefan Zweig Digital (SZD) delivery; the shapes of case 529 are a frozen local research pilot under regression tests and no production delivery contract.

## Active production SHACL contracts

| File | Validated artifact | Runner | Alignment to SZDO v2.2.0 |
|---|---|---|---|
| `work-edition-shapes.ttl` | `data/output/editions/work-editions.jsonld` (Gate 1 & Gate 2 canonical Work/Edition graph) | `pipeline/validate_editions.py`, `pipeline/validate_reconciliation.py` | Internal `klawiter:` + `schema:` + `oa:` + `prov:` canonical dataset |
| `flat-shapes.ttl` | `data/output/klawiter.jsonld` (derived convenience projection) | `pipeline/06_validate.py` | Internal `klawiter:` + `schema:` + `dcterms:` flat projection |
| `szd-pilot-shapes.ttl` | GAMS search RDF for `o:szd.klawiter` emitted by `szd-TORDF.xsl` | `pipeline/szd_preflight.py` | Validates the GAMS search projection aligned with `SZDO` v2.2.0 on `szdo:Manifestation`, active `szdo:name`, typed `szdo:Person`/`szdo:Organisation` contributor blank nodes, and ISO 639-2 `szdo:language` URIs, while retaining the GAMS v0.x search-projection departures (deprecated literals `szdo:pubPlace` and `szdo:publisher`, the literal fallback on `szdo:language` instead of `szdo:languageLabel`, `xsd:gYear` on `szdo:dateOfPublication`); runs without RDFS inference so `sh:not [ sh:class lrm:E4 ]` keeps the search graph apart from an LRM-ER graph |

## Frozen local research pilot (non-production)

This file validates a small case-study prototype pinned by unit tests. It does not govern the production pipeline or the `o:szd.klawiter` delivery.

| File | Scope | Script and test | Notes |
|---|---|---|---|
| `curation-529-shapes.ttl` | Entry-529 local print/wiki comparison case | `pipeline/curation_case_529.py`, `tests/test_curation_case_529.py` | Uses pilot-local placeholder namespace `https://example.invalid/klawiter-curation#`; print data are gitignored |

The deferred print-volume strand keeps its own schema at `pipeline/print_volumes/schema/print-shapes.ttl` (`https://chpollin.github.io/klawiter-rescue/vocab/print/`).

## Published vocabularies

- `docs/vocab/klawiter.ttl` (`https://chpollin.github.io/klawiter-rescue/vocab/`): authoritative RDFS/OWL register for `klawiter:` terms, published as HTML and JSON-LD via `pipeline/build_vocab_pages.py`.
- `docs/vocab/curation.ttl` (`https://chpollin.github.io/klawiter-rescue/vocab/curation.ttl#`): SKOS concept schemes for extraction methods and editorial review states. The pilots that used them were removed on 2026-12-28, and the file stays because its IRIs are published.
- Target estate ontology: `SZD/ontology/szd-ontology.ttl` v2.2.0 (`https://gams.uni-graz.at/o:szd.ontology#`), specializing `SZD/ontology/nachlass-ontology.ttl` v0.4.0 (`https://w3id.org/nachlass#`) over RiC-O 1.1, IFLA LRM-ER (`E2`–`E5`, `R2`–`R4`) and CIDOC-CRM.
