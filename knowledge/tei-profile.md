---
title: "TEI profile: the delivery format for Stefan Zweig Digital"
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: draft
language: en
created: 2026-10-30
updated: 2026-12-28
template:
  name: Vorlage Specification
  version: 0.3
  url: https://dhcraft.org/Promptotyping/promptotyping-document/specification
related: [print-wiki-merge, data, governance, plan]
---

# TEI profile: the delivery format for Stefan Zweig Digital

The operator decided on 2026-10-30, as the side of Stefan Zweig Digital, that the bibliography is delivered as TEI, so that it stands in the data repository of Stefan Zweig Digital beside its other holdings and its pages can be rendered there. This settles the first of the two delivery routes of [Merged bibliography](print-wiki-merge.md), Merged bibliography and delivery. The TEI is a projection: `pipeline/export_tei.py` builds it from the canonical data on every run, and nothing is curated in it. The schema is `docs/schema/klawiter-tei.rng`, a RELAX NG grammar of the subset the profile uses, chosen over an ODD by the operator for compactness; `tests/test_tei_export.py` validates the export against it and resolves every internal pointer, which RELAX NG cannot. The profile is in use for the Wiki-only delivery since 2026-12-18. Its agreement on a sample object with print sources is open.

## Delivery decisions

The operator decided on 2026-10-30, in the course of the day, after the first local page and in a question batch:

- The bibliography is one GAMS object, `o:szd.klawiter`, like the other holdings of Stefan Zweig Digital.
- It is rendered by a stylesheet of its own, `szd-klawiter.xsl`, in the design of Stefan Zweig Digital, because the existing stylesheets select `biblFull`; the RDF stylesheet of Stefan Zweig Digital needs a branch for the object as well.
- The page in Stefan Zweig Digital is a publication for readers and shows no provenance: no producer, no review state, no marked passages. Producer, state and evidence are for the curation tool of this repository; the TEI carries them as data, and the publication does not render them. Readers are led through Klawiter's categories, as in the wiki, before they reach the entries.
- Unreviewed data go to the production instance, marked as not reviewed (operator decisions of 2026-12-18 and 2026-12-28, [Governance](governance.md#operator-principles)). GAMS Staging is out of use.
- A page whose entry yields publications gives them as publications whatever its page kind, because the publication layer reads the entry and the page kind only sorts pages (page 54, a work hub with 31 editions).
- An author page becomes a person with the contributions it lists, each linked to the publication it stands in, not a publication of its own (page 1605, a foreword in a 1998 volume).
- The bibliography enters the search of Stefan Zweig Digital through an RDF branch, and each of Klawiter's categories is its own view, provided GAMS passes view parameters to the stylesheet. The existing menu item Bibliography under Index points to the object instead of the external site.
- The work in the repositories of Stefan Zweig Digital builds on the branch `gams-www-split` and is committed there locally (superseded on 2026-12-23 when `gams-www-split` merged into `SZD` `master`).

## What the profile takes from Stefan Zweig Digital

Stefan Zweig Digital has no schema; its encoding patterns are described from its data in the data repository (`SZD/knowledge/data-model.md`, `collections.md`). The profile follows them where they apply:

- the header pattern, with the publisher, licence and an object PID `o:szd.klawiter` in `publicationStmt`;
- one `listBibl` in the body;
- identifiers after the pattern `{COLLECTION_CODE}.{NUMBER}`, here `SZDKLA`, never reassigned once given;
- machine-readable dates in attributes beside the text of the source;
- `@ref` for authority identifiers, confirmed links and, since the decision of 2026-12-18, links two LLM agents agreed on. The link stands on the element of the value, whose `@resp` and `@ana` describe the reading of the value. The TEI therefore does not say who proposed the link, and about half of the linked values are marked `#not-reviewed` instead of `#proposed` ([Open](#open)).

## Where it departs, and why

- A record is a `biblStruct`, not the `biblFull` with `msDesc` of the holdings of Stefan Zweig Digital, because Klawiter describes publications, not items an archive holds.
- Each value carries `@resp` (its producer in `appInfo`: the parser rules, the derivation rules, the language model that filled gaps, the LLM agents that proposed links to the work index, the concordance or an editor) and `@ana` (its statement state in `classDecl`). Where a passage of Klawiter's entry can be located, `@source` points to it in `standOff`. Stefan Zweig Digital records uncertainty only as `@cert` on dates, which would drop what this project is about.
- Klawiter's entries stand in `standOff/listBibl[@type='sources']`, with page and revision, the page title and categories, the print addresses the entry cites, and the entry text unaltered with one `seg` per passage a value points to; passages nest, and a passage crossing another is addressed by a `string-range()` pointer. The entries stay out of the header because the Dublin Core mapping of GAMS reads the header's first title; `sourceDesc` names the wiki and its dump only. Text no value was read from stays unmarked, so it can be told from what was read.
- A value keeps the spelling of the source (Ştiinţifică with cedillas as Klawiter wrote it); normalised forms are not yet part of the profile.
- Statements between a source and a publication are `relation` elements in `standOff`, with producer and state, so a proposed identity of a print record and a wiki page is never encoded as structure.
- User-facing text is not bilingual, because Klawiter's text is English and the values are its words; only the header titles follow the bilingual pattern.

## Print records

In the corpus export with print records, each print record enters as an identifier and checksum in the source list, linked to the wiki entry by their proposed claim (`relation[@name='samePublicationAs']` with `@mutual`), never with print text, because the rights to the print volumes are unresolved ([Project](project.md)). Each distinct print source has one XML identifier across the local document, even when several proposed claims cite it. An identifier with conflicting fingerprints invalidates that export. An export with print records is written under `data/print/derived/tei/` and stays local; the versioned export under `data/output/tei/` holds wiki data only.

## State of the export

The export covers every content page (4,758 Wiki pages) with 0 pending D2 publication or contribution fields in `FIELDS` of `pipeline/export_tei.py`. Every page gives one `biblStruct` per publication of its publication layer, whatever its page kind; an edition page without a layer gives one from its flat record, and other pages without a layer give none. The Wiki text of such a page still stands in `standOff`, and Stefan Zweig Digital shows it and finds it in the search ([Specification](specification.md#requirements), R21). An author page gives a person in `standOff/listPerson`, and the publications its layer reads are its contributions, each linked to the person by `author/@ref`, with `analytic` and `monogr` where the contribution stands in a container. Plain citations on author pages belong to the layer since 2026-12-28. An author page without a layer is a person without contributions, because nothing is invented from its flat record. Publication identifiers are frozen in `data/provenance/szd-edition-ids.json`, which grows only by identifiers for new publications (`--register-new-ids`). Contribution `<biblScope unit="page">` elements carry page ranges as text content without `@from`/`@to` so the export passes unmodified `SZD/scripts/check_data.py` with 0 findings. Under the operator decision of 2026-12-18, two-agent-consensus authority decisions emit external `@ref` links and `sameWorkAs` work relations as proposals (`#confirmed` remains 0 and Gate 2 `publishable-links.json` stays empty; current counts and SHA-256 live in [Status](status.md#delivery-to-stefan-zweig-digital)). `pipeline/acceptance.py` checks the export over all pages against tei_all and against values it recomputes from the canonical data, and the acceptance view shows the result ([Plan](plan.md), Program). The faults the first export had (altered source text, fixed states, collapsed publications, monographs from author pages, lost passages, print records in `sourceDesc`) are closed by these checks; the profile schema and a mutation suite, whose wrong documents must each fail a check, belong to these checks.

## Local joint research corpus

The local TEI corpus brings together the Wiki TEI, native TEI descriptions of all structured print objects, apparatus and distinct PDF record anchors, and a stand-off concordance. A proposal links its particular print object to the Wiki publication when the original target names a publication. A page-scoped proposal links to the Wiki source page. The claim ID, rule and proposed status remain visible in TEI. The original concordance and other generated claim inputs remain in the embedded source archive, which also preserves the structured Wiki projection and the complete print JSON-LD chunks.

The archive preserves the supplied structured snapshots. Only content pages enter the Wiki bibliography. Additional structural records remain in the Wiki snapshot, and detailed source selectors and provenance remain recoverable from the archived data. The generator verifies the corpus against the pinned TEI P5 RELAX NG schema, checks unique document identifiers and proposal pointers and verifies the embedded source fingerprints. [Command](../pipeline/README.md#local-joint-tei-corpus)

The research corpus stays in the ignored print tree. Its draft identities require editorial decisions before use in a reconstructed bibliography. The production coverage and approval criteria are in [Plan](plan.md#m2-merged-and-accepted). The separate Wiki-only package keeps the dedicated SZD profile and goes directly to production.

## Local SZD preflight

The reproducible [preflight command](../pipeline/README.md#local-szd-preflight) builds a Wiki-only candidate, checks its single `o:szd.klawiter` PID, the project profile and pinned TEI P5, and runs the SZD data gate against the candidate. It builds both language variants for a real publication category and compares RDF manifestation identifiers against the complete TEI publication inventory. A regression probe checks the organisational translator in the RDF of Wiki page 5746.

The output separates `ingest/SZDKLA.xml` from the local HTML, RDF and checksum report. The report identifies the two SZD revisions used. The preflight reads the sibling checkouts `SZD` and `ZIMLAB/szd` (the local folder of gams-www) unless `--szd` and `--www` name others. It covers all TEI checks (including `klawiter-tei.rng` and pinned `tei_all` 4.12.0), unmodified `SZD/scripts/check_data.py` with 0 findings (`@ref`/`@target` checks; `<relation passive>` `sameWorkAs` targets are not checked by `check_data.py`), DE and EN HTML renders (`szd-klawiter.xsl`, probed on `SZDKLA.212.1`), and RDF projection (`szd-TORDF.xsl`, which since `gams-www` `041254c` types every Klawiter contributor blank node as `szdo:Person` or `szdo:Organisation` and maps `cmn` to ISO 639-2 `chi`, validated by `pilot:AgentNodeShape` in `data/schema/szd-pilot-shapes.ttl`; `_check_search_fields` checks `title`, `pubPlace`, `publisher` and `dateOfPublication` across all manifestations, while contributor checking covers the `SZDKLA.5746.1` probe and `szdo:language` is validated by SHACL). `SZD/ontology/szd-ontology.ttl` v2.1.0 (`nachlass:` v0.3.0) aligns with `gams-www` `041254c` on `szdo:Manifestation`, active `szdo:name` and `szd-shapes.ttl` Shape 7 (`szdo:surname` or `szdo:name`), while `041254c` retains the GAMS v0.x search-projection departures (literal `szdo:pubPlace`/`szdo:publisher`, literal fallback on `szdo:language` for `sh`, and `xsd:gYear` on `szdo:dateOfPublication`); the full schema register distinguishing active production contracts from frozen local pilots is in [data/schema/README.md](../data/schema/README.md). The authors of author pages, which a publication names only by `author/@ref`, are resolved from `standOff/listPerson` and stand in `szd:author` and the full text since the release of 2026-12-28. `SZDKLA.xml` was placed in `SZD/data/Klawiter/SZDKLA.xml` on `master`. The current delivery file, its checks and their counts are in [Status](status.md#delivery-to-stefan-zweig-digital).


## Registered editions and selected values

The local pilot for Wiki pages 212, 54 and 5746 uses a [registry](../data/provenance/szd-pilot-edition-ids.json) keyed by the source publication, or by the Wiki edition page where it supplies the only publication. The identifiers use the existing GAMS anchors at the time of assignment. The registered assignment survives a change of order. An unknown source key or duplicate identifier fails validation and needs an explicit registry decision. The registry is scoped to these pages.

The pilot saves the Wiki records, scoped publication layers, registered identifiers and input hashes in `selection.json`. It creates one `SZDKLA.xml`. The existing SZD transformation produces `rdf/pilot/SZDKLA.rdf.xml` and the standards writer produces a separate `SZDKLA.rdf.xml` from that same TEI. The compact graph emits `lrm:E4`, titles and years where the TEI supplies them, and the source-bound person IRI for 212. The search graph exposes the SZDO fields used by the existing search and represents contributor credits as typed `szdo:Person` or `szdo:Organisation` blank nodes carrying `szdo:name` (enforced by `pilot:AgentNodeShape` in `data/schema/szd-pilot-shapes.ttl`), including the organisation credited on page 5746.

The checks answer distinct questions.

- The TEI and search comparison checks identifiers, titles, years, places, publishers, credit names and languages.
- The graph parity check compares edition IRIs, titles and publication years. Both graphs preserve the absence of a title where the selected TEI has a gap.
- Separate SHACL profiles check each graph's contract. The standards profile requires the registered translator IRI for 212.

The [register](../data/provenance/szd-pilot-edition-ids.json) records the operator's assignment of the translator in Wiki revision 4392 to SZD person `SZDPER.1153`. The TEI's `persName/@ref` identifies the person, `@source` identifies the Wiki wording that supplies the role, and `@ana` reports the bibliographic field's review state. The standards writer derives `schema:translator` from `@ref`.

```turtle
kla:SZDKLA.212.1 schema:translator person:SZDPER.1153 .
```

An optional entry-212 journal is read against its pinned Wiki projection. The selection consumes only Wiki readings. The local comparison graph retains the two print proposals and their evidence under `data/print/`. TEI source checks, the project and pinned P5 schemas and the separate [search](../data/schema/szd-pilot-shapes.ttl) and [standards](../data/schema/szd-pilot-standard-shapes.ttl) RDF shapes apply before the checksums are recorded. The output is a staging candidate. [Command](../pipeline/README.md#three-page-szd-pilot)

For the local candidate for 212, the selected Wiki year is represented in TEI and in search RDF as follows. The export writes the same registered ID into the surrounding `biblStruct` and the manifestation IRI.

```xml
<biblStruct xml:id="SZDKLA.212.1">
  <!-- Bibliographic fields omitted in this excerpt. -->
  <monogr>
    <imprint><date when="1996">1996</date></imprint>
  </monogr>
</biblStruct>
```

```turtle
@prefix szdo: <https://gams.uni-graz.at/o:szd.ontology#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1>
    szdo:dateOfPublication "1996"^^xsd:gYear .
```

## Local case 529 and the SZD boundary

The [source-bound RDF case](data.md#source-bound-rdf-pilot) adds a local comparison of two witnesses, direct expression roles, a SKOS concept for the Wiki category and a pending PROV proposal. This case sits outside the Wiki-only SZD delivery. A synthetic TEI anchor in the full Wiki export does not register a SZD edition. Page 529 has no assigned PID fragment in the edition pilot register. The registered edition and person links and the two pilot projections from the same TEI remain in force, including the direct translation credit for 212. Any later ingest follows the Wiki-only path into production and requires read-back. No print statements or match proposals from 529 enter the ingest package.

## Role pilot

The separate role command emits `roles.xml` and `roles.ttl` as a pair. The Turtle uses relative links to the companion TEI. Keep the files together when reading the graph. The selection for this research export is independent of the edition pilot's `SZDKLA.xml` selection.

The [role selection](../data/provenance/role-pilot-selection.json) binds each credited person and MARC relator to a unique passage within a scoped part of a pinned Wiki revision. Entry 212 uses the registered publication and the authorised SZD person IRI. Entry 11 distinguishes the 1910 and revised 1913 editions and records their separate cover credits. Entry 2035 distinguishes the adaptation text and the 2010 stage production. Its editorial programme and reviews are outside the production credit scope. The stage production groups performances of the same co-production. The local TEI person identifiers preserve the source names for the other credits.

Each TEI responsibility statement identifies its target by containment, records the relator and agent pointers, and links through `@source` to an exact quotation with offsets into the selected Wiki text. The RDF projection derives each BIBFRAME Contribution from that statement and links its source to the same TEI fragment. The pilot uses package-relative IRIs for new objects and people and the recorded SZD IRIs for 212 and its translator. The role readings carry the existing Proposed status. The code checks TEI P5, quotations, role and person links, the Turtle round trip and the [role shapes](../data/schema/role-pilot-shapes.ttl). The role pilot is a local research export. Its readings describe the shared production and keep the individual Salzburg and Munich premieres outside the selected data.

The TEI role statement for the stage director gives the role, agent and exact source. Its parent is the production.

```xml
<respStmt xml:id="credit-production-2035-sgd-wieler"
          source="#evidence-production-2035-sgd"
          ana="https://chpollin.github.io/klawiter-rescue/vocab/curation.ttl#Proposed">
  <resp><ref target="http://id.loc.gov/vocabulary/relators/sgd">Directed by</ref></resp>
  <persName ref="#agent-wieler">Jossi Wieler</persName>
</respStmt>
```

Together with the production's `bf:contribution` link, the RDF records the same four pointers.

```turtle
<roles.xml#credit-production-2035-sgd-wieler> a bf:Contribution ;
    bf:agent <roles.xml#agent-wieler> ;
    bf:role marc:sgd ;
    dcterms:source <roles.xml#evidence-production-2035-sgd> ;
    k:reviewStatus k:Proposed .
```

### Role properties and their evidence

A compact export can use an existing direct property when its semantics cover the credit. Schema.org provides `translator`, `editor`, `director` and `actor`. Dublin Core `contributor` expresses the more general relationship. In the current edition pilot, the person link at 212 serves as a compact publication-level projection. A distinct expression can receive the translation role once that expression is identified. The publisher, language and other bibliographic fields in TEI have their own links to source evidence. [Schema.org CreativeWork](https://schema.org/CreativeWork) [Schema.org TheaterEvent](https://schema.org/TheaterEvent) [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/)

The BIBFRAME and MARC pattern is useful when the role, its exact source and its review status must be queried in RDF. Entry 11 uses separate contribution identifiers for the 1910 and 1913 cover credits. They share a local person identifier and have distinct evidence fragments. In 2035 the adaptation credit stays on the text. The production credits describe the co-production at the scope of the Wiki credit list. The source binds the music credit at the level of music contribution, and the scope of the lighting credit remains a proposed interpretation. The full graph identifies the production as an event series and links it to the performed text. [BIBFRAME role model](https://www.loc.gov/bibframe/docs/pdf/bf2-roles-march2017.pdf) [MARC relators](https://www.loc.gov/marc/relators/relaterm.html)

A proposed SZDO extension would add a direct property for cover design when that precise relation is needed in SZD. Since `SZD/ontology/szd-ontology.ttl` v2.1.0 (`nachlass:` v0.3.0), `szdo:partyInvolved`, `szdo:author` and `szdo:translator` carry OWL 2 DL domain `owl:Thing` (and active contributor roles carry range `szdo:Agent`), removing the earlier `szdo:Record` entailment for production or manifestation roles. Check the expected subject and object types before choosing a parent property, and review the relevant RDA property and its domain first for costume, lighting and dedicatee. The RDA–MARC alignment distinguishes cover design from the broader responsibility for overall book design. A dedication describes a relation in its own right. [SZDO ontology](https://chpollin.github.io/SZD/ontology/) [RDA–MARC alignment](https://www.rdaregistry.info/Aligns/alignUnc2MRC.html) [RDF Schema](https://www.w3.org/TR/rdf-schema/#ch_subpropertyof)

## Decision provenance in the local pilot

The entry-212 projection reads the saved case graph. In that pilot, `revisionDesc/change` records each decision, including the selected statement or claim, date, reviewer and resulting value or status. A corrected Wiki field changes the bibliographic element. A corrected print reading remains at the witness level in JSON-LD and appears in the TEI decision history. A rejected identity omits the asserted relation while retaining its witness reference and recorded decision. The corpus delivery has its own editorial and ingest acceptance. [Local review journal](data.md#local-review-journal)

The Wiki projection preserves an explicitly credited translating organisation as `orgName[@role='translator']`. The project schema and the source-bound regression cover page 5746.

## AI correction pilot

The [local pilot](../pipeline/ai_correction_pilot.py) keeps the Wiki entry, its heading and the publication fields intact. The policy appears in `editorialDecl/correction`. A separate `application` identifies the AI review workflow. Its version describes the replay procedure. The model and run identifier cannot be inferred from it. The earlier gap filling remains a distinct activity.

The [proposal file](../pipeline/data/ai-correction-pilot.json) fixes the Wiki revision and evidence. Each stand-off note links a publication, source, application and change. The heading readings and conjectural publisher spelling remain proposals. The publisher entry itself attests only the disputed spelling. The former extent proposal on page 4058 is resolved by the extraction rule. The volume description stays in the Wiki source. Its page count no longer describes the set.

The delivery projection passes the project schema before annotation. The [note schema](../pipeline/schema/ai-correction-notes.rng) checks the annotation list and the pinned P5 schema checks the annotated document. The pilot stays outside the SZD ingest.

## Open

- Registry maintenance through future source-key changes, joins and splits remains open ([Plan](plan.md), M2 Identifiers); the register of `SZDKLA.<page>.<n>` identifiers in `data/provenance/szd-edition-ids.json` was frozen on 2026-12-18 and extended on 2026-12-28.
- Producer and state of the authority links (doubted, agent review of 2026-12-28). Proposal: the link gets a statement of its own that names `#app-agents` and `#proposed`. Accepted when no value with a link from an agent decision presents a rule as producer of the link, and a mutation that removes the statement fails a check. The header text of the state `proposed`, "publishes nothing until a person or an exact rule decides", contradicts the published links and changes with it.
- The mark `uncertain` of credited names, which the export does not carry (proposal, agent, 2026-12-28).
- Normalised forms beside the source spelling (`choice` with `orig` and `reg`).
- Ingest of the current delivery file into production, RDF regeneration, the search query and their read-back ([Plan](plan.md), D4).
- Operator decision on publications without an extracted title ([title review](../data/corrections/README.md#missing-publication-titles), current count in [Status](status.md#delivery-to-stefan-zweig-digital)), which the full-text query's final filter currently omits, and on deferred structural TEI coverage extensions (impression bullets, multi-volume sub-entities, review/secondary-literature `relatedItem`, per-publication `originalTitle`, multiple online URLs and `@source` on `<resp>`).
