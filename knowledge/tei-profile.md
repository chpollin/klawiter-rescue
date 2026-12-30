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
updated: 2026-12-30
template:
  name: Vorlage Specification
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/specification.md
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

The export covers every content page of the Wiki. Every field of the data is exported or excluded with a reason (`FIELDS` in `pipeline/export_tei.py`). What a page gives depends on its kind.

- A page with a publication layer gives one `biblStruct` per publication, whatever its page kind.
- An edition page without a layer gives one `biblStruct` from its flat record. Where its text opens with a title "in" a volume or journal, the record is a contribution ([Contributions](#contributions-in-volumes-and-journals)).
- An author page gives a person in `standOff/listPerson`. The publications of its layer, plain citations included since 2026-12-28, name that person by `author/@ref`. Without a layer it is a person without contributions, because nothing is invented from its flat record.
- Any other page without a layer gives no publication. Its Wiki text stands in `standOff`, and Stefan Zweig Digital shows it and finds it in the search ([Specification](specification.md#requirements), R21).

Publication identifiers are frozen in `data/provenance/szd-edition-ids.json`, which grows only by identifiers for new publications (`--register-new-ids`). Page ranges stand as text in `biblScope[@unit='page']` without `@from` and `@to`, because `SZD/scripts/check_data.py` accepts them in this form only. Links that two agents agreed on stand in the export as proposals, by operator decision of 2026-12-18, while the `publishable-links.json` of Gate 2 stays empty. `pipeline/acceptance.py` checks the export over all pages, and its mutation suite holds wrong documents that must each fail a check ([Testing](testing.md)).

## Contributors and series of pages without a publication layer

The base record of a page holds a translator and no other person, and no series. Since 2026-12-29 the export reads both from the opening line of the Wiki text (`record_credits` and `record_series` in `pipeline/lib/publications.py`).

- Persons are read before the year of the imprint. What follows it names a source edition, a review or a reprint ("Source: ... Edited by Knut Beck", page 1663).
- A name ends before the container, assistants, a purpose and a volume number (pages 5415, 2703, 7326, 3979). A foreword to the series is left out (page 837).
- The series stands in the bracket directly behind the year of the imprint or in a bracket labelled "Series". A printing, a copy count, a printer and the edition of a newspaper are none. In "Europäische Hochschulschriften" the number 1 behind the series counts the subseries and is no volume (page 2177).
- Names are taken as the page writes them, also where it misspells them ("Jules Romain", page 1987, "Ernst-Ullrivh Pinkert", page 2120).
- Only the opening line is read, and only when the year of the record stands in it.
- Not read are a body as editor ("Edited by the Deutsche Kriegsgefangenenfürsorge", page 4013), wordings without "by" ("General editor Zhongfu Gao", page 841) and works without a role word ("6 drawings by Hans Fronius", page 171). A translator who also wrote the foreword is a translator only (page 1914). "Translated and edited by" gives a translator and an editor. In a publication of the layer both carry the whole wording as their label (page 2289), on a page without one the translator has "Translated by". "Edited and illustrated by" gives an editor whose label names both (page 3183). The Wiki text keeps the wording.

## Dates with day or month

Where the page states a day or a month directly before the year, the `date` holds the whole statement since 2026-12-29 (`stated_date` in `pipeline/lib/publications.py`).

- `31 January 1925` has `@when="1925-01-31"`, `May 1921` and the span `24-25 November 1981` have year and month.
- A period over several months and a season, such as `June/July 1999` or `Spring 1967`, keep the year in `@when`. A day the calendar does not have gives the month. A doubtful span such as `1920-1929?` stays whole as text, with the first year in `@when` (page 5466).
- The JSON data keep the year alone, because the rule works at the export. In the search data a year is typed as `xsd:gYear`, a month or a day is a plain string.

## Pages that only refer

A page such as `"Augusto Rodin". See: Rodin, Auguste / Spanish` (page 5934) names no printing. Its record keeps its identifier, because an assigned identifier is never withdrawn, and carries `note[@type='reviewFlag'][@subtype='only-reference']` (`only_refers`). A place or year behind "See:" belongs to the page referred to and is not given (pages 4469, 6791 and 6806). The original title may stand in a bracket before "See:" (page 7260).

## Contributions in volumes and journals

Many pages describe a text by the volume or journal it stands in, for example `"Shikar" [Sommernovellette] in Galpa sangraha [Calcutta (Kolkata), 1960-1961], Vol. 1 [1960], No. 4, pp. 54-67` (page 5390). Until 2026-12-29 such a page without a publication layer was exported as a book with the title of the text.

- The title of the text stands in `analytic`, the volume or journal in `monogr/title`. Whether the container is a book or a journal is not stated, so its title has no `@level`.
- `biblScope` says what a number counts. After a bracket or an imprint with the year of a book, `Vol. 1, No. 4` is the fourth text of the first volume, `volume` and `entry`. The heading of a part may stand between them ("[Würzburg, 2008], Dämonie der Geschichte, No. 9", page 7048), and a number before the pages without any date counts a text as well (page 2764). A journal has its date beside the number, which is then an `issue`. A number is taken whole, also a subchapter such as `No. 10.1` (page 2437). A number without a label beside the date of a journal is an `issue` as well (`46 [1994]`, page 1706). It can count a yearly volume, which the source does not say. The rule also holds for contributions of the publication layer.
- An editor, illustrator or compiler named behind the title of the container stands in `monogr/respStmt`, one named with the text in `analytic/respStmt`. In a publication of the layer the volume's persons are those named before the pages (page 1863). Without pages only an editor counts as the volume's, because a translator may be meant for either. People named "with the collaboration of" are contributors (page 2050).
- A text under a publication header or cited on an author page names its volume as well, with the number of the text and its pages (pages 36 and 1830). A volume followed by its extent instead of a number or pages stays a book (page 25), and an author set before the title of the volume is not taken for the title (page 4108).
- The place stands in the bracket behind the container, also beside a body, a region or a date (`[Österreichisches Kulturforum, Berlin]`, `[Dunkirk, N. Y.]`, `[Zürich. 1965-1972]`). A place the source doubts (`[Jakarta?]`) and a bracket that only translates the title give none.
- Pages may carry the letter of a newspaper section or form a list (`A15-A20`, `21, 23, 26-28`). An encyclopedia that counts columns has `biblScope[@unit='column']` (page 1996).
- A text counted within one issue of a journal has both numbers, `issue` and `entry` (`No 531 [May 2013], No. 9`, page 2209).
- The author of a volume, named directly behind its title ("Lebenslied. Gedichte aus 25 Jahren. By Friedrich Torberg", page 2462), stands in `monogr/author/persName`. The element has no `@ref` to the person of the page, so the RDF of Stefan Zweig Digital does not take this person for an author of the text. `szd-klawiter.xsl` does not show the element yet ([Plan](plan.md#after-the-rebuilt-file)).
- On an author page the other authors of a text ("[By Christine Berthold and Arturo Larcati]", page 2879) stand in `analytic/respStmt` with the role `author`. The person of the page is linked already and is not repeated.
- A book takes no volume from another text of its page. A new paragraph or a [passage about another publication](data.md#passages-about-other-publications) describes that other text (pages 36, 500, 4161 and 4422). The same holds for persons, extent and edition statement.
- A page that lists several places of printing gives the first, also where the title stands above the list and no "in" follows it (page 6158). The others stay in the Wiki text. Whether each of them becomes a publication of its own is open ([Plan](plan.md#after-the-rebuilt-file)).
- The volume is also read where the text is named by its original title only (`[Morgenlicht] in Yin xian ji [Beijing 2000], No. 24, p. 31`, page 1259) and where the volume is cited with editor and imprint instead of a bracket (`in Der klingende Garten. ... Leipzig: Verlag der Dichtergabe, 1912, p. 149`, page 7347). Its name ends before the bracket, the editor, the extent or the place. The year of the record has to stand right before the pages (`_volume_before_year`).
- The rule yields nothing where the year of the citation is not the year of the record, because the record then describes another publication (page 1670).

One hundred records of the first form of this rule (file built from `4d2a1ce`), drawn at random, were read against the Wiki text by an LLM agent on 2026-12-29. Volume, pages and every recorded number agreed with it. One title of a container was cut short (page 5604). Seventeen records lacked a number the text gives. Thirteen of them had it behind the title or year of the volume, which the rule reads since then. Two further agents read 150 records of the later extensions to texts under a header, towns and persons of a volume ([journal](journal.md#2026-12-29-independent-reading-of-the-new-values-documents-curated-and-condensed)). The kinds of gaps that remain stand in the [plan](plan.md#after-the-rebuilt-file).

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

A pilot expressed credited roles in TEI and, derived from it, in BIBFRAME with MARC relators. It was a local research export outside the delivery and was removed on 2026-12-28. Its code is in Git up to commit `926ee95`, the full description with the examples in this file at commit `76bdf24`. The [role selection](../data/provenance/role-pilot-selection.json) stays as evidence. It binds each credited person and relator to a unique passage of a pinned Wiki revision, and its readings are proposals.

- Entry 212 uses the registered publication and the person IRI of Stefan Zweig Digital.
- Entry 11 separates the 1910 and the revised 1913 edition, each with its own cover credit.
- Entry 2035 separates the adaptation text from the stage production of 2010. The production groups the performances of one co-production. The scope of its lighting credit is a proposed interpretation.

### Role properties and their evidence

A direct property is enough where its meaning covers the credit. Schema.org has `translator` and `editor` for creative works and `director` and `actor` for events, films and broadcasts, Dublin Core the general `contributor`. The BIBFRAME pattern is useful when role, source and review status must be queried in RDF. [Schema.org CreativeWork](https://schema.org/CreativeWork) [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/) [BIBFRAME role model](https://www.loc.gov/bibframe/docs/pdf/bf2-roles-march2017.pdf) [MARC relators](https://www.loc.gov/marc/relators/relaterm.html)

A proposed extension of the SZD ontology would add a direct property for cover design. In `SZD/ontology/szd-ontology.ttl` 3.0.0, `szdo:partyInvolved` and `szdo:author` have as domain a union of work, expression, manifestation, instantiation and record resource, so a role at a manifestation entails no `szdo:Record`. For costume, lighting and dedicatee the RDA property and its domain have to be reviewed first. The RDA–MARC alignment distinguishes cover design from the design of the whole book. [SZDO ontology](https://chpollin.github.io/SZD/ontology/) [RDA–MARC alignment](https://www.rdaregistry.info/Aligns/alignUnc2MRC.html)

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
- Operator decision on publications without an extracted title ([title review](../data/corrections/README.md#missing-publication-titles), current count in [Status](status.md#delivery-to-stefan-zweig-digital)), which the full-text query's final filter currently omits, and on deferred structural TEI coverage extensions (impression bullets, multi-volume sub-entities, review/secondary-literature `relatedItem`, per-publication `originalTitle`, multiple online URLs and `@source` on `<resp>`).
