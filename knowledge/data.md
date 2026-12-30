---
title: Data and Model
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: maintained
language: en
created: 2026-03-29
updated: 2026-12-30
template:
  name: Vorlage Datengrundlage
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/data.md
related: [project, pipeline-architecture, frontend-architecture, testing, governance, status]
---

# Data and model

## Source scope

The rescue selects `page_latest`, preserving every current MediaWiki page ID. It does not extract every historical bibliographic statement into an entity. The delivered dump also contains earlier revisions and archived material; historical revision recovery and the triage of archived main-namespace titles absent from the current table remain separately scoped work. Version 1.0 excludes those titles explicitly ([release scope](governance.md#release-scope)). The archive's revision rows, distinct namespace/title pairs and absent bibliography titles are different populations; do not call all of them “deleted pages”. The [completion review](../snapshots/project-review-2026-09-05.md) documents their census.

The wiki was not edited after the dump of 2021, so the dump is its complete source, and the static interface replaces the hosted wiki, which went offline in October 2026. Four current pages lack a delivered text body. Only page `2979`, *A unidade espiritual do mundo*, is bibliographic; its named stub preserves the source identity. Uploaded image metadata does not imply that the image bytes were delivered. Raw originals remain unchanged. Their SHA-256 inventory is `data/provenance/source-dump.json`, checked by `tests/test_source_inventory.py`. The dump also holds the wiki's account tables in `zweig_part_03.sql`, which the pipeline never reads, so `.gitattributes` keeps that one file out of every release archive, while the page and text tables travel with the release so it can be rebuilt. The inventory marks the left-out file with `inReleaseArchive: false`. An archival directory is not a publication allowlist.

### Pages overwritten by the Redirect fixer

The wiki ran an automatic account named "Redirect fixer" that rewrote double redirects after page moves. In some cases it overwrote a content page with an unrelated redirect. Page 35 "Maria Stuart", the German original work page of the biography with its editions and its list of translations, became a redirect to the reviewer page 4113 in revision 33773 on 2017-10-08, after the unrelated move of that reviewer page. The 26 translation pages whose "See also" names Maria Stuart therefore pointed to a review of *Castellio gegen Calvin*.

Where the revision the fixer overwrote is a delivered human text that is no redirect, the edition publishes that last human revision, and the fixer redirect is not resolved as a relation (decided by the main instance after delegation by the operator on 2026-09-23, revisable). This applies to pages 35, 279, 793, 2816, 2817, 4248, 4428 and 5839. Where that revision is absent from the dump, as for ten pages overwritten in 2010 and 2011, the redirect is withheld and an open claim of the type `source-revision` records the case. `data/reconciliation/source-revision-decisions.json` holds every decision with the fixer revisions, the restored revision and its text hash. Stage 01 re-detects the cases from the revision tables on every run and fails when detection and decisions disagree. A restored frontend record carries the decision as `sourceRevision`. This is the only place where the edition departs from `page_latest`.

### Revision dates

A record carries `revisionDates`, the first and the last revision of its page in the dump's revision table `zweig_revision`, read by stage 01 under the rule `first-and-last-revision-without-redirect-fixer`. The node names the rule, the source table and the revision identifiers with their UTC timestamps, so each date can be checked against its row. Revisions of the Redirect fixer account are not counted. That account is the wiki software's maintenance account for double redirects, it never opened a page with a human history, and its rewrite of a restored page is younger than the text the page publishes. A page restored from before a fixer overwrite therefore ends on the restored human revision, as page 35 ends on revision 33251. The ten withheld fixer cases hold fixer revisions only and carry no dates. The other accounts of the actor table (the compiler's account, a second personal account and the administrator account) count as human.

The revision table does not hold the whole history of every page. Several thousand early revision ids are absent from both `zweig_revision` and the archive table, and where a page's first surviving revision names such an absent parent, `historyStartsInDump` is false and `absentParentRevisionId` gives the parent. The page was then recorded before its first date, which is only the earliest that survives. A page first recorded after Addendum II closed in August 2009 is datable as wiki-only from these fields only where `historyStartsInDump` is true. The patrol log of `zweig_logging` names many of the absent revisions with their timestamps and parents and could date such pages further, which is a separate rule and not part of the record. The record states the dates and draws no wiki-only judgement.

## Data levels and ownership

| Level | Location | Contract |
|---|---|---|
| Archival source | `data/raw/` | preserve original bytes |
| Frozen external/model evidence | `data/provenance/` | versioned inputs; live refresh is separate |
| Reviewed decisions | `data/reconciliation/`, `data/corrections/` | explicit evidence, action and history |
| Intermediate stages | `data/intermediate/` | regenerable CSVs, not canonical decisions |
| Flat canonical graph | `data/output/klawiter.jsonld` | one record per current wiki page, including redirects |
| Structured graphs | `data/output/editions/`, `data/output/reconciliation/` | selected edition structures and authority claims |
| Interface projection | `docs/data/` | non-redirect records, evidence, review and curation views |

The current census and coverage are in [Status](status.md). The exact source/canonical ID multisets agree; the frontend contains the canonical non-redirect IDs. Structural namespaces remain in its dataset but outside the bibliography views. This establishes record preservation, not field recall.

## One model across print and wiki

Both sources describe the same bibliography in units of their own, and the word "entry" has stood for several of them. The terms below hold in code, interface and documents; counts compare only like with like.

Source
: One of the four states of the bibliography: the main volume, Addendum I, the Addendum II working file and the wiki. The main volume file is a revised working state after 2001, not the print of 1991 ([Print volumes](print-volumes.md)); its records cite each other in the file's numbering, while the errata and Addendum I cite the numbering of 1991.

Numbered entry
: A unit the compiler gave an address, section and number in its volume: F 61 in the main volume, FA1 3 in Addendum I, FA2 3 in Addendum II. Its identifier is the address (`I/F/61`). The main volume and Addendum I are almost fully numbered; the Addendum II working file mostly is not.

Unnumbered entry
: A unit without an address: a collection header, a commentary paragraph, and most of Addendum II. Its identifier is its position, volume, section, PDF page and line where it begins (`A2/F/p270l3`). A position identifier is the project's, not the compiler's, and holds only as long as the line extraction stays the same.

Heading and reference unit
: A heading (section, language, work) and a cross-reference unit ("See …") are records of the print, but neither is an entry. A reference unit can name a work that has no edition of its own and say where it is printed (G 3). A unit set like a cross-reference that also carries a year or a manuscript describes something of its own and is read as an entry.

Index entry
: An entry of a print index: a term (person, title, year, language or periodical) and the addresses the index gives for it, each resolved to the record it names. An index entry describes no publication.

Wiki page
: One page of the wiki, the unit the flat model calls an entry. A content page is usually one work in one language with its publications, a work hub (marked VIST) groups volumes, stories and translations of a work, an author page holds the items by or about one person, and category pages are structure. A wiki page and a print entry are different units and never correspond one to one.

Described object
: What a print entry or a wiki page describes. Most are publications: a book edition, a contribution to a periodical or a collection. Others are an archival holding (letters in section K), an event (premieres in section E), a series (collection headers) or a reference. An object without a read type is a gap, not a publication.

Publication
: The level at which the sources meet. A print object of type edition or contribution and a wiki publication can be compared, and the concordance relates them as claims (proposed, confirmed, contested). A cited address is a reference and never evidence that two records are one publication.

Work
: The level above the publication that connects editions, translations and reprints. Neither source holds it throughout: the wiki has work hubs and the flat graph a work per page of its corpus, the print has reference units and reprint notes ("REP of F 55"). A work layer of its own would rest on such evidence as proposed claims.

Value
: One field of an object with the passage it was read from, its producer and its rule. Values are compared only at the same level and only where the passage exists.

Every record leads to where it stands. A print record carries its PDF pages and line pieces, and the local review server opens the page (`/print/I.pdf#page=790`). A wiki page has no other home since the wiki went offline: its permalink in the frontend (`#entry=448`) shows its values and the full source text. Identifiers never cross sources; the relation between a print record and a wiki page is a claim with an identifier of its own.

## Source-bound RDF pilot

The local 529 projection assigns different IRIs to a Wiki witness, a print witness, the manifestation described by each and the proposed identity. A witness uses `dcterms:BibliographicResource` and points to each described manifestation with `schema:about`. Direct bibliographic facts belong to the manifestation (`lrm:E4`). A specific carrier or form such as `schema:Book` requires independent support. The compatibility exporter’s `fiction` category alone cannot establish the form. Translation credits are direct `schema:translator` statements on the expressions (`lrm:E3`). Reification connects each credit to its source anchor. A cover credit belongs on the manifestation and a stage credit on the production.

The pilot expands `klawiter:` to the draft data base `https://chpollin.github.io/klawiter-rescue/id/`. Wiki and print witness IDs share this base and identify separate witnesses. An IRI identifies its RDF resource. A source identifier is exposed where a consumer uses it to locate a record outside the graph, as for the print object and its parent PDF record. The local migration map preserves the earlier expanded Wiki and print IRIs and the concordance proposal key. It assigns the proposal its existing hash once. Future changes in line segmentation require a checked migration of prior references.

The Wiki category becomes an identified SKOS concept in a scheme for the historical MediaWiki categories, with the original label. The witness links to it through `schema:keywords`. The pilot models the category evidenced for 529. A broader/narrower relationship requires independent evidence from the Wiki category graph. Publisher and person properties point directly to an identified authority when a reconciliation decision substantiates it. The Wiki’s existing local identifiers for the publisher and translator supply links in 529. A future verified SZD organisation entry supplies the direct publisher IRI. The print-side readings retain their names as source-local resources pending reconciliation.

For entry 529 the scoped pilot records Tallinn on the publication event through `schema:location`. The flat Wiki projection provides no `schema:locationCreated` value for that page. The explorer matrix counts the latter predicate.

See [proposal and provenance](print-wiki-merge.md#rdf-proposals-and-provenance) and the [local command](../pipeline/README.md#local-rdf-case-529).

## Flat compatibility model

The flat record uses Schema.org, Dublin Core and `klawiter:` terms, and each entry carries a Schema.org type beside its `klawiter:` type (for example `schema:Book` with `klawiter:FictionEntry`). Main-namespace records name Stefan Zweig as author except those typed as secondary literature, symposium, redirect or other (`pipeline/05_to_jsonld.py`); category and other structure pages name none (including page 6415, `Stefan Zweig Bibliography`, classified as `other` with no extracted publication fields). Under the operator decision of 2026-11-29 (implemented 2026-12-16), historical studies are Zweig's own historical and biographical works and carry `schema:Book` with Stefan Zweig as author. It retains title, year, publisher, place, language, translator, extent, categories, cross-references and source identifiers. On a header-scoped page with a publication layer, year, publisher, extent, location and translator come from its first publication (`first_publication_fields`), so they belong to one block; on a page without edition headers a populated field can still belong to a different passage from another field on the same page. A first match is a compatibility choice, not a universal scholarly rule. On a page without a publication header, a flat place, publisher or translator stays only where the page's first statement (cut before `. Source: ` citations) carries it in a position a rule binds to the described publication (`statement_bindings` in `lib/publications.py`); otherwise stage 03 empties it, records it under `unbound_fields`, and stage 03b does not refill it from the LLM cache. The record names such a field in `ruleGaps` with the rule `statement-bindings`, in the flat JSON-LD as in the frontend record. The rule only empties and never chooses a bound alternative. `originalTitle` is the bracket after the first title statement of a translation page ("[Schachnovelle]"), read only for non-German pages of the work categories, and `translations` keeps one item per language heading of the translations section. Beside it the frontend record carries `translationStatements` (`lib/translations.py`), one statement per printing with language, title, container, place, year or `yearRaw`, translator and publisher, every value with its span in the dump-form text and each statement with a hashed `sourceSlice` and, where its passage is displayed, `textStart` and `textEnd` in the displayed text; they are not yet in `klawiter.jsonld`, which needs a vocabulary extension.

Language normally comes from a category under the existing selection precedence. A film or dramatic reading with no category language can acquire a value from an explicit language line (including repeated identical lines, bracketed notes and Mandarin `cmn`) with a source span. On a publication with a film metadata block the reader tests that block for an explicit line where no other language is already assigned. Its human label is retained separately from its registered BCP-47 subtag. The historical source label “Serbo-Croatian” uses the registered macrolanguage `sh`; it is not silently narrowed to Serbian or Croatian. See the [IANA registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry). Publication-scoped language lives in the publication layer described below.

`pageCount` / `schema:numberOfPages` means numbered extent. A citation locator such as “References: p. 425” is not a 425-page book. Since the 2026-12-16 fixes, `find_page_count` in `lib/patterns.py` excludes `"p. N"`, `"pp. N"` and `"pp. N-M"` citation locators, and headerless pages read page counts only inside `first_statement_span(content)`. Translator name transcription and the association of that translator with a publication are separate assertions. Missing, not applicable, not yet extracted and ambiguous values are not yet represented as distinct states throughout the flat layer.

Redirect targets preserve their source title, and a redirect record keeps its own page title as `wikiPageTitle` beside its target's title. Stage 05 resolves literal aliases and redirect chains with cycle protection. A link target is split at its pipe and has its whitespace runs collapsed before the lookup, as MediaWiki does. Resolution takes main-namespace pages only, because a link or redirect without a namespace prefix names one, so a category page of the same title neither receives a redirect nor blocks its alias, and the frontend redirect map holds no key that leads to a category or MediaWiki page. A main-namespace redirect whose target no current main-namespace page carries is listed in `data/output/unresolved-redirects.json` with its page title, its target and the kind of failure (absent target, chain into absent, case variant, diacritic variant, loop, self). The kind names no intended target. The list is a report and no claim, because the claim contract asks for competing interpretations with a decision record, and an absent target offers none without a guess. The withheld Redirect fixer cases keep their open source-revision claims instead. An unresolved `seeAlso` is a diagnostic and must not automatically be described as a genuine red link. The two that remain, on pages 679 and 7232, name titles no current page carries.

### Interview and commentary in entry 6769

[Wiki entry 6769](https://chpollin.github.io/klawiter-rescue/#entry=6769) cites the interview in *Jornal do Brasil* on 2 September 1941, p. 6. The same entry lists the French sketch and its German translation in a Vienna edition of 2019, and a Paris edition of 2020.

In [the reader data](../docs/data/klawiter.json), select `sourcePageId = 6769` and compare the `fieldEvidence` spans with `fullBibliographicEntry`. The `year` span points to the newspaper date, `location` to Wien in the 2019 citation and `pageCount` to the commentary on p. 265. Each span locates a value accurately. Combining the three would invent a 265-page Vienna publication in 1941.

To test a link to a manuscript, use the newspaper citation to locate the printed interview. Compare the texts before identifying the sketch as the basis for the published wording. A score for title similarity measures neither textual dependence nor the probability of that historical claim.

### Selecting printed translations by work and page

For a study of printed translations in 1934–1942, inspect the publication under the relevant year in `fullBibliographicEntry`. [Page 3036](https://chpollin.github.io/klawiter-rescue/#entry=3036) lists a French translation of *Magellan* in Paris under 1938, a reprint in 1939 and further editions outside the period. [Page 3678](https://chpollin.github.io/klawiter-rescue/#entry=3678) describes a French film of *Volpone* under 1941. The film documents reception through adaptation. Counting it as a printed translation would change the subject of the inquiry.

The kind of link from a work of Stefan Zweig Digital to these two pages is a proposal there. Compare the pairs of work and page before counting editions, because a change in the selected pairs can leave the total unchanged.

## Publication and contribution scope

A source page can describe several publications. The flat record answers with one value per field, so it can join one publication's imprint to another publication's language and describe a publication the source never documents. Page 4445 showed this in the interface, where the year, place, publisher and extent of a German book from 2000 appeared beside the language of an Arabic article from 2015. The frontend record therefore carries a second layer in which every fact belongs to the publication it was written under. The flat fields keep their meaning and their values, so search, facets and exports continue to work on them.

Stage 05 builds the layer from the page's source text through `lib/publications.py`, which segments with `lib.editions.segment_page`, the same function Gate 1 uses. Publication identifiers, source slices and extents therefore agree with the edition graph wherever both cover a page; `klawiter:publication/{page}-{year}-{suffix}` corresponds to `klawiter:edition/{page}-{year}-{suffix}`. A page without a publication header receives no layer. Author pages are the exception, whose thesis or plain citations are read as publications (`lib/citations.py`).

The records live in one file per source page under `docs/data/publications/`, named by page id and reached through the template in `_meta.publicationCoverage.pathTemplate`. The main dataset keeps the page-level summary, so search and facets work without loading any of them, and the interface fetches a page's file when it shows that page. The canonical Work/Edition graph stays the reference structure for multi-edition pages, and the flat `klawiter.jsonld` does not carry the layer. Carrying the layer into the canonical RDF needs a vocabulary extension and remains open work.

### Wiki page kind

Every content page of the main namespace carries `wikiPageKind`, one of work-hub, edition-page, author-page, other or undetermined. `wikiPageKindRule` names the rule that decided it and `wikiPageKindEvidence` the category, page title or source passage it read, with offsets into the dump-form source text. A VIST title or a translations section on a page of Zweig's own works makes a work hub. An Authors category, or a "Translations by Zweig" page titled by a person, makes an author page. Adaptation, event, periodical, index and pure cross-reference pages are other. A page filed as one item in one language is an edition page. A page the rules cannot decide stays undetermined, because it names several category languages, has no body or no category, or carries conflicting categories. The largest undetermined group names only Bosnian, Croatian, Serbian and Serbo-Croatian as languages, and whether that group counts as one language is open. The kind describes the page and asserts no work identity. The `pageKind` of the publication layer is a separate card label and keeps its meaning. The rules are in `pipeline/lib/page_kinds.py`, the counts in `_meta.wikiPageKinds` of `docs/data/klawiter.json`.

### Cited print addresses

`printAddressCitations` lists the print addresses a page's text cites, read syntactically into volume, section and entry number, each with its token and passage spans and the state `cites`. No citation is matched against a print record or read as identity. Addendum codes count anywhere. Main-volume codes count only after See, Rep, Cont. or Correction to, inside a bracket or parenthesis, or continuing such a citation. Bare numbers after an address stay unread, because they may be entries or pages. Known misses are list lines that start with an address, the section ranges of the 1991 contents on page 2101, an address without a full stop before it inside a bracket, and "From" before an address. The reader is `pipeline/lib/print_addresses.py`.

A wiki page that no concordance claim names is unlinked, which does not make it absent from print. That set holds structure pages and pages whose text cites a print address, and it changes with the concordance rules.

### Page-level fields

| Field | Meaning |
|---|---|
| `pageKind` | `author-page` where a source category path carries the segment Authors, otherwise `edition-page` for several publications and `single-publication` for one |
| `publicationCount` | number of publications documented on the page |
| `publicationYears`, `publicationPlaces`, `publicationLanguages` | union over all publications, so a facet finds the page under every publication's value instead of under the value of one of them |
| `reviewFlags` | field-scoped hints on flat values, each naming its `field`: `encoding-repaired` for an enrichment value the byte round-trip restored, `encoding-damaged` for a source value emptied because it kept a letter whose bytes were lost |
| `ruleGaps` | the flat fields a stated rule left empty, each with `gapField` and `gapRule` (`statement-bindings` or `damaged-letter`); the provenance label of such a field is `rule-gap` |
| `revisionDates` | the first and last revision of the page, described under Source scope |
| `fieldEvidence` | the position of every page-level value in the displayed text, described under [Value positions](#value-positions) |
| `publicationReviewFlags` | the distinct review flag codes of the page's publications, so a facet can find pages with open cases without loading their side files |
| `sourceRevision` | on a page restored from before a Redirect fixer overwrite, the decision, the restored revision and the fixer revisions |

The side file of a page carries `sourcePageId`, its `publications` in source order and its `nameVariants`, where a name variant is a spelling that differs slightly from a credited name, held with the source line it stands in and `status: unresolved`.

`publicationPlaces` covers the imprint places of every publication together with the place of an article's container, because an article carries its place in the container statement.

### Passages about other publications

The block of a publication often says something about others too. The wiki sets a reprint, an excerpt or a review below the publication, or refers to another page in the middle of its description. A person, an extent or a volume named there is right and belongs to the other publication.

`pipeline/lib/passages.py` finds these passages by their labels and gives each a role, a beginning and an end. The rules for persons, extent, edition statement and volume read the block without them. The offsets stay those of the source.

| Role | Label in the source | Example |
|---|---|---|
| `later-edition` | `Subsequent editions:`, `//` before a further edition | 474 |
| `reprint` | `Reprinted in:`, `This is a reprint of` | 500 |
| `excerpt` | `Excerpt:`, `Condensed version:` | 4422 |
| `single-text` | `Individual Story:`, one text of the volume printed elsewhere | 1740 |
| `review` | `Review:`, `This is a review of` | 3317 |
| `translation` | `Translation:` | 4411 |
| `original` | `French original:` | 3268 |
| `reference` | `See:`, `See also` | 2877 |
| `report` | `Newspaper ads:`, `Discussion:` | 4990 |

A labelled section runs to the next label or to the end of the block. A reference is an aside, and so is the remark that a book is a reprint. Behind it the publication's own statement goes on, as in `See: [[Sternstunden der Menschheit. …]]. Translated by Berta Vias Mahou. 306/(3)p.` (page 2877). A label that opens a block belongs to the publication itself.

The roles are used while reading and are not part of the published data. They name what a passage is about and assert no relation between two publications. The lines of a contents list, the pages without a publication header and the plain citations on author pages have rules of their own.

### Publication fields

| Field | Meaning |
|---|---|
| `id`, `sourceSlice` | identifier, and the exact start, end and SHA-256 of the source block the record was read from; `textStart` and `textEnd` name the same passage inside the delivered `fullBibliographicEntry`, mapped from the raw offsets, so a block the page states twice (page 24) keeps its own position |
| `year`, `yearRaw` | publication year, and the header notation including an approximate `ca.` form |
| `title` | the italic or quoted title of the block, whichever notation comes first |
| `editionId`, `reviewStatus` | the Gate 1 edition node the publication corresponds to, and its state `proposed` or `confirmed`. A publication outside the Gate 1 corpus is `proposed` and has no `editionId` |
| `imprint` | the header statement in its source wording |
| `imprints` | the publisher/place pairs of a co-imprint, one pair per imprinting house |
| `publisher`, `places` | publisher, and every place of publication in source wording, a qualifier such as `UT` or `Switzerland` kept with its place |
| `language`, `languageCode` | language of this publication and its BCP-47 subtag |
| `editionStatement` | an edition statement such as `2nd revised edition` |
| `extent` | `raw` holds the source notation such as `444/(3)p.`, `numbered`, `unnumbered` and optional `volumes` hold its components |
| `series`, `seriesVolume`, `seriesGloss` | series statement, its volume number as a separate value, and an English gloss the source gives in brackets, as on page 5039 with "Tvorba národov" and the gloss "The Formation of Nations"; a "See" cross-reference is no series statement, except where it names a multi-volume set followed by a volume number |
| `note` | source prose that follows the series statement, such as a thesis origin |
| `credits` | `role`, `name` and the literal `creditLabel` of the source. Further authors of a text on an author page have the role `author` and no label. A translation credit can state an intermediary edition before naming the translator, as on page 4426. The edition named in that wording is the translation's source, while the credited person belongs to the publication of the enclosing block. `uncertain` marks a name the source gives with "(?)". The TEI export does not carry this mark yet. |
| `contributions` | contents entries with `title`, `note`, `pages`, `pageStart`, `pageEnd` and their own `credits` |
| `container` | `title`, `place`, `issue`, `pages` or `columns`, and the list `authors` of the journal or volume a text stands in. `issue` holds the number as written, and the export decides whether it counts a volume, a text or an issue ([TEI profile](tei-profile.md#contributions-in-volumes-and-journals)) |
| `online` | `url` and the qualification the source gives it, such as a shortened preview version |
| `reviewFlags` | `code` and readable `detail` of a case the rules cannot decide |
| `provenance` | the provenance class of every reported field of this publication |
| `valueSpans` | the position of every value of this publication in the displayed text, described under [Value positions](#value-positions) |

A field stays absent where the source carries no value for it. Roles use the closed vocabulary `author`, `translator`, `editor`, `illustrator` and `contributor`, and a credit is read only where the label names a contribution role. The role `author` is read only from a label that credits the publication itself to a person, which in the corpus is "A graphic novel by" on pages 4916 and 5110, and "adapted into <language> by" counts as a translation credit. A label such as "Cover design by" stays unread rather than entering as an untyped contributor. The scalar `translator` of the flat record is one credit under the compatibility rule, so an interface must read `credits` and `contributions[].credits` before it says anything about the translators of a publication.

A credit that lists its people sets one credit per person with the same role and label ("Edited … by Knut Beck, Jeffrey B. Berlin and …", page 1665). Two people joined by "and" stay one name, because the reconciliation of persons reads such a pair as one wording. A single name after a comma does not count, since it can be an affiliation or a place. "et al." stays part of the wording, because it tells the reader that the source names further people. The name ends where a second credit begins ("Eden and Cedar Paul with a new Introduction by Leon Botstein", page 495), and the second credit becomes one of its own. A person credited in a bracket that follows the end of a statement edits the series named there and is not recorded as editor of the volume (page 2141), whereas an editor named in the gloss directly behind a title belongs to the volume (page 2991).

`editionStatement` is the first edition statement of the block outside brackets, with the source's `lst edition` read as `1st edition`. Where the block numbers no edition, `Licensed edition` or `Special edition` is read. A statement whose clause goes on with another year belongs to another printing (`2nd edition: … 1999` under a heading of 1998, page 405).

A periodical in italics followed by an attested place in brackets gives `container` its `place`, and `issue` and `pages` are read from the rest of that statement with the grammar of `lib/citations.py`. What a citation left open behind the name of a volume, its author, number, pages or columns, is read by `lib/volume_statement.py`. A publication with a title of its own takes no volume from a later paragraph or from a [passage about another publication](#passages-about-other-publications).

### Effect on the flat fields

The flat publisher takes the imprint of the first publication whose header also names a place, split exactly as the publication layer splits it, so the two layers never disagree. The body patterns keep the entries that never carried a header, and a candidate stating who translated, edited or illustrated a work is refused, because a contribution credit is no imprint. A header without a place is left alone, since its single segment can equally be a publisher, a place or a country.

On a page without a publication layer, publisher and place come together from the first imprint of its own statement (`own_imprint` in `lib/publications.py`). An imprint inside brackets, after a periodical, or behind "See", "Review of" or "Reprinted" belongs to another publication and is not read, so an article about a novel no longer takes the novel's publisher (page 7007). The title is the wording of that statement where the page title cuts it short ("Zwischen den Völkern. Aufzeichnungen und Dokumente …", page 3299); a stated title that does not begin with the page title is not taken. The record keeps the numbered extent, and the TEI export quotes the whole notation around it (`xii/268p.`, page 2795).

A flat value leaves the dump form at one place, stage 03c, through `encoding.source_value`: the quote escape is undone and a whitespace run becomes one space, as the wiki rendered it, so the translator of page 384 reads "A. Druktenis" where the dump has two spaces. The binding check of headerless pages and `value_in_content` compare in the same form. A flat value that keeps a letter whose bytes were lost before the dump was written, a replacement character, a C1 control or a two-byte lead character without its continuation (`encoding.has_damaged_letter`), becomes a gap with the hint `encoding-damaged` and the rule gap `damaged-letter`, because no rule restores the letter and a guessed letter would be a reading the source does not carry. In the current data this empties the titles of pages 2364 and 7432, both taken from page titles the dump stores damaged. The delivered text of page 2364 spells the title intact, and the census accepts a title emptied by this rule. The same test makes the enrichment refuse a cached value with a lost byte, and the enrichment report lists such refusals under `rejectedEncodingDamaged`.

Enrichment values reach the record through a repair. A value that arrived as a Latin-1 or CP1252 misreading of UTF-8 bytes is restored by the byte round-trip and carries the review hint `encoding-repaired` under its field; a value whose bytes were already lost when the cache was frozen empties the field, because an empty field is a smaller claim than a corrupt one. The repaired value keeps its provenance class `llm`, the origin of the value being unchanged by the repair. The class of every reported field is stated, for title, year, language and categories as well as the four fields the enrichment can fill.

### What the layer does not assert

An author page without publication headings lists what one person wrote as plain citations. `lib/citations.py` reads each of them as a publication of its own, with the title, the journal or volume it stands in, issue, pages, year and place. A citation of a volume that has its own wiki page often names no year or place there. Such a value stays a gap in the citation and is not copied from the page of the volume. Works that a review discusses, reprints introduced by a note and pages that only refer to another page give no publication. Undated citations are counted under `undated` in the publication identifier. The rule and its measurement on pages it was not written with are recorded in the [snapshot of 28 December 2026](../snapshots/author-page-rule-2026-12-28/report.md).

An author page can carry an explicitly delimited thesis citation even when the source has no publication heading. The bounded rule reads the quoted first title, university, explicit PhD year and printed extent as one publication. Page 4133 keeps the author's page title and carries an independent dissertation with exact value spans. The university is recorded in the existing source note. It supplies neither a publication place nor a publisher.

The publications listed on one page share that source page, and on an author page they share the author. No translation, edition or work relation between them is asserted here, because the source establishes none. A relation of that kind needs review evidence and belongs in the reconciliation layer.

Every value of the layer is rule-extracted from the source slice it is reported with, so `provenance` reports `regex` for each field. A released title patch sets `editor` on the title ([Pipeline](pipeline-architecture.md)). Model values do not enter the layer.

Three review flags mark what the rules leave open. The rules behind them were revised on 2026-09-23 after an audit found most flags to be parser artifacts rather than conflicts in the source.

- `imprint-segments-unresolved` marks a header whose publisher and place boundary the string does not settle, such as "Reed Library, State University College, Fredonia, New York". The split keeps a trailing qualifier with its place. The qualifier lists are cited in `lib/patterns.py` (USPS state codes and names, Canada Post codes, Brazilian state codes, the Natural Earth country names vendored under `docs/vendor/`, and regions attested with their page). A legal-form suffix stays with the publisher. A co-imprint joined by " / ", " // ", "; " or an "and" between two complete statements yields several publisher/place pairs. Commas inside brackets or quotation marks never split, and "[s.n.]" and "[s.l.]" are absences.
- `contents-pagination-exceeds-extent` marks contents that run past the extent the notation declares, numbered and unnumbered pages together, and each volume of a set against its own extent. Page 1891 (`444/(3)p.`, contents ending at (445)) is therefore no longer flagged, while pages such as 204 and 4554 keep a genuine overrun.
- `missing-location` marks a publication header without a place. An imprint set after the closing bold, a single place attested by the location stock, the "Place: Publisher, YEAR" statement on the first body line of a date-only header with the same year, and an imprint that closes the header line after the bold date (with the year in brackets or without a year, a second publisher sharing the place before it) are read as places before the flag applies.

A contribution's pages are its first page statement outside brackets (including Roman numerals and `pp. ??` placeholders, with credits outside brackets read alongside). Contents sections open on `Contents:`, `Contains:`, localized `[Contents]:` and plain `Contents:` headings, stop at a "See", "(First/Re)printed in", "also printed in:" or nested reprint `<lst>` block, and end at a wiki heading or bold reprint label. Multi-volume sets do not inherit Vol. 1's extent; two-volume extents joined by `&` or `p. and ` record `volumes` and sum numbered pages; multi-section Arabic slash pagination, no-dot (`466p`) and double-`p` (`261p/(3)p.`) extents are handled; parallel bracketed film co-imprints (`Ring-Film [Wien] / Kammerspiel-Film [Hamburg]`) split into `imprints`; and [passages about other publications](#passages-about-other-publications) are left out. An unnumbered count without its slash (`VIII/257(1)p.`, page 3268) is read like one with it. A year header followed only by a page locator, as on page 3757, is no publication. Page 1875 still merges its six volumes into one publication, because splitting it would change the Gate 1 segmentation.

`nameVariants` records a bracket spelling that has the same token count and the same final token as a credited name and a similarity of at least 0.85, as with a foreword spelling beside the credited translator's name on page 4209 that differs from it in one letter. Both spellings stay in the record and no identity between them is asserted.

## Value positions

The card shows `fullBibliographicEntry`, the page text after stage 03 removed the category links, the sort key and the wiki markup, while every rule reads the raw dump-form text. `lib/value_spans.py` replays the removal steps of `lib/wiki_parser.py` on the raw text and keeps, for every displayed character, the raw offset it came from, so a raw passage maps to its displayed passage without a search. The replay reproduces the delivered text of every page, and stage 05 fails where it does not.

Each value is located from the passage its rule read it from, its region: the match of a title, an extent, a credit or a contents line in `lib/publications.py`, the header part of a year or an imprint, the match of a stage 03 extractor (`find_year`, `find_location` and their kind in `lib/patterns.py`, `find_title` and the section readers in `lib/wiki_parser.py`), which stage 03 writes to the `field_spans` column. The record carries one evidence entry per value, in the order the record lists the values, under the field's key: `valueSpans` per publication, `fieldEvidence` per record. A compound field (credits, contributions, container, extent, imprints, online) names the part of each value in `part`. An entry takes one of four forms.

Exact span
: `value`, `textStart`, `textEnd`, and `displayed.slice(textStart, textEnd)` is the value. Without `locator` the region's displayed text is the value itself. With `locator: region` the value is the one occurrence inside its region, as a publisher inside the header imprint.

Derived span
: the same keys with `derivedFrom`, the exact displayed passage, and `derivation`, the declared rule that turns it into the value: `whitespace` (a run the display collapses), `markup` (wiki markup the value keeps), `number` (leading zeros), `language-code` (the subtag of a language name), `normalised` (a place or publisher stage 03c mapped, a translator suffix it trimmed) and `link-target` (the page a link names where the display shows its label or the wiki resolved it).

Search
: `locator: search` marks a value no rule read, an enrichment value or a place stage 03c renamed, located as its single occurrence in the displayed text. The enrichment checked that its value occurs in the source without recording where, so this occurrence is the one it checked only where it is unique.

Gap
: `value` and `gap`, without offsets: `repeated` with `count` where the value stands several times in its region or, for a search, in the text, `not-verbatim` where the region holds it in no declared form, `category-markup` with the raw range `rawStart`, `rawEnd` of the one category link it stands in (or `count` where several links state it), `not-displayed` with the raw range of other removed markup, `page-title` for a title stage 03 took from the page table, and `editor-value` for a value a released patch set.

A first match is never taken. A field the source leaves empty (`missing`) or a rule emptied (`rule-gap`) has no value and therefore no entry. A translation statement keeps the raw spans of its values and names its displayed passage in `textStart` and `textEnd`. `_meta.sourceDump` names the dump file with the page, revision and text tables and, under `textFiles` keyed by `sourceBlobId`, the text store file holding a record's text, each with the SHA-256 of `data/provenance/source-dump.json`. The positions are a frontend projection, as the publication layer is; the flat `klawiter.jsonld` carries the delivered text as `dcterms:bibliographicCitation` but no positions, because offsets into it would need a selector model of their own. `tests/test_value_spans.py` holds the contract and its invariants.

## Work/edition model

The ratified Gate 1 corpus consists of main-namespace pages with at least two supported bold year headers (`HEADER_YEAR`, widened in algorithm version 1.6 to single, approximate, range, list, uncertain, reprint, copyright, full-date, decade and bound forms, with moved identifiers recorded in `data/output/editions/id-mapping.json`). This grammar selects a bounded corpus; compound pages outside it remain unresolved by this graph. Since algorithm version 1.5 a year heading followed only by a page locator counts as no header and yields no edition, so page 3757, one publication whose letters stand under such headings, left the corpus. Algorithm version 1.6 adds body imprints on date-only headers and unnumbered/multi-volume extents. Edition values leave the dump form as the flat values do, and a lone header segment the reviewed location stock attests is the edition's place, the reading `editions.resolve_imprints` shares with the publication layer ("Beirut" on page 4101).

| Entity | Identity and meaning |
|---|---|
| `schema:CreativeWork` | `klawiter:work/{page_id}`, work of the source page |
| `schema:Book` | `klawiter:edition/{page_id}-{year}-{suffix}`, segmented publication block |
| `oa:Annotation` | edition's exact source block, start/end selector and SHA-256 |
| `schema:PublicationVolume` | source-documented carrier occurrence; no global collected-volume identity inferred |

A multi-edition page is a level error of the flat model, one page standing for several publications, and no extraction error, which is why it is decomposed rather than repaired field by field. Source order stabilizes edition suffixes and selectors. The graph improves segmentation and evidence; it does not yet model every translator, language, contribution, imprint and pagination relation for every publication. The reader shows each publication as a block with its own address, but a filtered list opens the card at its top instead of at the first matching publication (D4 in [Design](design.md#departures-of-the-committed-code)). Those are acceptance gaps, not reasons to reapprove the already ratified separation.

### Manifestation and impression

The IFLA Library Reference Model (LRM) distinguishes a work, its expression, the manifestation that embodies it and an individual item that exemplifies that manifestation. The manifestation boundary rests on the content and the production plan. A substantial textual revision gives a new expression embodied in a new manifestation. The same expression may appear in a different format or in a separately issued publication from another publisher. A minor packaging change may fall within one description. A binding added to a single copy after production belongs to the item. [IFLA LRM, LRM-E4 and LRM-E5](https://www.ifla.org/wp-content/uploads/2019/05/assets/cataloguing/frbr-lrm/ifla-lrm-august-2017_rev201712.pdf)

Entry 11 reports a 1910 publication of *Emile Verhaeren*, a second impression in 1910 and a revised edition in 1913 with different pagination. The [role selection](tei-profile.md#role-pilot) identifies the 1910 and 1913 publications separately. The second impression has a source statement and a provisional reading as an impression of the 1910 publication. Independent description requires evidence of the characteristics that distinguish it. The string “edition”, “impression” or “reprint” in a source is evidence to interpret in context. [Designation of edition in DCRMR](https://bsc.rbms.info/DCRMR/edition/Designation-of-edition/#32232-words-such-as-impression-or-printing) [Source selection](../data/provenance/role-pilot-selection.json)

The selection for entry 212 reads the source wording `248p.` as the extent of the edition. Entry 5746 illustrates a different scope. Its Wiki heading groups citations including Barcelona 1963 and Buenos Aires 1940. The ranges `pp. (120)-127` and `pp. (161)-173` locate the contributions within their respective host publications. The delivery exports the translating organisation, and the decomposition of that entry is open. The heading, host, contribution title and page range need their respective scopes before the entry is used as a model for other compound pages. [Wiki data](../docs/data/klawiter.json) [TEI profile](tei-profile.md#registered-editions-and-selected-values)

### Person identity and credited role

The authority decision identifies the person or organisation. The role statement links that agent to a particular resource and cites the evidence for the relationship. One person can have several evidenced roles at the same target or in different resources. For a translation, the most precise target is the translated expression when it can be identified. A cover credit belongs to the publication it describes. A foreword or review can have an author at the level of the contribution. A stage credit belongs to the production it describes. Dedication and mention describe their own relationships to a resource.

The Wiki publication layer stores the literal `creditLabel` beside the broad role. Labels such as “edited with an introduction and notes by” preserve evidence for finer roles and need checking within the surrounding publication or contribution. Rule-based role discovery is a way to retrieve candidate passages. Page counts with matches, counts of credit statements and counts of identified people are different measures. [Structured publication model](#publication-fields) [Role pilot](tei-profile.md#role-pilot)

## Statement states

- `proposed`: an unreviewed statement, or one decided by an LLM agent. It may come from a rule, an LLM or a person.
- `confirmed`: a source-bound statement decided by a person or confirmed by an exact deterministic rule.
- `contested`: an open statement with competing interpretations and review history.

Who decided is kept apart from what was stated. `pipeline/lib/producers.py` is a closed register of deciders by producer class (`llm-agent`, `person`, `rule`), and an unregistered decider fails the build. Only a `confirm` or `correct` by a person or a rule publishes a link, closes a claim or confirms an edition. A decision of an LLM agent, delegated ones included, stays in its decision file and in the review history as a proposal, attached to the subject as `proposedDecision`; `decisions.json` names each subject's producer class and state under `decisionStates` (operator principles of 2026-10-24). Since the operator decision of 2026-12-18 the TEI for Stefan Zweig Digital is an exception. It carries links that two LLM agents agreed on, as proposals, and since 2026-12-29 it marks those as confirmed that the rule of `pipeline/link_rule.py` decides ([TEI profile](tei-profile.md#links-to-wikidata)). Gate 2 publishes none of them.

A `klawiter:ContestedClaim` has a stable ID, subject/predicate, source evidence, interpretations, review actions, `claimStatus = contested` and `decisionStatus = open`. It remains in the final graph while the disputed relation is withheld. A recorded decision closes it without removing it. The claim then carries `claimStatus = resolved`, `decisionStatus = decided`, one `accepted` and the other interpretations `rejected`, the decision as a further review action with its date, and `klawiter:reviewNote` for what the decision leaves open. Only the accepted reading becomes a relation. The decision lives in `data/reconciliation/edition-modeling-decisions.json` as the `resolution` of the claim, so removing it restores the open claim.

Gate 2 keeps authority claims the same way. `docs/data/reconciliation.json` lists open claims under `contestedClaims` and decided ones under `decidedClaims`, the latter with accepted and rejected readings, the basis of the decision and its review notes. Gate 2's queue has no released authority resolution. The authorised person assignment for entry 212 is held separately in the [register of the first three pages](../data/provenance/szd-pilot-edition-ids.json). The compound place subjects "Sofija, Varna", "Varna, Sofija" and "Bloemfontein, Kaapstad", Tyresö (principal-item reading) and Kuwait are open again, each with the reading the agents chose among its interpretations (`candidateSource: llm-agent-proposal`). Saint-Aignan stays open, because the source does not settle whether it means Mont-Saint-Aignan. Open claims of the type `source-revision` record the withheld Redirect fixer cases described under source scope; the restorations themselves are an exact rule that stage 01 re-detects from the dump. In the flat `klawiter.jsonld` a place, person or publisher node under an open claim references it through `klawiter:hasContestedClaim`.

The graphic novel `klawiter:edition/4916-2016-b` is the one open work binding. Claim `klawiter:claim/work-binding/4916-2016-b` carries the adaptation reading proposed by the main instance on 2026-09-22 as a `propose` review action, and the claim stays open, the edition stays contested and the binding is withheld. The candidate `klawiter:work-candidate/4916-2016-b-adaptation` keeps its identifier as a candidate, `schema:isBasedOn` the Schachnovelle work `klawiter:work/4916` and translating the French graphic novel of 2015 on pages 675 and 5110, until a person decides. The source pages give the German edition 120p. (page 4916) and 128p. (page 5110); the difference is held as the review flag `extent-differs-across-source-pages`.

## Reconciliation

Gate 2 separates candidates, decisions, claims and `publishable-links.json`. Location candidates, the SZD work index, and translator/publisher candidates are frozen inputs. The agent candidate stock uses a minimum occurrence threshold; absence from that stock is not evidence of absence from the bibliography.

Only `confirm` and `correct` publish authority links in the canonical data. `reject` retains the negative decision. `unresolved` retains alternatives as an open claim. Superseding decisions preserve their predecessor. Stage 05 consumes the publishable layer, never promotes a candidate itself.

Place decisions follow four rules. A place that Wikidata models both as town and as municipality takes the principal item, the one carrying the English Wikipedia sitelink (Amsterdam, Tyresö). A place the source marks with a question mark receives no identity. A subject without a source occurrence and without a current record receives no decision. A string naming two distinct places (St. Petersburg, Hyderabad) is a homonym choice the compound-place rule does not reach, and deciding it needs source-external evidence the operator would have to admit, so these subjects stay open.

Occurrence evidence includes page/text IDs, source lines and hashes. Multi-part place matches retain component information, and a component match counts only where one imprint, a bold edition header or a bracket, contains every component as a whole word. Before this rule the claims on "Sofija, Varna" took evidence from ten pages on which the two cities stand in citations of different publications. Agent occurrences are tied to entries carrying that field; a `sourceMatchMode: field-value` fallback or a spelled-out null finding is weaker than a literal line match and remains distinguishable. RDF contexts preserve nested page-summary and contested source-evidence fields; the RDF tests assert literal preservation, beyond JSON object presence.

## Provenance and review scope

The frontend field layer uses `regex`, `llm`, `missing`, `rule-gap` and `editor`, and reads `expert` as a legacy alias of `editor`. `missing` is a field the source leaves empty, `rule-gap` one a stated rule emptied, whose rule the record's `ruleGaps` names; `verify.py` counts a rule gap apart from a false negative. Its browser patch overlay currently happens after canonical JSON-LD export and is not yet propagated into every canonical graph and quality report. For extraction provenance, however, stage 05 now emits `klawiter:fieldProvenance` (`provenanceField`, `provenanceClass` in `{"regex", "llm"}`) on every flat `klawiter.jsonld` record, validated by `data/schema/flat-shapes.ttl` (implemented 2026-12-16), while TEI marks the same values with `#app-llm`. Browser exports and playground projections also have distinct scopes; see [Frontend architecture](frontend-architecture.md).

Gate artifacts carry input/code hashes, PROV activities and EARL/validation results. Occurrence matching establishes that a string is present, not that it belongs to the intended publication.

The frontend `review` object carries status, reviewer, time where present, per-field actions and `scope`, the list of fields the decisions cover. For most reviewed entries that scope is the place alone. A `reject` yields the status `reviewed`, which records a decision and no verification. The interface names the scope in its review label, so a badge does not suggest that the whole entry was checked, and an open claim on a value stays visible beside it.

The review vocabulary of this object differs from the statement states. Its statuses are `proposed`, `reviewed`, `contested`, `confirmed` and `approved`. Stage 05 maps a place decision of an LLM agent to `proposed`, and the review object names `producer`, `fieldStates` and a `basis` such as "proposed by LLM agents, source occurrence checked, no person". Review objects cover `location`, `publisher` and `translator` fields where Gate 2 holds a decision for that value; every agent decision stays a proposal until a person confirms. The editions of the agentic sample reconciliation of 2026-08-21 under `data/output/edition-samples/reviews/` are `proposed` with the agents' disposition as `reviewDecision` and `reviewProducer`, and no edition is confirmed. The twenty place decisions that rested only on the test fixture `tests/wikidata_ground_truth.json` were demoted on 2026-10-23 (commit 7994ccb).

The frontend `_meta` names the producers a value's provenance chain points to. `editionReview` names the review artifact behind every edition review state and its producer, the agentic sample reconciliation of 2026-08-21 under `data/output/edition-samples/reviews/` with its two reviewers and its verifier, all of them agents. `llmEnrichment` names the run behind every `llm` label, with mode, cache, model, prompt hash, freeze date and the cache's own statement of what it does not record. Stage 05 writes the first and `inject_provenance.py` the second (introduced in frontend schema 1.8; current schema 1.11). The position of a value in its passage comes from the pipeline ([Value positions](#value-positions)); the browser computes none. Verification flags are read from `triage.json`, which lists flags only, so an unflagged value is reported as unflagged and never as verified.

## Correction Protocol

The browser saves a local session and exports decisions; it does not write into this repository. Released field patches replay into the frontend and preserve `edit_history`; released reconciliation patches enter the Gate 2 rebuild and preserve `supersedes`.

Field replay validates positive integer IDs, timezone-aware timestamps, actions and permitted fields. Invalid patches or unknown targets abort the batch before frontend persistence. A differing `oldValue` currently produces a warning; it does not veto the authoritative patch. Exact examples and maintenance instructions belong in the [patch-store contract](../data/corrections/README.md).

## Joint provenance case for entry 212

A local case described the wiki publication and two print objects as three source-bound candidates with proposed identities, and a local page let a reviewer decide fields and identities in a journal. The operator judged the page unsuitable as an editorial workspace, its journal holds no decision, and the program was removed on 2026-12-28. Its code is in Git up to commit `926ee95`. What the case established stays valid for the Rescue Tool.

- Each candidate keeps its own source identity. The identifier of Stefan Zweig Digital names the edition, and a link between print and wiki stays a proposal until it is decided.
- A correction keeps the original statement and its selector. A corrected wiki field changes the bibliographic field, while a corrected print reading stays with its witness.
- A rejected identity stays in the decision history while its relation is withheld. An open identity stays visible as contested.
- A decision records the field or claim, the reviewer, the time, the previous and the new value and the reason, and it is validated before it is stored.
- The matched extent establishes agreement on that field alone. Place and publisher on the print witnesses need a reading of the page image, because the PDF text layer maps some characters incorrectly. [Source review](../snapshots/semantic-source-review-2026-11-28.md#what-the-source-checks-establish)

## Statistical exploration

The local analysis uses the edition-page class of the published wiki projection, the print-object records, the proposed concordance and the existing field comparison. Its CSV distinguishes wiki pages, print objects and publication pairs. Ratios retain the numerator and denominator. Quantile rows give the sample size and interpolated value. It records common missing-field patterns for wiki book pages and print book editions, and compares the date and language profiles of the wiki edition pages that reach each selection stage. Its PDF is rendered from the same in-memory aggregate as the CSV. The [pipeline command](../pipeline/README.md#local-statistical-exploration) defines the output and column semantics.

The book completeness measure groups Wiki edition pages typed as books and print objects typed as book editions. It counts year, place, publisher and extent individually and together, using the source-specific readings and all members of each group as the denominator. An empty field can be absent in the source or unresolved during extraction. Each source population is counted once. Joint field presence describes the available descriptions without indicating whether a reading is correct or whether the other source holds the same edition (book-completeness figures live in the local statistical exploration outputs under `data/print/derived/`; dated reviews are indexed in [INDEX](INDEX.md#storage-zones)).

### RDF explorer counting rules

The unit of field coverage is a Wiki content page in the flat RDF export. Redirects and structural pages outside this population have no place in its denominator. The denominator of a share by page function is the number of eligible pages of that function in the current selection. Its numerator counts a page once if at least one RDF value exists for the field. Zero percent means that none of the pages in a nonempty group has a value. A dash represents an empty group. Counts for different fields can include the same page. A populated field measures availability in the flat graph. Editorial accuracy and the number of manifestations require other evidence.

The exact combinations partition the selected page function by presence or absence of each displayed field. A combination lists every present field, including the empty combination where none of the fields has a value. Row percentages use all eligible pages of that page function in the current print selection. Filtering the combinations by the active field narrows the rows while retaining that denominator.

The field route subdivides the covered pages by recorded extraction method and kind of evidence for the selected field. The exporter joins field evidence by page ID, source text ID and a matching single RDF value. The aggregate keeps the recorded unmatched or unresolved categories. A text anchor, a Wiki category, several possible anchors and the absence of a verbatim match are distinct conditions. A value may have a text anchor regardless of whether its recorded producer was a rule or an LLM. The percentage for each segment uses the pages with a value in that method as its denominator.

The panel of proposals counts print objects by the number of distinct target IRIs of their `samePublicationAs` proposals. Its denominator is the full local print-object inventory. The one-target and multiple-target selections restrict the Wiki set to eligible pages reached by those objects, with each page counted once per selection. Several target IRIs can point into the same Wiki page. A Wiki page can occur in both selections. Objects with zero targets stay in the count and provide no Wiki subset. The count measures candidate coverage and ambiguity. The reach of the Wiki uses all eligible Wiki pages within each page function in four disjoint groups, pages reached by neither print group, by the one-target group only, by the multiple-target group only, or by both. The one-target and multiple-target totals reconcile with the respective filter populations once their shared pages are included.

### Holdings map in the explorer

The holdings map draws one cell for every Wiki content page of the explorer and one for every structured print object. The two populations keep their units. Every criterion shows a count of Wiki pages beside a count of print objects, and the map states a selection per source as selected units out of the source total. No figure adds pages and objects.

A criterion partitions each population. The source, the print match, the period of the recorded year, the type, the state of one field, the share of text without a located value and the place in the source each assign a unit to exactly one category. Categories chosen inside one criterion are alternatives, and criteria combine as conditions that all hold. The count beside a category applies the other criteria and leaves its own criterion open, so the rows of a criterion show what choosing them would give.

The print match uses the classes of the overview. A print object falls by its number of distinct proposed targets, and a Wiki page by whether objects with one target, objects with several, both or none propose it. The field state reads the same method per Wiki page as the provenance chart and separates a gap by rule from an empty field. A print object has a state for year, publisher, place and extent from its first imprint and its extent, and the other fields are marked as having no print counterpart. The period bins are those of the statistical exploration.

The share of text without a located value divides the characters no located value covers by the length of the unit's text. For a Wiki page the located values are the field evidence and the value spans of its publication layer, and for a print object its span-bound values without the type span. The measure describes what the extraction read. A low share does not show that the values are right.

### Proposal network in the explorer

The proposal network joins print objects and Wiki targets into connected components over the distinct `samePublicationAs` pairs of the concordance. A target is a publication IRI or a whole-page IRI. Several claims for the same pair become one edge that keeps every distinct combination of agreeing fields and rule. Every print object with at least one proposal and every proposed target lies in exactly one component. Print objects without a proposal stand outside the network and are reported as their own figure.

Each component is classified twice. Its shape follows from the counts of print objects and targets, one and one, several and one, one and several, several and several. Its Wiki side is one class in this order of precedence: targets on several Wiki pages, several publications of one page, a whole page beside one of its publications, a whole page alone, one publication alone. Both classifications partition the components. Components, print objects and targets are counted separately and are never added together, and each matrix cell, row and column sum refers to the unit chosen. The network shows where the proposals could hold together and where they contradict each other. It decides nothing, and every edge stays proposed.

### Field route in the explorer

The field route counts pairs of one Wiki content page of the explorer and one of its six fields. Every pair takes exactly one path through four stages, so each stage partitions the selected pairs, and the paths add up to the pages in the selection times the number of selected fields. The origin is the recorded producer of a value (rule, LLM or an unrecorded method), or for an empty field its gap kind, a gap by rule or empty in the source. The evidence is the kind of field evidence the profile joins to the value, and an empty field has none. The review state is the field state of the projection's review object, and a field without one counts as not reviewed.

The TEI stage reads the `biblStruct` elements a page's source entry describes in the Wiki TEI export. It distinguishes a literally equal value, only other values, a value the publication layer adds where the flat field is empty, no value on a page with publications, and a page without a publication in the export. Presence in the flat RDF is no separate stage, because the explorer reads its values from the flat graph. The valued pairs therefore reconcile with the covered pages by page function, field, method and evidence. Print objects have no comparable route, because their records give no LLM producer, no gap kind and no review state per field. Pages whose TEI publication is built from the flat record serve as a freshness check of the export against the projection.

### Timeline of publications in the explorer

The unit detail draws the publications of one Wiki page with a publication layer as a timeline, and the page is its unit. The work of the edition graph is one per source page of the Gate 1 corpus and so adds no identity beyond the page, and a work hub reaches its editions only through prose. Every publication of the layer is one mark, placed at its year in the lane of its language, and a publication without a year or language falls into a group of its own. The translation statements of a work hub are a second unit, drawn and counted apart from the publications and never targeted by the concordance.

A print object enters only through its proposed `samePublicationAs` claims. A claim on a publication gives that publication a proposal mark. A claim on the whole page names no publication and is kept in a separate group at the first imprint year of the print object. The summary counts publications with a proposal and distinct print objects as separate numbers, and it names how many print objects are proposed for several publications of the page. Such an object keeps one mark per proposal, joined by an arc, so it is visible and never counted as two objects. A publication without a proposal is described as without a print proposal, which does not make it absent from print.

### Dashboard in the explorer

The dashboard counts the same units as the holdings map, Wiki content pages and print objects, and reads the same dimensions, so a criterion has the same categories and the same form in the address on both pages. One selection core holds the criteria. Categories chosen inside a dimension are alternatives, and every dimension with a choice must hold. A panel may register a further dimension, which assigns every unit exactly one category and gives the units it does not describe a category of their own. Every bar in the filter column is the share of its category among the units of its own kind that meet all other criteria, so Wiki pages and print objects keep separate denominators and are never added.

The time panel divides the units that meet all criteria except source and period by source and by the period of the recorded year. Units without a year form their own group, and each bar is a share of its source on one scale shared by all sources. The field route panel joins the field route to the units by Wiki page and registers one dimension per field with the TEI states as categories. It reads the origin of a pair from the field dimension of the holdings map. A pair counts as a lost value when a producer gave it a value and its TEI state is another value, no value or a page without a publication, and a gap that reaches no TEI value is no loss. The proposal panel registers the form of a unit's component, pair, fan, fork, tangle or the one large component. A print object takes the class of its component. A Wiki page whose targets lie in several components takes the most tangled class among them. That panel counts components, and no figure adds components, print objects and targets.

A field-route pair counts as a lost value only where the TEI export could carry the value: a producer gave the value, and the TEI holds another value, no value on a page with publications, or no publication on an edition page. The export gives publications to a page with a publication layer and one publication from the flat record to an edition page without a layer. An author page becomes a person there, with the publications its layer reads. No publication on any other page is an expected outcome with a state of its own. A literally equal TEI value reaches the export in one of two ways. The `biblStruct` built from the flat record carries the value with its producer in `@resp`, so an LLM value keeps `#app-llm`, or a publication of the layer gives the same value by rule. `fields.json` lists the first case per field as `teiLlm`. The proposal panel registers a second dimension with one category per component, in which a Wiki page belongs to every component of its targets. A component figure counts as active when it holds a unit of its own class that meets all other criteria, and the panel counts print objects and Wiki pages in the network, each in its own unit, with components given on demand.

### Groups of proposals and the explorer's views

Each proposed print object has one primary Wiki page, the page among its targets that most print objects of its own group are proposed for, with ties to the lower page id. The primary pages partition every group's print objects and size the strips of the large group, so a strip counts each print object once while the group detail counts every print object proposed for a page. The bars of the proposal page count proposed print objects by the class of their group, and Wiki pages by the most tangled class any of their targets lies in. The large group is held together mainly by print objects proposed for several Wiki pages, the strongest with a short generic title, and by whole-page targets on pages without a publication layer, chiefly person and collection pages. Print objects without a read title are rarer in it than in the stock.

The combinations of Felder partition the Wiki content pages of the selected page function and print selection by the exact set of occupied fields, the empty set included, and the view checks before drawing that they add up to the selection. A Wiki page belongs to the one-target print selection when a print object with exactly one distinct proposed target reaches it and to the several-target selection when one with several does, so a page can belong to both. A dragged range on Bestand is a restriction of the selection core, which every count honours.


### Book comparison in Felder

The comparison counts Wiki main-namespace edition pages typed `schema:Book` in the Wiki projection and structured print objects typed `book_edition` in each volume. The fields are year, place, publisher and extent. Print uses the existing scoped summary, including inherited readings where the rules provide them. A print extent reading and the Wiki page count each indicate presence in their source projection. The print type itself can depend on available imprint or extent evidence.

The data hold one exact field mask and one period per observation, including an explicit unknown-period group. Summing periods reproduces the existing book-field patterns. Period shares use the full source denominator. Field shares and patterns use the selected source and period denominator. Periods describe source composition over unequal spans. The Explorer preserves the Wiki page and print object units across the comparison.

## Extraction quality, text coverage and schema contracts

Four measurements describe the quality of the Wiki extraction and stay distinct in reporting and decisions:

| Layer | Executable / empirical artefact | What it measures | What it does not prove |
|---|---|---|---|
| Structural invariants | `pipeline/publication_audit.py`, `tests/test_record_invariants.py`, `tests/test_contradiction_fixes.py` | Internal contradictions across all publications (extent overruns, multi-volume bounds, source-conditioned empty imprints, place distinct from publisher) | Factual accuracy where no internal contradiction exists |
| Source-text coverage | `pipeline/lib/tei_coverage.py`, `tests/test_tei_coverage.py`, `.github/tei-coverage-baseline.json` | Share of source word characters mapped into structured TEI values vs intentionally unparsed full text partitioned across 14 deterministic domain categories (reprint lists, holdings, contents, notes, cross-references, author pages without a citation the rule reads, etc.). The largest category is `missed_contents_or_citations`, lines that look like contents or citations and were not read | Extraction error rate (intentionally unparsed prose is not a defect). The baseline is raised in the same change that moves the figure, so it guards against later loss and does not judge that change |
| Double-blind agent sampling | [agent-audit.md](../snapshots/data-review-2026-12-24/agent-audit.md) (`snapshots/data-review-2026-12-24/agent-audit.json`) | Per-field wrong and missing rates with 95% Wilson confidence intervals on fresh, non-development pages, judged independently by two agents | Scholarly confirmation (agent verdicts remain proposals until human cross-check) |
| Sample against two readings | `pipeline/gold_standard.py`, [first report](../snapshots/gold-standard-2026-12-28/report.md), [closing report](../snapshots/closing-measurement-2026-12-28/report.md), [second report](../snapshots/second-measurement-2026-12-28/report.md) | Share of wrong and of missing values, weighted to the whole bibliography, from two LLM agent readings made without sight of the export | Scholarly correctness. Both readers are the same LLM, so an error they share stays hidden |

RDF and SHACL validation likewise separates two distinct contract tiers registered in [data/schema/README.md](../data/schema/README.md):

- Three active production contracts govern live outputs: `work-edition-shapes.ttl` (Gate 1/2 canonical Work/Edition graph), `flat-shapes.ttl` (derived flat `klawiter.jsonld`), and `szd-pilot-shapes.ttl` (the `o:szd.klawiter` GAMS search RDF emitted by `szd-TORDF.xsl`, whose terms `SZDO` 3.0.0 defines as the stylesheet writes them, with place and publisher as text).
- One frozen local research pilot (`curation-529-shapes.ttl`) stays pinned by unit tests, because the RDF explorer reads its case, and does not govern production delivery.

## Canonical evidence

[Status](status.md) links current counts and open work; [Testing](testing.md) defines what the evidence proves. Quality population, source occurrence, semantic correctness, complete modelling and user acceptance are separate measurements. The pair comparison selects cases by text similarity, title and year. Several pairs may cite the same Wiki page, so the selection profile counts distinct pages. The profile's change across selection stages describes the resulting subset. A corpus-wide accuracy estimate requires independently reviewed cases, including cases with no proposed match.
