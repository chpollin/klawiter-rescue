---
title: Plan
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
status: active
language: en
created: 2026-10-24
updated: 2026-12-29
generated-with: Claude Code (Claude Opus 5.5)
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
template:
  name: Vorlage Plan
  version: 0.3
  url: https://dhcraft.org/Promptotyping/promptotyping-document/plan
related: [print-wiki-merge, governance, specification, status, journal, INDEX]
---

# Plan

This plan orders the work still to be done on the Klawiter bibliography into two milestones with their entry and exit conditions. It is the forward counterpart of the [Journal](journal.md): finished work leaves it, and the transition that finished it goes into the journal. What is built and why stands in the declarative documents, the merge model and its steps in [Merged bibliography](print-wiki-merge.md), the measurement rules there under Measurement, the interface in [Specification](specification.md), [Design](design.md), [Frontend architecture](frontend-architecture.md) and [Card workbench](design.md#card-workbench), and what the operator accepts in [Governance](governance.md). The exit conditions below point to those documents instead of restating them.

## Resume after the pause of 2026-12-29

The operator had all work paused in the night to 2026-12-29. The decisions below reached this session through the session that coordinates the others, which quoted the operator. They are resumed in this order.

1. Wikidata links and the issue numbers (branch `wikidata-link-rule`, commit `02489da`).
2. The branches of `SZD`, `gams-www` and this repository ([SZD plan](https://github.com/chpollin/SZD/blob/master/knowledge/plan.md#branches)).
3. The rebuilt TEI file with registers and prefixes, below.
4. The ontology under `o:szd.ontology`, after the file is delivered ([SZD plan](https://github.com/chpollin/SZD/blob/master/knowledge/plan.md#ontology)).

Until the rebuilt file exists, the operator does not ingest the folder `10-klawiter-neu`. Only one new file is meant to go into production. `main` holds the state all checks passed on, with the measured export of LF SHA-256 `d6e8e8fc67845cdaa791d96c0b011ff24489775ee39ae19d612ba9d4c84afe4f`. It is the baseline for the comparison in step 3.

### Wikidata links

Decided by the operator on 2026-12-28. Links that are certain are kept as confirmed, the others stay in the data as proposals, and the website carries no note about it. A link confirmed by a rule must not read as checked by a person.

- Done on the branch, each checked with its own tests only: the export states the producer for every linked spelling in `standOff/respons`, `acceptance.py` and a mutation check it, and issue numbers with a point are read whole. That changes exactly two values, `SZDKLA.2159.1` (`No. 14.635`) and page 4899 (`Vol. 137, No. 46.164`).
- Open: the evidence. `pipeline/link_rule.py fetch` had not finished, so `data/provenance/wikidata-link-evidence.json` and `data/reconciliation/link-rule-decisions.json` do not exist, and `acceptance.py` and `tests/test_link_rule.py` fail on the branch. The answers fetched so far lie on the desktop computer under `C:\Users\Chrisi\Backups\wikidata\2026-12-29\`, with the command that continues. The mirror of Wikidata allows 600 seconds of query time an hour.
- Then: run `link_rule.py decide`, run `tests/test_link_rule.py` with its links the reviews rejected and its links moved to namesakes, read a sample of the confirmed links, places with namesakes above all, and correct or remove wrong links. The rule was committed before its results were seen and is not bent to them. The operator is told every wrong link.
- Then: all checks of [Testing](testing.md), and the branch goes into `main`.

### Rebuilt TEI file

The operator agreed on the condition that the result is very good („wenn das alels sehr gu ist, dann amchenw ri das alles“). A part that fails its checks or does more harm than good is left out, and the operator is told.

1. Smaller file. No indentation, and `ana="#not-reviewed"` and `resp="#app-rules"` stated once in the header as defaults, so that the text carries only departures. White space in `quote` and other mixed content stays. Identifiers are not shortened, and the file is not split.
2. Prefixes. A `prefixDef` for Wikidata and for the registers of Stefan Zweig Digital, as `klawiter:` has one. No XML namespaces of our own.
3. Registers. GND and Wikidata stand only at the register entry. The bibliography keeps Klawiter's spelling with a pointer. Persons, organisations, places and works that `SZDPER`, `SZDORG`, `SZDSTA` or `SZDWRK` hold are pointed to there. The others go into a list of the Klawiter file and not into those registers.
4. Matching by fixed rules. An equal name is not enough where several persons are possible. A work also needs evidence that the text is by Zweig, since "Balzac" is not always his book. What the rule cannot settle stays a proposal.
5. Contributions. The records on the pages `1195`, `5390`, `1182` and `4623` stand with `title[@level='m']` and no `analytic`, although the Wiki text describes a contribution to a collection or a newspaper. On page `3160` the note "[Can Yayinlari, 1494; Yasam, 98]" became one series with volume 98, presumably it names two. Both are readings of an agent. The operator's own judgement on the ten entries is still awaited.

The next step after the pause, once the operator says so, is this file, checked and in the ingest package with a short order of what to ingest and what to look at afterwards. The goal was worded by the coordinating session.

- `szd-klawiter.xsl` and, where needed, `szd-TORDF.xsl` read the old and the new file. Both cases are checked locally, so nothing breaks whichever reaches GAMS first.
- The checks of this repository resolve defaults and prefixes before they compare.
- The website release with the waiting commits of `gams-www` comes first, then the folder `10-klawiter-neu`. The operator does both.
- Wikidata links do not hold the file up. A link not confirmed by then stays a proposal.
- The prefixes are left out if they cost more than they bring. The pointers to the registers matter more and also work with full addresses.

How it could be built (proposal, agent, 2026-12-29, from reading `export_tei.py`, `szd-klawiter.xsl` and `szd-TORDF.xsl`; nothing of it is built):

- The short form is a last, reversible step after the present export. A function `expand` restores the full form, so the present checks and mutations keep running on it, and the comparison of the two files is `expand(short) = full`.
- The defaults stand once as a `respons` with an XPath in `@match`, explained in `editorialDecl`. The values with text carry `#app-rules` and `#not-reviewed` in the great majority. Page titles, page identifiers and similar carry neither and must be named as such.
- A place, publisher or person without an entry in the registers of Stefan Zweig Digital gets an entry in a list of the Klawiter file. Each spelling stands there as a name with its own `@resp` and `@ana`, and Wikidata once per entry. This replaces the `respons` per spelling.
- One line per record without indentation keeps the file readable in a comparison and costs little.
- `szd-klawiter.xsl` shows a link only where `@ref` begins with `http`, so pointers and prefixes need a change there first. It and the Klawiter part of `szd-TORDF.xsl` do not evaluate the defaults.
- `SZDSTA` lists holding institutions and offers no match for places of publication.

To be shown before delivery:

- An automatic comparison of the old and the new file after defaults and prefixes are resolved. No value and no published identifier is missing, every difference is intended and listed, and the comparison fails on a file damaged on purpose.
- tei_all, the project profile, the preflight, SHACL and the local GAMS view run with the new file. The stylesheets of `gams-www` have to resolve defaults and prefixes before the file is ingested, so the website release comes before the ingest here too.
- A sample of the new links to persons and works, read at the Wiki text, with the number of errors.

## Goal

The goal of [Merged bibliography](print-wiki-merge.md), Goal, is the criterion of done for the full merged bibliography.

Under the operator decision of 2026-12-18 ([Governance](governance.md#operator-principles)), the **active delivery track** is the Wiki-only Stefan Zweig Digital delivery: milestones **D1** (Faithful export), **D2** (Complete model) and **D3** (Page of Stefan Zweig Digital, local preflight and `SZDKLA.xml` sync) are **completed on 2026-12-18**, and **D4** covers the ingest of each new file into production and its read-back. The **print/human-round track** (M1/M2 print merge, C1 curation surface, production human round P) is **deferred** until instructed otherwise; its exit conditions below stay preserved unchanged so no work is lost. Development of the print strand stays local under `data/print/`.

## Route to version 1.0, proposed on 2026-11-29

This route is a variant beside the milestones below. It orders the same work by what the operator needs to see and decide, and it stands as a proposal until the operator accepts it. The milestones keep their exit conditions, and the route says in which order they are reached and what leaves the scope.

Version 1.0 is one canonical dataset with three outputs. The dataset holds the records of the wiki and the three print volumes, every value with its passage, producer and state, the claims between the sources, the decisions of persons and the groups formed from confirmed identities. The Rescue Tool reads it and writes decisions back. The explorer reads it and shows the stock with its provenance. The TEI is a projection of it for Stefan Zweig Digital. The criterion of done stays the Goal of [Merged bibliography](print-wiki-merge.md#goal).

### Steps in their order of dependency

1. See. The local explorer shows the whole stock before anything is decided. It has a dashboard with a filter column and linked panels and a deep page per subject, the holdings, the proposal network, the field route and the publications of a page ([Design](design.md#local-rdf-explorer)). The operator accepts it one page at a time. What each page still lacks stands in the operator feedback there and in the Open section of the [Journal](journal.md).
2. Read. Both sources are read to the end, and the explorer says where to look first. Its observations are inputs of this step, among them the one large component of the proposal network, the field values that reach no publication in the TEI and pages with many publications and no print proposal. The open reading work stands under M1, Wiki data and Print data, and in [Print pipeline](print-pipeline.md#agent-review-of-29-november), which names the glyph mapping of Addendum II. The step ends with the reading rules frozen and the admissible classes fixed again.

   The data review of 2026-11-29 gives this step its work, each item with the code location in its review.
   - Wiki (implemented 2026-12-16): no extent from a page locator, the extent from the described passage, place and translator from the same publication as year and publisher, LLM values checked against the publication they fill, explicit language lines widened, page 6415 classified as a structure page, and `(N)p.` / `&` extents repaired ([review](../snapshots/data-review-2026-11-29/wiki.md)).
   - Concordance: a page target only as a candidate or aimed below the page, no title key from the author's name alone, more than a place as second field, the year inside the target's slice ([summary](print-wiki-merge.md#agent-review-of-the-concordance-29-november)).
   - Exports (implemented 2026-12-16): the producer of every value in the flat JSON-LD, review states of layer values by open claim and reading instead of string equality, imprints into the edition graph, the field-aware leak check over the published data ([review](../snapshots/data-review-2026-11-29/exports.md)).
   - Print: a deterministic repair of the glyph substitutions of the addenda, objects for sets, reprint lists and collection heads, bracketed imprints kept apart from the described publication, work headings of section E kept out of the entries ([summary](print-pipeline.md#agent-review-of-29-november)).
   - Operator decisions (decided 2026-11-29, implemented 2026-12-16): widened bold year header grammar with Gate 1 algorithm 1.6 and `id-mapping.json`, and Stefan Zweig as author with `schema:Book` for the 535 `historical-study` pages.
3. Model and join. The publication is the unit of comparison. Concordance and reconciliation claims share one schema, decisions go to one journal, and one joint graph holds both sources with its shapes. Amok, 212, 529 and 54 are the fixed cases. This is M2, Shared claim schema and Identifiers, and it needs the operator's decision on the identifier scheme.
4. Decide. The Rescue Tool is built on the joint graph and centred on the field. It reuses the unit view of the explorer, the source text with its located values and the proposed links, as its evidence view, so one component shows the evidence in both tools. It starts with Amok as the conflict and 212 as the agreement and grows to further review classes after the operator accepts it.
5. Measure. The human round runs as [Merged bibliography](print-wiki-merge.md#measurement) orders it. Once the operator sets a threshold, a rule class whose precision the sample shows may confirm, and the ambiguous cases stay with a person. Groups form from confirmed identities only.
6. Deliver. The Wiki-only TEI goes to production as a line of its own, independent of steps 2 to 5, with a read-back of data streams, rendering and search. The merged TEI follows step 5 and the rights decision.
7. Close. The documentation reaches the final state, licence and citation stand, and the operator sets the tag.

### What changed against the earlier order

- The explorer comes first and serves as the instrument that directs the reading work, where the earlier order built it last.
- The explorer and the Rescue Tool share their evidence view. This replaces a separate comparison page.
- The Wiki-only delivery runs beside the other steps and no longer waits for the human round.
- Delegated building follows one pattern: a foundation with a written contract first, then builders in parallel with files of their own, then an independent reader, and the main session checks every result against code and data before it integrates.

### Out of scope for 1.0

Increments 4 and 5 of the record desk, whose purpose the explorer and the Rescue Tool now serve, the concordance to the bibliography of 1965, authority links beyond the existing proposals and the titles the wiki recorded as deleted.

### Decisions that stay with the operator

- The threshold above which a measured rule class confirms.
- The identifier scheme, for which the recommendation in the Open section of the [Journal](journal.md) stands.
- The rights in the print volumes, with the rights holder.
- The second reviewer.
- The acceptance of each explorer page and of the Rescue Tool, and the review decisions themselves.
- Whether the publications read from an entry are the ones Klawiter describes there (E6). Page 212 shows it for a single publication, page 3 for a page that splits into several publications. No test can make this check.

## Milestones

| Milestone | Work | Gate |
|---|---|---|
| M1 Ready for review | wiki data, print data, the second correction of the measurement design, the record desk and sitemap, knowledge and action layer | no person needed; an independent review of method, code and knowledge closes it |
| M2 Merged and accepted | the human round, the concordance measured, shared claim schema and claims file, identifiers, the reconstructed entry, interface acceptance, delivery | needs the operator, a second person where available, and Stefan Zweig Digital for delivery |

### M1 Ready for review

Entry: none. Exit: all items below done, `p14_gate.py --export` green with an empty review log, the production run and both gates green, and a fresh-context review of method, code and knowledge with its findings closed.

Wiki data true to their source passage
- Done when every verified defect class has its root-cause fix, a real-record test and an invariant over all records; every statement carries a typed producer and decisions of LLM agents are proposals; flat values no rule binds are gaps; translations are one statement per printing ([Data](data.md)).
- Still open: human cross-check of the remaining scope questions from the 2026-12-24 blind agent audit ([agent-audit.md](../snapshots/data-review-2026-12-24/agent-audit.md)) and operator decision on deferred TEI coverage data-model extensions (`4854c75`). The 2026-11-29 data-review fixes landed on 2026-12-16 and the contradiction, coverage and five blind-audit parser fixes landed on 2026-12-24 (`44d100b`, `4854c75`, `949eea4`).
- Still open since the [second measurement of 2026-12-28](../snapshots/second-measurement-2026-12-28/report.md): the kinds of errors and gaps it names, and the operator's reading of part of the sample. Its parts `random` and `hard` are unread and can serve a further measurement.

Print data ready for review
- Done when the reading gaps of [Print pipeline](print-pipeline.md), Known reading gaps, that a rule can close are closed, a match to a contents line carries a containment predicate, the agreeing second field is named by its field, an overlap report states per volume and section what exists only in print, in both or only in the wiki, and p12 writes data only.
- Then the measurement base is frozen again: admissible classes fixed anew (`p13_review.py --fix-rule`), changed fingerprints recorded as rehash entries with their reason, moved identifiers as remap entries, no sample redrawn.

Measurement design, second correction
- Done when the points of [Merged bibliography](print-wiki-merge.md), Measurement, that the literature review of 2026-10-24 found missing are implemented: a decision rule that holds at zero observed errors with a minimum number of objects per class and a minimum sample derived from threshold and Holm level; Krippendorff's alpha with specific agreement; the second-reviewer subset blind to the proposals or reported as agreement under proposals, with the operator's double role named; the anchoring effect measured; the order inside each phase randomised; a hidden repeat set; reporting along GRRAS and GUILD.
- Entry: the print data are frozen again, because both change `pipeline/print_volumes/`.
- Before the human round, run `p13_review.py --fix-rule` again, because every later change of code in the hashed closure invalidates the fixed classes.
- Still open: the review mode of the desk presents each reviewer's queue in the order of `review-protocol.json`, hides a reviewer's earlier decision on a repeat showing, posts it as a repeat and never marks it as one; `p14_gate.py` pins the protocol among the frozen samples; the disagreements of the segmentation benchmark are shown in a seeded order.

One record desk and the sitemap
- The operator decided on 2026-10-24 that one card view holds print objects and wiki records, replaces the wiki catalogue locally and carries the review of both sources, and that the sitemap becomes Overview, Records and Documentation ([Governance](governance.md), Operator principles).
- Increments in order: (1) Documentation joining the Data and About pages, help as a dialog, the imprint in the footer, start-page clarity, and a local page check tool that shows a PDF page beside every line and value read from it; (2) the record desk with print and wiki cards in one design; (3) the review of wiki values in the desk, where a person's decision becomes a patch that confirms the value with the producer person, which also gives the end-to-end proof of a human patch through canonical graphs, frontend and exports; (4) Explore as an arrangement of the filtered records; (5) data quality as filters and the review mode of the desk.
- Every record with bibliographic text reaches a card, including the category pages whose text remains after their category links, and a gap by rule reads differently from a gap in the source.
- Increment 2 first cut committed (cb13e6c): `docs/js/record-card.js` renders wiki and print cards, `docs/js/records.js` is the Records view, `pipeline/print_volumes/viewer/records-print.js` adapts print objects, the workbench draws through the same component, and the pipeline supplies value positions (03bb9de, [Data](data.md), Value positions). Still open in increment 2, in this order:
  1. The Chromium trial of both `smoke.mjs` modes passes at desktop and narrow widths with keyboard and pointer scenarios and a separate trial log. Browser review at 200 percent zoom, read screenshots and the integrated review of both card kinds for one publication remain open.
  2. Close the pinned coverage gaps in `tests/record_coverage_expected.json`: record `_provenance` and `@type` (head in `app.js`), `fieldEvidence` and publication `provenance` and `valueSpans` (a declared map of derived fields, critique D4), the remaining `review` and `ruleGaps` field gaps, and the values without a visible chain; then make the test assert zero instead of pins.
  3. Align the gap words of `detail.js` with the data: the pipeline writes `category-markup` and `page-title`, which `_gapOf` does not yet name.
  4. The card head lost the colour and claim noun of the review state; check it against [Frontend architecture](frontend-architecture.md), Rendering of contested statements. The facet sidebar still shows the raw type "category", and the wiki count label still says "entries" because `search_logic.test.js` pins it.
  5. `p14_gate.py` scans `tests/` with hash-pinned Wiki fixture allowances. `page.js` still links the public wiki, and the workbench stacks at 60rem against the 64rem target and its slips do not yet draw through `RecordCard.slip`.
  6. The value positions add substantially to the size of `docs/data/klawiter.json` and the per-page publication files, and since the push of 2026-10-25 the public site loads them; decide a compact form.
  7. Bring Frontend architecture, the card workbench sections of Design and Specification, the departure rows of Design and the task states of Specification to the state of increments 1 and 2. Of the departure rows, D2, D5, D7, D8, D10, D11 (reflow), D12 to D17 and D26 are met by the code of 53b9397, 8a01287 and cb13e6c and close; D3 is still open although its row names increment 1.
  8. Close the items of the UI work package of 2026-10-24 that the code does not yet meet (checked against 28e9962):
     - derive the authority sentence of Documentation (`AUTHORITY_DECISION_NOTE`, `pages.js`) from the summary of `reconciliation.json`, which holds proposals and no published link (D3);
     - open a card reached through a publication filter at its first matching publication, with the "matching" line as a link to it (D4);
     - link every evidence page of a claim to its record and line, and show the description of each reading once `reconciliation.json` carries one (D6);
     - label the page classification row as the rule-based wiki page kind, apart from the head's `pageKind`;
     - rename "Years in source" to "Years named in the source" and correct its help text, because it holds years that are no publication years;
     - in the stacked start-page table, write "Wiki: see A" in the second row of a merged wiki cell (D11, second half);
     - bring text, focus and boundary contrast, link underlines and 16px inputs to the minima of Design (D18 to D22, D25) as part of the browser review of step 1.
  9. After the operator's decision on the open question of [Specification](specification.md): apply an open place claim to a publication by its evidence (page and line within the block) in one function shared by card and export, with page 4426 as fixture, so that a differing spelling of the place is no longer missed.
- Curation surface, prototyped as a local route `#review` on the same components and a trial log outside `data/print/review/` (operator, 2026-10-30: interfaces differ by problem type, and Klawiter's is data curation; the reading card stays calm). Its requirements, from the review of 2026-10-30 and the tool findings of the DIA-XAI repository (`knowledge/usecases.md`):
  - checkability first: a value with a located passage reads apart from one without at rest, and the page title and category line stand as source lines so their values can be checked;
  - text read into a value whose passage is ambiguous reads apart from text no value was read from, and deliberately unread text names its reason (such as the bare numbers after a See address, which may be entries or pages);
  - a mark in the source opens its value and a control leads back, Escape closes a chain and returns focus to its sign, and each sign is named by field and value;
  - a queue with progress and a count of what is unconfirmed, decisions per value (right, change, not in the source, unsure) with the producer person, and a blind mode that hides the proposal until a decision;
  - no decision of the trial log counts for the human round, which starts only after the reading rules are frozen.
  EDIT and the card workbench go into this surface once it replaces them.
- Increment 3 also restores the focus outline of `.editable-field`. Increment 4 lets the translator facet read the credits of the publication layer, from a page-level union of credited translators the pipeline writes, once the decision is recorded. Increment 5 labels the open-claim queue of data quality by entries with the claim count beside it (D9) and renames the workbench class of a card the reviewer flagged to `.is-flagged`, keeping "contested" for an open claim (U13).
- Done when the record coverage test, counting only what a reader can see, pins no field gap and no rendered artefact, every value shows its provenance chain visibly, `check_render.mjs`, `check_review.mjs` and `smoke.mjs` are green, a browser review with read screenshots at a wide and a narrow width and at 200 percent zoom has its findings closed, and the old addresses redirect.

Knowledge and action layer
- Done when the knowledge follows the Promptotyping convention (the Open section of the journal as the one inbox, this plan as the one place of future work, [Specification](specification.md) and [Design](design.md) adopted after their review), README and `CLAUDE.md` route into it and name the print strand, the producer rule and one list of check commands, and a fresh-context audit finds no contradiction between documents and code.
- Still open: the three print documents take names under the naming contract of the convention, and the references to them in the files of the code identity of `p13_review.py` (`p03_records.py`, `_common.py`, `_fields.py`, `sections.json`, `p07_concordance.py`) follow. A changed byte in that closure invalidates the fixed admissible classes, so this rename runs together with the planned refreeze of the measurement base and the `p13_review.py --fix-rule` before the human round, never on its own. The comments of `pipeline/lib/editions.py` and `pipeline/lib/producers.py` still name `knowledge/production-readiness.md`, whose content [Governance](governance.md) now holds; both files enter the code hashes of the Gate 1 and Gate 2 manifests, so their comments follow with the next reviewed freeze of those manifests.

### M2 Merged and accepted

Entry: M1 done.

Human round
- The operator decides the blind sheets, the claim sheet, the review sample with its hard stratum and the disagreements of the segmentation benchmark in the order of [Merged bibliography](print-wiki-merge.md), Measurement, and the wiki values chosen for review in the record desk. The operator decided on 2026-10-30 to start this round after the curation surface prototype C1, on the ground that only production waits for the round. The decision of 2026-12-18 superseded this for the Wiki-only file, which goes into production without the round and is marked as not verified ([Governance](governance.md)).
- Done when the report of `p13_review.py` gives field precision and recall, the precision of both concordance routes per volume and the anchoring effect, each labelled as acceptance by one reviewer until a second person decides the marked subset.

Concordance measured
- Done when the concordance runs as a pipeline stage under the shared claim schema, its recall on silver pairs and its precision from the human round are reported per route and volume, and the overlap report is reproducible.

Shared claim schema and claims file
- Done when concordance and reconciliation claims share one schema keyed by claim, with subject, predicate, object, evidence selector and hash, typed producer, state and decision chain, the existing gate artifacts rebuild under it identically or with a reasoned difference, and the text-free file of print addresses and evidenced claims is built and checked locally under `data/print/`; it joins the production run only with the operator's release.

Identifiers
- Done when every record belongs to exactly one group with a stable identifier that is never reused, print addresses with their volume, the 1965 numbers and wiki page identifiers resolve as aliases to their source records, and joins and splits are recorded ([Project](project.md), How the bibliography is cited). Depends on the operator's decision on the identifier scheme.

Reconstructed entry
- Done when groups form from confirmed identity claims and the desk shows one merged reading per group with the source of every field, the deviations side by side and the open claims visible.

Interface acceptance
- Done when keyboard operation, a screen reader, 200 percent zoom and narrow widths are checked, an independent review given the research tasks of [Specification](specification.md) has its findings closed, and the operator has accepted reading, review and citation on real tasks.

Delivery
- The route is decided: TEI, projected from the canonical data, in the profile of [TEI profile](tei-profile.md) (operator for Stefan Zweig Digital, 2026-10-30). The current local Wiki export has its own verification evidence. [State of the export](tei-profile.md#state-of-the-export)
- The first local export's recorded faults are closed in the current Wiki projection. The ordered checks below remain the delivery criteria. See D4 for the remaining checks after the direct production ingest.
  1. The source text reproduced character for character, with every passage a `seg` that some exported value points to.
  2. Invariants over all records instead of page 212: every field of the record exported or listed as a documented exclusion, producer, passage and state of each value equal to the canonical record, internal consistency (date, extent, language), unique identifiers, sorted and deduplicated input, and no text that is not the record's own in the public export.
  3. The publication layer, one `biblStruct` per publication, and a record type for author pages and work hubs.
  4. Validation against tei_all at a pinned release beside the profile schema, and a tighter profile schema.
  5. The checks the ingest of GAMS and the stylesheets of Stefan Zweig Digital need, from the audit of their requirements.
  6. `szd-klawiter.xsl` and an RDF branch for `o:szd.klawiter`, built and tested in the local harness of Stefan Zweig Digital, then ingested into production by the operator.
- Done when these checks are green over all records, the profile is agreed on a sample object, and the export stands as `o:szd.klawiter` in production, rendered by its stylesheet. The first and the last are done for the Wiki-only delivery, the agreement on a sample object with print sources is open.

### Release backlog of the wiki edition

These items belong to the published wiki data and wait behind M1 unless a milestone takes them up.

- Provenance end to end: one released field correction reaches canonical graphs, frontend, exports, history and reports; M1 increment 3 provides the first real correction.
- Editing per publication stays outside version 1.0, because the acceptance contract asks for propagation of a page-level correction first.
- Page 1875 keeps its six volumes in one publication until a Gate 1 segmentation decision and a field contract for volumes exist.
- The stratified semantic sample is broadened, and curation and export get browser checks with recorded device and task budgets.
- The vocabulary represents the PROV-O sidecar, a DQV quality description and the publishable profile of the LLM provenance.

### Taken over from the journal

These points stood only in the journal until its compaction on 2026-10-28. The date names the entry. Whether a point has been settled since is unchecked.

- The classes of the fifth print review not yet fixed, chief among them language headings glued to entries in Addendum II, lost hosts, forename-first host authors and the letter editions of main-volume K items (2026-10-24).
- Citations name contribution translators and page-level anchors per publication (2026-09-22).
- A read-only triage list of the titles recorded as deleted in the wiki, as a possible separate work package (2026-09-22).
- The neighbourhood check of the publishable PROV profile `llmprov` (2026-08-21).

## Unified curation and reviewed delivery

The operator confirmed the end-to-end scope on 2026-11-28. One local workspace must cover the MediaWiki dump and all three print volumes used by this project. The editor must be able to inspect source passages, verify and correct statements, and decide identity across sources. The delivery is a TEI projection of the curated research data, with the source and decision provenance preserved, for the existing Stefan Zweig Digital interface.

The trial page for entry 212 was removed after the operator's feedback, which leaves the editorial interface open. The [field-centred design proposal](design.md#proposed-field-centred-review) records an acceptance case with conflicting values. Review that case before extending the surface to every review class.

The 1965 bibliography is an additional comparison witness. Its scan can be consulted locally, and its old-style numerals require a verified OCR or transcription pass before their use as citation aliases.

Corpus coverage must account for confirmed values, source gaps, rejected readings and unresolved conflicts. A run must report which source classes and decisions are in scope, and references can resolve only to the reviewed version they name. A proposed print–wiki match supplies evidence for comparison. An accepted identity decision is required before its records can form a shared publication. The reviewed delivery requires the stable identifier decision, the documented scope of print rights and the production acceptance specified below.

## Program from 2026-10-30

The operator set on 2026-10-30 that the bibliography reaches Stefan Zweig Digital as TEI and is rendered there in its design, and that Klawiter's interface is a curation tool. The work runs as six milestones across four places: this repository (export, validation, curation surface), the data repository of Stefan Zweig Digital (`SZD` on `master`, holding `data/Klawiter/SZDKLA.xml` and `local-test-build/`, merged from the earlier `gams-www-split` work tree `SZD-split` on 2026-12-23), the presentation repository of Stefan Zweig Digital (`gams-www`, the stylesheets) and the vault (project state, the Promptotyping case study and the DIA-XAI proposal as statement lists). M1 and M2 above keep their place; D1 to D4 lead to the delivery, C1 to the curation surface, and the human round of M2 precedes publication of the merged bibliography.

| Milestone | Status (2026-12-28) | Work | Verified by | Accepted by the operator |
|---|---|---|---|---|
| D1 Faithful export | completed (2026-12-18) | source text character for character, review states, passages, producers, print records out of `sourceDesc`, TEI conformance; invariants over all records instead of page 212 | invariant tests over all records, tei_all at a pinned release, profile schema; a fresh agent whose hand mutations must all fail | no acceptance needed; profile questions resolved |
| D2 Complete model | completed (2026-12-18) | one `biblStruct` per publication, author pages and work hubs as links to the work index and person index of Stefan Zweig Digital, all publication and contribution fields exported (`0` pending in `FIELDS`), two-agent-consensus `@ref` and `sameWorkAs` links with honest provenance | the same invariants extended, every field exported or a documented exclusion | Wiki-only delivery proceeds via parallel multi-agent audits (operator decision 2026-12-18; `E6` remains open without a fabricated human reading) |
| D3 Page of Stefan Zweig Digital, local | completed (2026-12-18); updated 2026-12-24 | `szd-klawiter.xsl`, the RDF branch for `o:szd.klawiter`, the navigation entry, the holding under `SZD/data/Klawiter/SZDKLA.xml`, frozen `SZDKLA.<page>.<n>` register (`data/provenance/szd-edition-ids.json`) | `pipeline/szd_preflight.py`, unmodified `SZD/scripts/check_data.py` (`0` findings), DE/EN HTML renders and `szd-TORDF.xsl` RDF projection | none locally; see D4 for the server checks |
| D4 Wiki-only ingest and read-back | file of 24 December in production since 2026-12-28, next file waiting for the operator | the operator's steps below, then the read-back by a session | [compare downloaded TEI and RDF](testing.md#szd-read-back), verify both language views and a publication link, test the full-text search | confirm the standalone bibliography first. Check cross-collection search separately, including untitled publications |
| C1 Curation surface prototype | deferred (2026-12-18) | local route `#review` with queue, checkability first, decisions per value, trial log (see One record desk) | Node tests, browser screenshots, an independent review against the reviewer tasks | the operator tries it on real records |
| P Production | deferred (2026-12-18) | after the human round of M2 and the merged-bibliography identifier scheme | the D1–D4 checks on the reviewed data | the operator instructs the production ingest |

The operator's steps of D4. The website release with the new `szd-TORDF.xsl`, the ingest of the delivery of 24 December and the renewal of its RDF were done on 2026-12-28 (`SZD/knowledge/plan.md`, Production ingest).

1. Release the website first. A session pushes `develop` of `gams-www`, merges it into `main` and pushes that, under the operator's go-ahead of 2026-12-28 for this release and with the VPN of the university. Without such a go-ahead the merge stays with the operator (`SZD/knowledge/governance.md`). The operator then runs the GAMS update. GAMS builds the search data during the ingest with the `szd-TORDF.xsl` it serves at that moment, and only the version of `1c99105` writes the entries without a publication. Afterwards `https://gams.uni-graz.at/szd/szd-TORDF.xsl` contains `KlawiterDescribes`.
2. Ingest the next file into `o:szd.klawiter`, but not before the rebuilt file replaces it ([Resume](#resume-after-the-pause-of-2026-12-29)). The present one lies as `10-klawiter-neu/SZDKLA.xml` in the ingest package `SZD-Ingest-2026-12-28` on the operator's desktop computer and as `data/Klawiter/SZDKLA.xml` in `SZD`. The log names 0 new objects and 1 refreshed object and must not contain `Error ingesting datastream`, because Cirilo counts an object as refreshed even when its RDF failed. That happened in the first ingest of 28 December. Afterwards `TEI_SOURCE` holds 7,106 publications and its hash is the one in [Status](status.md#delivery-to-stefan-zweig-digital).
3. Copy `SZD/gams/query/fulltext_search.sparql` into the datastream `QUERY` of `query:szd.fulltext`. Afterwards it contains `FROM <o:szd.klawiter>`.
4. A session then runs the [read-back](testing.md#szd-read-back), counts the entries without a publication in the RDF and looks at both language pages.
5. The search answers HTTP 500 because of a fault in GAMS, which only its operators can repair. Once it works, a search for "Amok" lists a group "Klawiter-Bibliographie". Publications without a title stay out of the hits, because the final filter of the query requires a title or a name.

Each milestone closes with a statement list for the Promptotyping case study and the DIA-XAI proposal, which the operator accepts or rejects; nothing enters the paper or the proposal text without that acceptance.

`pipeline/acceptance.py` verifies the delivery. It builds the export of every content page, checks it against the canonical data by recomputing what it expects, and writes its report to `docs/local/acceptance.json`. The operator decides in the chat, and the [journal](journal.md) records the answer. The table above holds the states of the milestones.

### Working mode

The operator stays in the loop at the points that only the operator can decide, and the coordinator settles the rest by its own research before asking:

- The coordinator decides and reports: code, tests, schema, export fixes and reversible technical choices, each with the principle it rests on.
- The coordinator finds out by research before asking: conventions of Stefan Zweig Digital and GAMS from both repositories and the vault, TEI from the Guidelines, the state of the data from the reports. Subagents run these in parallel, read-only, and their findings count only after a check against the files.
- The operator is asked, conceptually and with the context needed: domain readings (such as a series in a source entry or a numbering of print addresses), rights, identifiers, the place of Klawiter in the navigation of Stefan Zweig Digital, Cirilo and GAMS operations, which the operator knows from practice and which are asked early, pushes and publication, and every statement for the paper and the proposal.
- GAMS Staging is out of use since 2026-12-28. Everything is built and tested locally and ingested directly into production, and the operator looks at the result there.

## Tracks

The operator set on 2026-10-23 that the whole project advances together: the merged bibliography, the correctness of the published wiki data, the interface, the blog post, the DIA-XAI follow-up proposal and the vault knowledge, each tested, verified and reviewed critically before it counts, with milestones planned and reported. Each track has one owner and one plan.

| Track | Owner | Plan and milestones | Review before a milestone closes |
|---|---|---|---|
| Merged bibliography (print strand) | research coordinator | M1 and M2 above | independent agent review of method, code and document |
| Published wiki data | research coordinator | Wiki data true to their source passage; [Status](status.md) | full gate of CLAUDE.md, invariants over all records, fresh-context reviews of data fidelity, interface and tests after each fix batch |
| Interface | research coordinator | One record desk and the sitemap; [Card workbench](design.md#card-workbench); [Frontend architecture](frontend-architecture.md) | tests, record coverage test and read screenshots; a fresh-context review of the interface before a milestone closes |
| Blog post | research coordinator drafts, operator deploys | drafted outside the repository, claims checked against it | claim check against the artefacts; fresh-context review of the text |
| DIA-XAI proposal | sessions of the dia-xai repository, operator decides | kept in the dia-xai repository; since 2026-10-23 the operator's team draft "Grounds for Use" is the basis | reviews there; this repository supplies only evidenced review episodes |
| Vault knowledge | a session started in the vault | handoff list prepared by the coordinator; repository sessions read the vault, never write it | vault conventions and audit |

The coordinator reports to the operator as a short presentation per milestone reached and on request, with result, meaning, risks and the decisions needed.

## Open decisions and dependencies

- The operator's acceptances and decisions are listed in [Governance](governance.md), What the operator accepts. Before M2 the operator decides the unit of a group and the provenance model of claims (who asserts and by what means, apart from who decides), and the identifier scheme.
- Every change of a reading rule or a proposal comes before the first review decision of the human round.
- The shared claim schema follows the wiki data batch, because both touch the reconciliation layer.
- Determine remaining manifestation boundaries from the [data model](data.md#manifestation-and-impression) and the actual source descriptions. Use the [SZD discovery trials](specification.md#szd-discovery-trials) to compare concrete user routes before proposing a navigation decision. Broader role export, catalogue granularity for impressions, changes to SZDO and GAMS delivery acceptance each need their own evidence. The current variants are described in the [TEI profile](tei-profile.md#role-properties-and-their-evidence).

## Deviations

The order changes only under the operator principles of [Governance](governance.md) or on the operator's instruction, and the gates, the leak check and the rule that only a person or an exact rule confirms hold in any order. A changed assumption goes into the document that owns it, and the journal records the correction.
