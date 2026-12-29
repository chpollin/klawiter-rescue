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
updated: 2026-12-29
template:
  name: Vorlage Specification
  version: 0.3
  url: https://dhcraft.org/Promptotyping/promptotyping-document/specification
related: [print-wiki-merge, data, governance, plan]
---

# TEI profile: the delivery format for Stefan Zweig Digital

The operator decided on 2026-10-30, as the side of Stefan Zweig Digital, that the bibliography is delivered as TEI, so that it stands in the data repository of Stefan Zweig Digital beside its other holdings and its pages can be rendered there. This settles the first of the two delivery routes of [Merged bibliography](print-wiki-merge.md), Merged bibliography and delivery. The TEI is a projection: `pipeline/export_tei.py` builds it from the canonical data on every run, and nothing is curated in it. The schema is `docs/schema/klawiter-tei.rng`, a RELAX NG grammar of the subset the profile uses, chosen over an ODD by the operator for compactness; `tests/test_tei_export.py` validates the export against it and resolves every internal pointer, which RELAX NG cannot. The profile is in use for the Wiki-only delivery since 2026-12-18. Its agreement on a sample object with print sources is open.

## Export and delivery file

There are two forms of the same data.

- The export `data/output/tei/klawiter-all.xml` states producer, state and address at every value. `pipeline/export_tei.py` writes it, the project profile `klawiter-tei.rng` describes it, and the checks and mutations run on it.
- The delivery file `data/output/tei/SZDKLA.xml` is what GAMS ingests. `pipeline/tei_delivery.py` derives it from the export as the last step. It conforms to TEI P5 (`tei_all`) and is not described by the project profile.

The delivery file differs from the export in these points.

- The producer `#app-rules` and the state `#not-reviewed`, which most values share, stand once as `respons` in `standOff` with an XPath in `@match`. A value carries `@resp` or `@ana` only where it departs from them.
- Places, organisations, persons and works that values point to stand once in lists of the file (`listPlace`, `listOrg` and `listPerson` with `type="mentioned"`, `listBibl` with `type="works"`). The entry holds the identifiers as `idno` with the type `Wikidata`, `SZDPER`, `SZDORG` or `SZDWRK`, each with its own producer and state. The value keeps Klawiter's spelling and points to the entry with `@ref="#…"`.
- Each record stands on one line, without indentation. The Wiki text in `quote` keeps its white space.

`resolve` writes the short form out again and `differences` compares it with the export. The check `delivery-form` of `pipeline/acceptance.py` runs this comparison, demands a finding on a file damaged on purpose and validates the file against `tei_all`. A `prefixDef` for Wikidata or the registers was left out, because the addresses now stand once per entry.

### Links to the registers of Stefan Zweig Digital

`pipeline/szd_register_links.py` compares the export with `SZDPER`, `SZDORG` and `SZDWRK` of the data repository and writes `data/reconciliation/szd-register-links.json`, so a build needs no copy of that repository.

- Every link starts from an identical name or title that occurs once in its register. This alone gives a proposal.
- A person is confirmed by rule where the library of Stefan Zweig (`SZDBIB`) names the same register person in the same function for a book by Zweig, and where the name is that of Zweig himself.
- A title is linked only on pages that Klawiter files under works by Zweig, never under secondary literature. A title that several works of the register share stays without a link.
- `SZDSTA` lists holding institutions and offers no match for places of publication.

No person has checked these links. A reading of one passage for each linked work found one systematic error, books by others with the title "Balzac", which the rule now excludes.

### Links to Wikidata

LLM agents proposed the links from places, persons and publishers to Wikidata. `pipeline/link_rule.py` confirms a link where its conditions, which stand in the docstring, leave no other reading. An LLM agent read the list of all links the rule confirmed on 2026-12-29 and saw no wrong one. Most of the spellings it left undecided failed for a reason of form, such as a double spelling (`Kiïv/Kiev`), an American city for which Wikidata does not name English, or a publisher whose name has an addition. These links stay proposals, and no person has checked either group. The counts stand in [Status](status.md#links-and-review-states-in-the-file-in-production).

## Delivery decisions

The operator decided on 2026-10-30, in the course of the day, after the first local page and in a question batch:

- The bibliography is one GAMS object, `o:szd.klawiter`, like the other holdings of Stefan Zweig Digital.
- It is rendered by a stylesheet of its own, `szd-klawiter.xsl`, in the design of Stefan Zweig Digital, because the existing stylesheets select `biblFull`; the RDF stylesheet of Stefan Zweig Digital needs a branch for the object as well.
- The page in Stefan Zweig Digital is a publication for readers and shows no provenance: no producer, no review state, no marked passages. Producer, state and evidence are for the curation tool of this repository; the TEI carries them as data, and the publication does not render them. Readers are led through Klawiter's categories, as in the wiki, before they reach the entries.
- Unreviewed data go to the production instance, marked as not reviewed (operator decisions of 2026-12-18 and 2026-12-28, [Governance](governance.md#operator-principles)). GAMS Staging is out of use.
- A page whose entry yields publications gives them as publications whatever its page kind, because the publication layer reads the entry and the page kind only sorts pages (page 54, a work hub with 31 editions).
- An author page becomes a person with the contributions it lists, each linked to the publication it stands in, not a publication of its own (page 1605, a foreword in a 1998 volume).
- The bibliography enters the search of Stefan Zweig Digital through an RDF branch, and each of Klawiter's categories is its own view, provided GAMS passes view parameters to the stylesheet. The existing menu item Bibliography under Index points to the object instead of the external site.

On 2026-12-18 the operator decided that `tei_all` is the gate for the export. Two productive files of Stefan Zweig Digital are invalid against it, so GAMS may check less strictly than this project does.

## What the profile takes from Stefan Zweig Digital

Stefan Zweig Digital has no schema; its encoding patterns are described from its data in the data repository (`SZD/knowledge/data-model.md`, `collections.md`). The profile follows them where they apply:

- the header pattern, with the publisher, licence and an object PID `o:szd.klawiter` in `publicationStmt`;
- one `listBibl` in the body;
- identifiers after the pattern `{COLLECTION_CODE}.{NUMBER}`, here `SZDKLA`, never reassigned once given;
- machine-readable dates in attributes beside the text of the source;
- `@ref` for authority identifiers. The link stands on the element of the value, whose `@resp` and `@ana` describe the reading of the value. Who made the link is stated once for each linked spelling in `standOff/respons`, whose `@match` selects it. `@resp` names `#app-link-rule` with `#confirmed` where the rule of `pipeline/link_rule.py` confirms the link, `#app-agents` with `#proposed` for the other links to Wikidata, on which two LLM agents agreed, and `#app-editor` with `#confirmed` for the one person the operator assigned on page 212. The entry of `app-link-rule` in `appInfo` says that no person has checked the single links. The check `authority-link-producer` in `pipeline/acceptance.py` fails when a link has no producer, a producer has no link or a proposal is passed off as confirmed.

## Where it departs, and why

- A record is a `biblStruct`, not the `biblFull` with `msDesc` of the holdings of Stefan Zweig Digital, because Klawiter describes publications, not items an archive holds.
- Each value carries `@resp` (its producer in `appInfo`: the parser rules, the derivation rules, the language model that filled gaps, the LLM agents that proposed links to the work index, the concordance or an editor) and `@ana` (its statement state in `classDecl`). Where a passage of Klawiter's entry can be located, `@source` points to it in `standOff`. Stefan Zweig Digital records uncertainty only as `@cert` on dates, which would drop what this project is about.
- Klawiter's entries stand in `standOff/listBibl[@type='sources']`, with page and revision, the page title and categories, the print addresses the entry cites, and the entry text unaltered with one `seg` per passage a value points to; passages nest, and a passage crossing another would be addressed by a `string-range()` pointer, which no passage of the current export needs. The entries stay out of the header because the Dublin Core mapping of GAMS reads the header's first title; `sourceDesc` names the wiki and its dump only. Text no value was read from stays unmarked, so it can be told from what was read.
- A value keeps the spelling of the source (Ştiinţifică with cedillas as Klawiter wrote it); normalised forms are not yet part of the profile.
- Statements between a source and a publication are `relation` elements in `standOff`, with producer and state, so a proposed identity of a print record and a wiki page is never encoded as structure.
- User-facing text is not bilingual, because Klawiter's text is English and the values are its words; only the header titles follow the bilingual pattern.

## Print records

In the corpus export with print records, each print record enters as an identifier and checksum in the source list, linked to the wiki entry by their proposed claim (`relation[@name='samePublicationAs']` with `@mutual`), never with print text, because the rights to the print volumes are unresolved ([Project](project.md)). Each distinct print source has one XML identifier across the local document, even when several proposed claims cite it. An identifier with conflicting fingerprints invalidates that export. An export with print records is written under `data/print/derived/tei/` and stays local; the versioned export under `data/output/tei/` holds wiki data only.

## State of the export

The export covers every content page (4,758 Wiki pages) with 0 pending D2 publication or contribution fields in `FIELDS` of `pipeline/export_tei.py`. Every page gives one `biblStruct` per publication of its publication layer, whatever its page kind; an edition page without a layer gives one from its flat record, and other pages without a layer give none. Where the text of an edition page without a layer opens with a title "in" a volume or journal, the record is a contribution with `analytic` and `monogr` (`cited_container` in `pipeline/lib/publications.py`, [Contributions](#contributions-in-volumes-and-journals)). The Wiki text of a page that gives none still stands in `standOff`, and Stefan Zweig Digital shows it and finds it in the search ([Specification](specification.md#requirements), R21). An author page gives a person in `standOff/listPerson`, and the publications its layer reads are its contributions, each linked to the person by `author/@ref`, with `analytic` and `monogr` where the contribution stands in a container. Plain citations on author pages belong to the layer since 2026-12-28. An author page without a layer is a person without contributions, because nothing is invented from its flat record. Publication identifiers are frozen in `data/provenance/szd-edition-ids.json`, which grows only by identifiers for new publications (`--register-new-ids`). Contribution `<biblScope unit="page">` elements carry page ranges as text content without `@from`/`@to` so the export passes unmodified `SZD/scripts/check_data.py` with 0 findings. Under the operator decision of 2026-12-18, two-agent-consensus authority decisions emit external `@ref` links and `sameWorkAs` work relations as proposals (Gate 2 `publishable-links.json` stays empty; current counts and SHA-256 live in [Status](status.md#delivery-to-stefan-zweig-digital)). `pipeline/acceptance.py` checks the export over all pages against tei_all and against values it recomputes from the canonical data ([Plan](plan.md), Program). The faults the first export had (altered source text, fixed states, collapsed publications, monographs from author pages, lost passages, print records in `sourceDesc`) are closed by these checks; the profile schema and a mutation suite, whose wrong documents must each fail a check, belong to these checks.

## Contributors and series of pages without a publication layer

The base record of a page holds a translator and no other person, and no series. Since 2026-12-29 the export reads both from the opening line of the Wiki text (`record_credits` and `record_series` in `pipeline/lib/publications.py`).

- Persons are read before the year of the imprint. What follows it names a source edition, a review or a reprint ("Source: ... Edited by Knut Beck", page 1663).
- A name ends before the container, assistants, a purpose and a volume number (pages 5415, 2703, 7326, 3979). A foreword to the series is left out (page 837).
- The series stands in the bracket directly behind the year of the imprint or in a bracket labelled "Series". A printing, a copy count, a printer and the edition of a newspaper are none. In "Europäische Hochschulschriften" the number 1 behind the series counts the subseries and is no volume (page 2177).
- Names are taken as the page writes them, also where it misspells them ("Jules Romain", page 1987, "Ernst-Ullrivh Pinkert", page 2120).
- Only the opening line is read, and only when the year of the record stands in it.
- Not read are a body as editor ("Edited by the Deutsche Kriegsgefangenenfürsorge", page 4013), wordings without "by" ("General editor Zhongfu Gao", page 841) and works without a role word ("6 drawings by Hans Fronius", page 171). A translator who also wrote the foreword is a translator only (page 1914). "Translated and edited by" gives a translator and an editor with the same label (page 2289), while "Edited and illustrated by" gives an editor whose label names both (page 3183). The Wiki text keeps the wording.

## Dates with day or month

Where the page states a day or a month directly before the year, the `date` holds the whole statement since 2026-12-29 (`stated_date` in `pipeline/lib/publications.py`).

- `31 January 1925` has `@when="1925-01-31"`, `May 1921` and the span `24-25 November 1981` have year and month.
- A period over several months and a season, such as `June/July 1999` or `Spring 1967`, keep the year in `@when`. A day the calendar does not have gives the month.
- The JSON data keep the year alone, because the rule works at the export. In the search data a year is typed as `xsd:gYear`, a month or a day is a plain string.

## Pages that only refer

A page such as `"Augusto Rodin". See: Rodin, Auguste / Spanish` (page 5934) names no printing. Its record keeps its identifier, because an assigned identifier is never withdrawn, and carries `note[@type='reviewFlag'][@subtype='only-reference']` (`only_refers`). A place or year behind "See:" belongs to the page referred to and is not given (pages 4469, 6791 and 6806).

## Contributions in volumes and journals

Many pages describe a text by the volume or journal it stands in, for example `"Shikar" [Sommernovellette] in Galpa sangraha [Calcutta (Kolkata), 1960-1961], Vol. 1 [1960], No. 4, pp. 54-67` (page 5390). Until 2026-12-29 such a page without a publication layer was exported as a book with the title of the text.

- The title of the text stands in `analytic`, the volume or journal in `monogr/title`. Whether the container is a book or a journal is not stated, so its title has no `@level`.
- `biblScope` says what a number counts. After a bracket or an imprint with the year of a book, `Vol. 1, No. 4` is the fourth text of the first volume, `volume` and `entry`. The heading of a part may stand between them ("[Würzburg, 2008], Dämonie der Geschichte, No. 9", page 7048), and a number before the pages without any date counts a text as well (page 2764). A journal has its date beside the number, which is then an `issue`. A number is taken whole, also a subchapter such as `No. 10.1` (page 2437). The rule also holds for contributions of the publication layer.
- An editor, illustrator or compiler named behind the title of the container stands in `monogr/respStmt`, one named with the text in `analytic/respStmt`. In a publication of the layer the volume's persons are those named before the pages (page 1863). Without pages only an editor counts as the volume's, because a translator may be meant for either.
- A text under a publication header or cited on an author page names its volume as well, with the number of the text and its pages (pages 36 and 1830). A volume followed by its extent instead of a number or pages stays a book (page 25), and an author set before the title of the volume is not taken for the title (page 4108).
- The place stands in the bracket behind the container, also beside a body, a region or a date (`[Österreichisches Kulturforum, Berlin]`, `[Dunkirk, N. Y.]`, `[Zürich. 1965-1972]`). A place the source doubts (`[Jakarta?]`) and a bracket that only translates the title give none.
- Pages may carry the letter of a newspaper section or form a list (`A15-A20`, `21, 23, 26-28`).
- A page that lists several places of printing gives the first, also where the title stands above the list and no "in" follows it (page 6158). The others stay in the Wiki text. Whether each of them becomes a publication of its own is open ([Plan](plan.md#after-the-rebuilt-file)).
- The volume is also read where the text is named by its original title only (`[Morgenlicht] in Yin xian ji [Beijing 2000], No. 24, p. 31`, page 1259) and where the volume is cited with editor and imprint instead of a bracket (`in Der klingende Garten. ... Leipzig: Verlag der Dichtergabe, 1912, p. 149`, page 7347). Its name ends before the bracket, the editor, the extent or the place. The year of the record has to stand right before the pages (`_volume_before_year`).
- The rule yields nothing where the year of the citation is not the year of the record, because the record then describes another publication (page 1670).

One hundred of these records drawn at random were read against the Wiki text by an LLM agent on 2026-12-29. Volume, pages and every recorded number agreed with it. One title of a container was cut short (page 5604). Seventeen records lacked a number the text gives. Thirteen of them had it behind the title or year of the volume, which the rule reads since then. Still unread are forms such as `No. B 20`, `No. 11,6` and a volume number of a journal without a label.

Two series in one bracket with a number between them, `[Can Yayinlari, 1494; Yasam, 98]` on page 3160, are two `series` elements.

## Local joint research corpus

The local TEI corpus brings together the Wiki TEI, native TEI descriptions of all structured print objects, apparatus and distinct PDF record anchors, and a stand-off concordance. A proposal links its particular print object to the Wiki publication when the original target names a publication. A page-scoped proposal links to the Wiki source page. The claim ID, rule and proposed status remain visible in TEI. The original concordance and other generated claim inputs remain in the embedded source archive, which also preserves the structured Wiki projection and the complete print JSON-LD chunks.

The archive preserves the supplied structured snapshots. Only content pages enter the Wiki bibliography. Additional structural records remain in the Wiki snapshot, and detailed source selectors and provenance remain recoverable from the archived data. The generator verifies the corpus against the pinned TEI P5 RELAX NG schema, checks unique document identifiers and proposal pointers and verifies the embedded source fingerprints. [Command](../pipeline/README.md#local-joint-tei-corpus)

The research corpus stays in the ignored print tree. Its draft identities require editorial decisions before use in a reconstructed bibliography. The production coverage and approval criteria are in [Plan](plan.md#m2-merged-and-accepted). The separate Wiki-only package keeps the dedicated SZD profile and goes directly to production.

## Local SZD preflight

The reproducible [preflight command](../pipeline/README.md#local-szd-preflight) builds a Wiki-only candidate, checks its single `o:szd.klawiter` PID, the project profile and pinned TEI P5, and runs the SZD data gate against the candidate. It builds both language variants for a real publication category and compares RDF manifestation identifiers against the complete TEI publication inventory. A regression probe checks the organisational translator in the RDF of Wiki page 5746.

The output separates `ingest/SZDKLA.xml` from the local HTML, RDF and checksum report. The report identifies the two SZD revisions used. The preflight reads the sibling checkouts `SZD` and `ZIMLAB/szd` (the local folder of gams-www) unless `--szd` and `--www` name others. What it compares and what it leaves out stands in [Testing](testing.md#limits-of-what-is-asserted), and the contract with the ontology of Stefan Zweig Digital in [data/schema/README.md](../data/schema/README.md). `szd-TORDF.xsl` types every Klawiter contributor blank node as `szdo:Person` or `szdo:Organisation` and maps `cmn` to ISO 639-2 `chi` since `gams-www` `f400fea`. The authors of author pages, which a publication names only by `author/@ref`, are resolved from `standOff/listPerson` and stand in `szd:author` and the full text since the release of 2026-12-28. `SZDKLA.xml` was placed in `SZD/data/Klawiter/SZDKLA.xml` on `master`. The current delivery file, its checks and their counts are in [Status](status.md#delivery-to-stefan-zweig-digital).

## Registered editions and selected values

The identifiers of all publications are frozen in `data/provenance/szd-edition-ids.json`. The assignments for the Wiki pages 212, 54 and 5746 were made earlier, in a [register of their own](../data/provenance/szd-pilot-edition-ids.json) keyed by the source publication. That register also records the operator's assignment of the translator in Wiki revision 4392 to SZD person `SZDPER.1153`. `pipeline/export_tei.py` reads it, and the assignment goes before the Wikidata entry that two LLM agents proposed for the same name. In general `persName/@ref` identifies the person, `@source` the Wiki wording that supplies the role, and `@ana` the review state of the field.

The search RDF takes its values from the same TEI, with the registered ID as the fragment of the manifestation IRI.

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

A pilot over these three pages also wrote a separate graph for reuse, with `lrm:E4`, `dcterms:title`, `dcterms:issued` and `schema:translator` with the person IRI. It showed that both graphs can be derived from one TEI. Of the two graphs only the search RDF is in use, and GAMS builds it during the ingest. The pilot was removed on 2026-12-28 and is in Git up to commit `926ee95`.

## Local case 529 and the SZD boundary

The [source-bound RDF case](data.md#source-bound-rdf-pilot) adds a local comparison of two witnesses, direct expression roles, a SKOS concept for the Wiki category and a pending PROV proposal. This case sits outside the Wiki-only SZD delivery. A synthetic TEI anchor in the full Wiki export does not register a SZD edition. Any later ingest follows the Wiki-only path into production and requires read-back. No print statements or match proposals from 529 enter the ingest package.

## Role pilot

A pilot expressed credited roles in TEI and in BIBFRAME with MARC relators. It was a local research export outside the delivery and was removed on 2026-12-28. Its code is in Git up to commit `926ee95`, and its [role selection](../data/provenance/role-pilot-selection.json) stays as evidence.

The selection binds each credited person and MARC relator to a unique passage within a scoped part of a pinned Wiki revision. Entry 212 uses the registered publication and the authorised SZD person IRI. Entry 11 distinguishes the 1910 and revised 1913 editions and records their separate cover credits. Entry 2035 distinguishes the adaptation text and the 2010 stage production. Its editorial programme and reviews are outside the production credit scope. The stage production groups performances of the same co-production, and the individual premieres in Salzburg and Munich are outside the selected data.

Each TEI responsibility statement identifies its target by containment, records the relator and agent pointers, and links through `@source` to an exact quotation with offsets into the selected Wiki text. Each BIBFRAME Contribution is derived from that statement and links its source to the same TEI fragment. The readings are proposals.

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

A compact export can use an existing direct property when its semantics cover the credit. Schema.org provides `translator`, `editor`, `director` and `actor`. Dublin Core `contributor` expresses the more general relationship. The person link in the removed pilot for page 212 was such a compact statement at the level of the publication. A distinct expression can receive the translation role once that expression is identified. The publisher, language and other bibliographic fields in TEI have their own links to source evidence. [Schema.org CreativeWork](https://schema.org/CreativeWork) [Schema.org TheaterEvent](https://schema.org/TheaterEvent) [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/)

The BIBFRAME and MARC pattern is useful when the role, its exact source and its review status must be queried in RDF. Entry 11 uses separate contribution identifiers for the 1910 and 1913 cover credits. They share a local person identifier and have distinct evidence fragments. In 2035 the adaptation credit stays on the text. The production credits describe the co-production at the scope of the Wiki credit list. The source binds the music credit at the level of music contribution, and the scope of the lighting credit remains a proposed interpretation. The full graph identifies the production as an event series and links it to the performed text. [BIBFRAME role model](https://www.loc.gov/bibframe/docs/pdf/bf2-roles-march2017.pdf) [MARC relators](https://www.loc.gov/marc/relators/relaterm.html)

A proposed SZDO extension would add a direct property for cover design when that precise relation is needed in SZD. In `SZD/ontology/szd-ontology.ttl` v3.0.0, `szdo:partyInvolved` and `szdo:author` have as domain a union of work, expression, manifestation, instantiation and record resource, and as range `szdo:Agent`. A role at a manifestation therefore no longer entails a `szdo:Record`. Check the expected subject and object types before choosing a parent property, and review the relevant RDA property and its domain first for costume, lighting and dedicatee. The RDA–MARC alignment distinguishes cover design from the broader responsibility for overall book design. A dedication describes a relation in its own right. [SZDO ontology](https://chpollin.github.io/SZD/ontology/) [RDA–MARC alignment](https://www.rdaregistry.info/Aligns/alignUnc2MRC.html) [RDF Schema](https://www.w3.org/TR/rdf-schema/#ch_subpropertyof)

## Decision provenance

A TEI projection of reviewed data records each decision in `revisionDesc/change`, with the selected statement or claim, date, reviewer and resulting value or status. This form was tried on [entry 212](data.md#joint-provenance-case-for-entry-212) and is not part of the delivery, which contains no human decision.

The Wiki projection preserves an explicitly credited translating organisation as `orgName[@role='translator']`. The project schema and the source-bound regression cover page 5746.

## AI correction pilot

A pilot, removed on 2026-12-28, wrote proposed corrections of an LLM agent as stand-off notes beside the unchanged Wiki entry, with the policy in `editorialDecl/correction` and the review workflow as a separate `application`. Its three proposals are open and are not in the delivery.

- Page 2521, revision 27720, title. The entry reads "Ich wunschte, dass ich Ihnen Ihnen ein wenig fehlte", the page heading "Ich wünschte, dass ich Ihnen ein wenig fehlte". Proposed is "Ich wünschte, dass ich Ihnen ein wenig fehlte". Briefe an Lotte Zweig 1934-1940, without the author prefix of the heading.
- Page 4058, revision 60966, title. The entry reads "Gesammelte Werke in Einzelbäden", the page heading "Einzelbänden".
- Page 4058, revision 60966, publisher. The entry reads "S. Ficher Verlag", proposed is "S. Fischer Verlag". The Wiki attests only the shorter form, so the imprint needs an independent source.

## Open

- Registry maintenance through future source-key changes, joins and splits remains open ([Plan](plan.md), M2 Identifiers); the register of `SZDKLA.<page>.<n>` identifiers in `data/provenance/szd-edition-ids.json` was frozen on 2026-12-18 and extended on 2026-12-28.
- The mark `uncertain` of credited names, which the export does not carry (proposal, agent, 2026-12-28).
- Normalised forms beside the source spelling (`choice` with `orig` and `reg`).
- Ingest of the current delivery file into production, RDF regeneration, the search query and their read-back ([Plan](plan.md), D4).
- Operator decision on publications without an extracted title ([title review](../data/corrections/README.md#missing-publication-titles), current count in [Status](status.md#delivery-to-stefan-zweig-digital)), which the full-text query's final filter currently omits, and on deferred structural TEI coverage extensions (impression bullets, multi-volume sub-entities, review/secondary-literature `relatedItem`, per-publication `originalTitle`, multiple online URLs and `@source` on `<resp>`).
