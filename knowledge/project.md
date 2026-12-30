---
title: Project
aliases: [about, project context, klawiter, provenance]
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: maintained
language: en
version: 1.0
tags: [project, context, provenance]
created: 2026-03-29
updated: 2026-12-30
authors: [Christopher Pollin]
template:
  name: Vorlage Projekt-Wissensdokument
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/project.md
related: [data, pipeline-architecture, frontend-architecture, testing, governance]
---

# Project

The project rescues the Stefan Zweig bibliography that Randolph J. Klawiter compiled, from the SQL dump and binary text stores its MediaWiki left behind, into complete JSON-LD holdings, a static research interface and a source-bound curation layer. The active output is the bibliography of the wiki as TEI for Stefan Zweig Digital ([TEI profile](tei-profile.md)). Relating the rescued wiki to the three printed volumes in a local print strand, the merged bibliography, the RDF explorer and the curation surface are deferred since 2026-12-18 ([Plan](plan.md)).

## Data basis

Randolph J. Klawiter compiled an international Stefan Zweig bibliography at the University of Notre Dame. The transmitted MediaWiki holdings contain first editions, translations, secondary literature, film adaptations, correspondence and further publication forms in more than 40 languages. After the wiki was decommissioned, an SQL dump and eight binary text stores remained.

The source stays unmodified. All transformations are produced from versioned code, frozen inputs and traceable decisions.

## Responsibilities

- Randolph J. Klawiter is the author of the bibliography.
- Christopher Pollin is responsible for the data rescue, data model, software and documentation.
- The Literaturarchiv Salzburg is the institution the bibliography is published with (operator decision of 2026-09-23). Its Stefan Zweig Digital initiative supplies the scholarly context as well as the frozen SZD work index for reconciliation candidates.
- Digital Humanities Craft, with Christopher Pollin as responsible editor, publishes the bibliography as open data (operator decision of 2026-09-08). The publication is titled "Stefan Zweig Bibliography", after the wiki, and cited as "Stefan Zweig Bibliography (Klawiter)" (operator decision of 2026-09-23). It is a data publication of the rescued bibliography, and the term digital edition is not used for it.
- Automated and agentic checks supply evidence. Institutionally content-changing work decisions remain with the responsible domain staff.

## Data Integrity

Bibliographic statements must be documented in the MediaWiki source. Source-conditioned gaps stay empty. Rule-based and frozen LLM extraction may only structure existing values. The pipeline tracks per-field producer provenance across the tracked flat fields in `docs/data/klawiter.json` and emits `klawiter:fieldProvenance` in `data/output/klawiter.jsonld`, while publication-level and print-strand provenance remain bounded as documented in [Data and model](data.md) and [Current status](status.md). Authority-data relations of the canonical data arise exclusively from documented `confirm` or `correct` decisions. The TEI for Stefan Zweig Digital also carries links that LLM agents proposed, of which a rule has confirmed a part. Each link names its producer ([TEI profile](tei-profile.md#links-to-wikidata)).

Uncertainty is a data state of its own. Contested statements have a stable identity, a documented occurrence, competing interpretations, review history and an open decision status. They belong to the final holdings, yet produce no confirmed relation.

## Research and Publication Frame

The methodological contribution consists in a lossless data rescue with two coupled control loops, systematic pipeline improvement through aggregated checks and object-level expert curation through versioned patches. This preservation claim concerns current page identity, not complete extraction of every bibliographic fact. [Current status](status.md) records that distinction and the remaining acceptance work. [[governance]] describes the ratified contract, [[testing]] the reach of the evidence.

The deliverable subject comprises data, the TEI for Stefan Zweig Digital, vocabulary, software, static interface, provenance and validation artifacts. A new Klawiter publication is not part of the repository mandate. The Klawiter blog post is written outside the repository, and its claim check against the repository is kept as evidence in `snapshots/evaluations/`. External live write-backs and institutional work decisions remain later options. The wiki/print merge is worked on since October 2026 as a strand outside the production run ([Merged bibliography](print-wiki-merge.md)); print addresses and evidenced claims can join the production run as a frozen file without print text (decided on 2026-10-24 under the operator's delegation) once the operator releases it, and whether print values are delivered depends on the open decisions on rights in the print volumes and on admitting print as a source of values.

## What the project has learned

### Which publication a passage speaks about comes before what it says

Three of the largest errors of this project had one cause. A wiki page speaks about more than one publication, and the rules did not settle which one a passage describes before they read a year, a publisher or a person from it. The first data model kept one record per page and set the language of an Arabic article of 2015 beside a German book of 2000 (page 4445). Until 28 December 2026 most of the secondary literature was missing, because the plain citations on the pages of its authors were not recognised as publications. On 29 December books turned out to stand in the volume of a review or an excerpt, and to name the translator of another volume (pages 500 and 1740).

Each case was first repaired by a rule of its own, and the next one appeared elsewhere. A reader therefore needs to know which publication a passage describes before it takes a value from it. For the block of a publication this is now one step with one list of labels ([Data](data.md#passages-about-other-publications)).

A check that asks only whether a value occurs in its source cannot find such an error, and neither did the unit tests. Agents found it who started from the source and did not know the rules. The project answered with invariants over all records, which ask whether a value stands where the publication it describes is written ([Merged bibliography](print-wiki-merge.md), How results are checked).

### Decisions of LLM agents are proposals

A decision of a Large Language Model (LLM) agent is a proposal and confirms nothing, also when the agent decides under a person's delegation. The same review round found the label `confirmed` on decisions made only by LLM agents, and the confirmed editions turned out to rest on an agent reconciliation. Fresh-context agent reviews found the label, and on 2026-10-24 the main instance decided under the operator's principles that every agent decision is a proposal in both strands, so that only a person or an exact deterministic rule confirms ([Journal](journal.md), 2026-10-23–2026-10-24 Wiki data true to their source passage; [Governance](governance.md#operator-principles), Who confirms; [Data](data.md#statement-states)).

### A check has to be able to fail

A check supports a result only if it fails on a wrong one, and several checks here could not. A skeptical review of the print probes found two checks that could not fail, a later review showed that the first validator of the print objects could not fail on a verbatim value from the wrong passage, and the audit of the first TEI export found that the profile schema rejected none of the deliberately broken documents ([Journal](journal.md), 2026-10-23–2026-10-24 Print strand and the plan of the merged bibliography, 2026-10-25–2026-10-30 Record desk and TEI delivery). LLM agents found all three, and the export checks now include a mutation suite whose wrong documents must each fail a check ([TEI profile](tei-profile.md), State of the export).

### A missing record is found only from the source

Checks of the export see what it contains. The measurement of 2026-12-28 started from pages drawn from the source and found that 36 of 39 pages of secondary literature by author described a publication the export did not have, although every test had passed ([report](../snapshots/gold-standard-2026-12-28/report.md)). One rule for plain citations closed most of the gap. The question whether something is missing therefore needs a sample drawn from the source ([Testing](testing.md#measurement-against-independent-readings)).

### Shared with sibling projects

Two sibling projects drew the same core lesson independently. A result that looks consistent can be wrong, and only an independent check against the source or by a person shows it. In CorrespExplorer (DigitalHumanitiesCraft/CorrespExplorer) plausible-looking views hid reading errors of the parser until an independent recount against the source revealed them. In the editor for Stefan Zweig Digital (DigitalHumanitiesCraft/szd-teiCrafter) the agreement of several agents of the same LLM showed that their answers were stable and left their correctness open. These statements about the sibling projects come from a reading of their knowledge folders on 2026-11-16 and are not checked here.

## Standards

- Data model: JSON-LD with Schema.org as the base vocabulary and the project's own `klawiter:` vocabulary, published under `docs/vocab/` in Turtle and JSON-LD, which draws on SKOS, Dublin Core terms and PROV-O.
- Delivery: TEI P5, checked against the full schema of the release named in [Testing](testing.md) and against the project's own [profile](tei-profile.md).
- Validation: SHACL shapes for the Gate 1 and Gate 2 graphs, whose results are recorded as EARL reports, and for the print records of the local print strand.
- Provenance: PROV activities with input and code hashes in the gate artifacts.
- Authority data: Wikidata identifiers, published in the canonical data only from a person's or an exact rule's `confirm` or `correct` decision, and in the TEI for Stefan Zweig Digital also as named proposals or as links confirmed by the link rule.
- Citation export: BibTeX and RIS.

These standards let the data be reused outside this interface. The reach of each graph is stated in [Data and model](data.md) and [Frontend architecture](frontend-architecture.md#export).

## Wider context

The interface is connected with Stefan Zweig Digital and uses the established colour and typography language of the research consortium. The technical holdings stay independently deployable. Details are held in [[frontend-architecture]].

## How the bibliography is cited

A literature and trade sweep of 2026-10-24 read research texts, editions, reviews, dealer and auction catalogues and the data of Stefan Zweig Digital for the way they cite Klawiter. Most research cites the bibliography without a locator, as an entry in the reference list or a footnote such as "vgl. Klawiter 1991". Where a text locates a statement, it uses the print, by page (Stefan-Zweig-Handbuch, 2018), by print address (Meissenburg, 2010, "sub F 28") or by both, as the edition of the letters published by S. Fischer does ("S. 64 [D 156]"). The trade cites print addresses systematically, often beside the running number of the bibliography of 1965 ("Klawiter 136. Klawiter² I, F 46."), and research up to the 1980s and recent local history cite the 1965 numbers as well (Durzak, 1974). A bare "Klawiter" with a number is therefore ambiguous without its edition. Addendum I is cited by page, and no citation of an Addendum I address was found. The wiki is cited rarely and only as a website, once with page URLs of the Fredonia instance and no access date (de Brito, 2016). Those URLs now redirect to klawiter.stefanzweig.digital, where the main page answered 404 on 2026-10-24. Stefan Zweig Digital cites no Klawiter numbers, and no Zweig institution has published a citation recommendation.

The one contemporary review that describes the structure praises the system of references between sections and dates the coverage to the end of 1990 (Prater, 1991), against the publisher's "to 1988". No accessible review explains the asterisk convention, the informant sigla or the abbreviations, which therefore remain to be read from the volumes themselves.

This suggests that the print addresses of the main volume already work as identifiers in research and trade and belong in the merged bibliography as citable, resolvable aliases with volume, section and number, together with the 1965 number where a concordance supplies it. They cannot be the primary identifier, because they cover the print holdings only, were not continued in the addenda and the wiki, and relate to wiki pages in a relation of unknown type ([Print volumes](print-volumes.md), Print and wiki). The project has to set its own citation recommendation ([Merged bibliography](print-wiki-merge.md), Open questions).

## Licenses and Citation

The code is licensed under MIT. Documentation and the structured data are licensed under CC BY 4.0. Permission to publish the compiled bibliography under CC BY 4.0 exists, as the operator confirmed on 2026-09-23. `CITATION.cff` contains the machine-readable citation details; the bibliographic source must be credited expressly on reuse.

The rights in the print volumes are not settled, and the project develops them locally (2026-10-24). A rights survey of the same day found that the US Copyright Office lists Ariadne Press as claimant for the main volume of 1991 and for Addendum I, that Addendum II has no registration, that the compiler died in 2021 and his collection went to the special collections of the Reed Library at SUNY Fredonia, and that the wording and scope of the existing CC BY permission are not recorded in the repository. Facts such as titles, years and imprints are not protected, the selection and arrangement of a bibliography may be, and the European sui generis database right most likely does not reach a maker outside the European Union. Whether print-derived data may be published is the operator's decision with the rights holders; the survey is no legal advice.
