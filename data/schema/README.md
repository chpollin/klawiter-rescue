# Klawiter SHACL & Vocabulary Register

This directory holds SHACL shape files for the Klawiter Bibliography (`klawiter-rescue`). Only the three production contracts govern live pipeline outputs and Stefan Zweig Digital (SZD) delivery; the remaining shapes are frozen local research pilots kept under regression tests and are not production delivery contracts.

## Active production SHACL contracts

| File | Validated artifact | Runner | Alignment to SZDO v2.1.0 |
|---|---|---|---|
| `work-edition-shapes.ttl` | `data/output/editions/work-editions.jsonld` (Gate 1 & Gate 2 canonical Work/Edition graph) | `pipeline/validate_editions.py`, `pipeline/validate_reconciliation.py` | Internal `klawiter:` + `schema:` + `oa:` + `prov:` canonical dataset |
| `flat-shapes.ttl` | `data/output/klawiter.jsonld` (derived convenience projection) | `pipeline/06_validate.py` | Internal `klawiter:` + `schema:` + `dcterms:` flat projection |
| `szd-pilot-shapes.ttl` | GAMS search RDF for `o:szd.klawiter` emitted by `szd-TORDF.xsl` | `pipeline/szd_preflight.py`, `pipeline/szd_pilot.py` | Validates the GAMS search projection aligned with `SZDO` v2.1.0 on `szdo:Manifestation`, active `szdo:name`, typed `szdo:Person`/`szdo:Organisation` contributor blank nodes, and ISO 639-2 `szdo:language` URIs, while retaining the GAMS v0.x search-projection departures (deprecated literals `szdo:pubPlace` and `szdo:publisher`, the literal fallback on `szdo:language` instead of `szdo:languageLabel`, `xsd:gYear` on `szdo:dateOfPublication`); runs without RDFS inference so `sh:not [ sh:class lrm:E4 ]` verifies raw XSLT graph separation from `szd-pilot-standard-shapes.ttl` |

## Frozen local research pilots (non-production)

These four files validate small case-study prototypes pinned by unit tests. They do not govern the production pipeline or the `o:szd.klawiter` delivery.

| File | Scope | Script and test | Notes |
|---|---|---|---|
| `szd-pilot-standard-shapes.ttl` | 3-page compact IFLA LRM-ER (`lrm:E4`) standards RDF | `pipeline/szd_pilot.py`, `tests/test_szd_pilot.py` | Checks `lrm:E4`, `dcterms:title`, `dcterms:issued`, confirmed `schema:translator` on `SZDKLA.212.1` |
| `role-pilot-shapes.ttl` | 3-page BIBFRAME + MARC relators export (`212`, `11`, `2035`) | `pipeline/role_pilot.py`, `tests/test_role_pilot.py` | Fixture-specific contribution counts and `curation.ttl#Proposed` |
| `curation-212-shapes.ttl` | Entry-212 editorial review & SQLite journal prototype | `pipeline/curation_case_212.py` | Uses `docs/vocab/curation.ttl#` and `urn:klawiter:curation:entry-212:` |
| `curation-529-shapes.ttl` | Entry-529 local print/wiki comparison case | `pipeline/curation_case_529.py`, `tests/test_curation_case_529.py` | Uses pilot-local placeholder namespace `https://example.invalid/klawiter-curation#`; print data are gitignored |

The deferred print-volume strand keeps its own schema at `pipeline/print_volumes/schema/print-shapes.ttl` (`https://chpollin.github.io/klawiter-rescue/vocab/print/`).

## Published vocabularies

- `docs/vocab/klawiter.ttl` (`https://chpollin.github.io/klawiter-rescue/vocab/`): authoritative RDFS/OWL register for `klawiter:` terms, published as HTML and JSON-LD via `pipeline/build_vocab_pages.py`.
- `docs/vocab/curation.ttl` (`https://chpollin.github.io/klawiter-rescue/vocab/curation.ttl#`): SKOS concept schemes for extraction methods and editorial review states used by TEI `@ana` and local curation pilots.
- Target estate ontology: `SZD/ontology/szd-ontology.ttl` v2.1.0 (`https://gams.uni-graz.at/o:szd.ontology#`), specializing `SZD/ontology/nachlass-ontology.ttl` v0.3.0 (`https://w3id.org/nachlass#`) over RiC-O 1.0, IFLA LRM-ER (`E2`–`E5`, `R2`–`R4`) and CIDOC-CRM.
