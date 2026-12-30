---
title: Journal
aliases: [work diary, sessions]
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: active
language: en
tags: [journal]
created: 2026-03-29
updated: 2026-12-30
template:
  name: Journal template
  version: 0.7
  url: https://dhcraft.org/Promptotyping/templates/journal.md
---

# Journal

## Open

Results that still wait to be checked, integrated or rejected. Before using a point, check its source and its target, put durable content into the responsible document, record the transition in a new entry and remove the point. Accepted future work goes into [Plan](plan.md).

Next steps of the delivery to Stefan Zweig Digital ([Plan](plan.md#program-from-2026-10-30), D4):

- The file built from `8179f0c` waits for its ingest by the operator and the read-back after it ([Status](status.md#file-waiting-for-ingest)).
- A permalink with the short address ends at 404 in production. The correction `17ca4be` of `gams-www` is approved and merged locally (`5fa9c3e`), and waits for the push and a GAMS update.
- The next delivery is built and checked, and is held back until that comparison is done ([Status](status.md#next-delivery)). Before its ingest `szd-klawiter.xsl` has to show the author of a volume ([Plan](plan.md#after-the-rebuilt-file)).
- The search of Stefan Zweig Digital answers HTTP 500. Only the operators of GAMS can repair it, and until then no Klawiter hit can be seen.

Code and tests (proposals, agents, 2026-12-24 and 2026-12-28; requirements `R19`, `R20` and `R22`):

- `szd_preflight.py` compares no contributors, authors or languages over all publications.
- The mutation suite does not read the identifier register, and no check compares what an identifier denotes in two deliveries (`R22`).
- The mark `uncertain` of a credited name is lost in the TEI ([TEI profile](tei-profile.md#open)).
- `.github/baseline-metrics.json` differs by one or two from the quality report on some entry types.
- The sentence on the archive approval in `CLAUDE.md` of `SZD` and lines 29 and 70 of `CLAUDE.md` here are out of date. A change of these rules needs the word of the operator.
- The values the [second measurement](../snapshots/second-measurement-2026-12-28/report.md) found wrong or missing, listed there by kind, stand in all three files unless [Status](status.md#next-delivery) names them.
- `AUTHORITY_DECISION_NOTE` in `docs/js/pages.js` is fixed text, which `tests/static_pages.test.js` pins.
- `06_validate.py` reports a `languageCode` that is always 0.

Decisions of the operator:

- Adoption of `R18` to `R22` in [Specification](specification.md#szd-delivery-and-verification-requirements-proposals-agent-2026-12-24). R18 and R21 are built.
- The publications without a title ([title review](../data/corrections/README.md#missing-publication-titles)).
- Whether every further place of printing a page lists becomes a publication of its own or is shown below its publication, and whether Explore counts publications as the film does ([Plan](plan.md#after-the-rebuilt-file)).
- Whether the deferred print strand is taken up again. Until the concordance is improved, measured and reviewed, the project can state that the Wiki pages are kept and each value leads to its source. It cannot state that all sources are merged completely ([Merged bibliography](print-wiki-merge.md)). A first step would be the overview of what stands only in print, only in the Wiki or in both (proposal, agent, 2026-12-30).
- The pages that name a text and only refer to another page for it, among them the 84 a rule had removed for a few hours on 2026-12-28. They keep their record and identifier until then. Those whose whole text is a reference are marked in the TEI ([TEI profile](tei-profile.md#pages-that-only-refer), [report](../snapshots/second-measurement-2026-12-28/report.md#a-change-after-the-readings)).
- Whether the rule that confirms Wikidata links needs a precision measured on a human sample ([Governance](governance.md#operator-principles), 2026-12-29).
- Deferred extensions of the TEI model ([TEI profile](tei-profile.md#open)).
- The three proposed corrections of the removed AI correction pilot on pages 2521 and 4058 ([TEI profile](tei-profile.md#ai-correction-pilot)).
- The frozen pilot of case 529 in `data/schema/README.md`, and alignments of `klawiter:` with `szdo:`.

Doubts about reports of 2026-12-28 (agent review), to be settled in the reports:

- The [author-page report](../snapshots/author-page-rule-2026-12-28/report.md) draws from 891 pages without a publication and counts 911 pages that gained one. It does not say which pages the 891 leave out.

Deferred (outside the Wiki-only delivery of 2026-12-18):

- The edition-versus-printing cases of the concordance review need a domain decision ([Merged bibliography](print-wiki-merge.md#agent-review-of-the-concordance-29-november), local review under `data/print/derived/reviews/2026-11-29/`).
- The recommendation of 2026-10-24 for an identifier scheme of the merged bibliography waits for the operator ([Plan](plan.md#m2-merged-and-accepted), Identifiers). The Wiki-only delivery uses the frozen register `SZDKLA.<page>.<n>` (`data/provenance/szd-edition-ids.json`).
- Leftover of a parallel session of 2026-11-29: `pipeline/print_volumes/curation_amok.py`, `pipeline/print_volumes/test_curation_amok.py` and one added line in `pipeline/print_volumes/conftest.py`, secured unchanged in `e6cb3f4`. `.claude/launch.json` stays unversioned.
- Acceptance of the four destinations of the local RDF explorer ([Design](design.md#local-rdf-explorer)) and its unchecked accessibility.
- The proposed [route to version 1.0](plan.md#route-to-version-10-proposed-on-2026-11-29) for the merged track awaits acceptance.
- Drafts of the session of 2026-10-30 (`audit-pipeline/`, outside the repository) for the Promptotyping case study, the DIA-XAI proposal and the observation log await review ([Plan](plan.md#program-from-2026-10-30)).

## Entries

### 2026-12-29 One model for passages about other publications

- Trigger: the operator asked what the project had learned, and to correct the repository and its knowledge and to model it more generally.
- Found: the large errors of the project come from one question that was never asked on its own, namely which publication a passage describes. The answer was spread over about ten patterns in `pipeline/lib/publications.py` and `pipeline/lib/editions.py`, and each reader used some of them. A comparison over all pages showed what that had left. Thirteen publications named a translator, editor or contributor of another one, among them pages 279, 1740 and 2103. Four took the extent of another publication and four an edition statement.
- Decided (agent): the passages of a block about other publications are found once, by a list of labels, and get a role, a beginning and an end ([Data](data.md#passages-about-other-publications)). The first draft cut the block at the first such passage and lost edition statements and a translator standing behind a reference. A reference therefore ends, and the publication's own statement goes on.
- Corrected: the agent that wrote the rule compared the changed values with the Wiki text and let two errors pass. `tests/test_volume_statement.py` found the volume of a reprinted text on page 500. An LLM agent that knew neither the rule nor which version was newer then read the 23 changed publications against their pages. It confirmed 21 changes. It found that page 6493 had lost its editor, whom the old rule had read from the companion volume named below, because the title lacks a full stop. He is now read at his own place. On page 2103 it found both versions incomplete ([Plan](plan.md#after-the-rebuilt-file)). An unnumbered count without its slash is read (pages 2485, 3268 and 3503).
- Left as it was: the published format, the identifiers and the number of publications. The rules for contents lists, for pages without a publication header and for citations on author pages stay their own.
- Proposed to the operator: further printings shown below their publication, and an Explore that counts publications as the film does ([Plan](plan.md#after-the-rebuilt-file)).
- Changed: `pipeline/lib/passages.py`, `pipeline/lib/publications.py`, `pipeline/lib/editions.py`, the generated data, [Project](project.md#what-the-project-has-learned) and the documents on data, plan and testing.
- Evidence: `tests/test_passages.py`, [Status](status.md#next-delivery).

### 2026-12-29 Authors, numbers and pages of volumes for the next delivery

- Trigger: the operator asked all sessions to work on to their next milestone. The coordinating session passed the known gaps on as work for the next delivery, while the file from `8179f0c` waits for its ingest.
- Found: three LLM agents without knowledge of the rules compared 210 changed entries with the Wiki text. The heaviest fault was older than the new rules. Books carried the volume of a review, an excerpt or a condensed version printed elsewhere on the page, and the new rules had added number and pages of that foreign volume (among them pages 500, 4161, 4172, 4422 and 6713). On page 3718 the pages belonged to another volume than the columns, and on page 2103 to the source of an excerpt. The other added numbers, pages and persons agreed with the text, apart from doubts named in [Plan](plan.md#after-the-rebuilt-file).
- Decided: the author of a volume stands with the volume and not among the persons of the text, since the display, the citation export and the RDF would otherwise name this person as author of the text. A publication with a title of its own takes no volume from a later paragraph or from behind a reference. The delivery file stays in this repository until the comparison after the ingest.
- Decided by the operator (relayed): a reading by a person is no open task. The points that asked for one left the lists ([Governance](governance.md#operator-principles)).
- Corrected: page statements such as `Op. 9` and `509p. 4th` no longer count as pages, and lists of pages are read whole (page 2301). The volumes taken away from books were compared with the Wiki text by the agent that wrote the rule, and each belonged to another text.
- Changed: `pipeline/lib/volume_statement.py`, `pipeline/lib/publications.py`, `pipeline/lib/citations.py`, `pipeline/export_tei.py`, `pipeline/acceptance.py` (option `--szd`), `docs/js/detail.js`, `docs/js/export.js`, the generated data and the knowledge documents.
- Evidence: `tests/test_volume_statement.py`, `tests/citation_export.test.js`, [Status](status.md#next-delivery).

### 2026-12-29 Second reading and grounding of the documents

- Trigger: the operator asked again to curate and distil the knowledge base. The two kinds left out before were a reading by agents without the reasoning of the author and a check against sources outside the project.
- Found: two LLM agents compared the documents with code, data and Git and named 47 points, a third compared the TEI profile and the data and governance documents with published standards. Each point was checked in the files before it was taken over. Several documents described screens and checks that had changed since, among them the LLM-as-a-judge evaluation, which the public documentation page still named although it was removed on 2026-10-24.
- Corrected: these passages, the addresses of the templates (all answered 404), and the statement on Schema.org in [TEI profile](tei-profile.md). The colours of the producer signs moved to `docs/css/tokens.css`, because the card workbench loads only that file and drew the signs without them. The task states of the Specification for the workbench, the explorer and the reader were corrected where the code contradicted them.
- Distilled: the gaps the readings of samples had shown are sorted in the [plan](plan.md#after-the-rebuilt-file).
- Doubted (LLM agent, for the operator): whether the `respons` element that carries only `@ana="#not-reviewed"` fits TEI, which defines the element by a responsible person or body, and whether `biblScope[@unit='entry']` fits the number of a text in a volume, for which TEI also has `part`. Both are valid.
- Not changed: the TEI file and the data. No person has checked the corrections.
- Evidence: the tests of the reader, `test_citations.py`, `test_tei_export.py`, `test_tei_delivery.py` and the leak check pass.

Entries of 2026-12-25 and later stand singly, older ones are milestones. The full wording is in Git, for the entries condensed on 2026-12-25 as `knowledge/journal-archive.md` in commit `c8b4f73` (`git show c8b4f73:knowledge/journal-archive.md`), for those condensed on 2026-12-29 in the commit their entry names.

### 2026-12-29 Independent reading of the new values, documents curated and condensed

- Trigger: the operator asked to curate and distil the knowledge base (`/promptotyping curate and distill`).
- Found: two LLM agents that did not know the rules read 150 records drawn at random from those the last extension had changed. Their excerpts settled 49 of 50 towns, 38 of 60 volumes and 36 of 40 records with moved persons. The other 27 could not be judged from the excerpt shown and stay unchecked. The sheets and the readings were not kept in the repository. No town was wrong. One volume carried its author in the title (page 4101), and one list named collaborators as editors (page 2050). Seven persons were missing, most of them the authors of a volume. Outside the new values the agents named seven wrong ones and more than thirty gaps, most of them numbers.
- Changed: a number without a label and a Roman volume beside their date are read (pages 1706 and 3816), a cross-reference inside a bracket is no number of a text (page 2428), collaborators are contributors, a doubtful span of years stays whole (page 5466), and a page that names the original title before "See:" is marked as a reference (page 7260). A place and a year of such a page belong to its target (page 7404).
- Left open: the kinds of gaps in [Plan](plan.md#after-the-rebuilt-file).
- Corrected: a third agent without the reasoning of the author compared the documents with code and data. The status had credited agents with a reading only the author of the rules had made, and had called the link the operator assigned a Wikidata link. [Testing](testing.md#limits-of-what-is-asserted) now says that `acceptance.py` shares the reading functions with the exporter and so does not show that a reading is right.
- Condensed: the three entries on the values added on this day are joined below, the role pilot and the state of the export are shortened in the [TEI profile](tei-profile.md). The full wording stands in Git at commit `76bdf24`.
- Not done: grounding against external sources. No person has checked the values or the corrections.
- Evidence: `tests/test_volume_and_town.py`, `tests/test_stated_date.py`. Compared with the file from `f17be56`, no publication and no identifier is lost or new.

### 2026-12-29 Contributors, dates, volumes, numbers and towns read as the source states them

- Trigger: the operator asked to finish the data. Ten entries laid out for the operator had shown gaps on pages 2289, 2300, 5934, 5950 and 6158.
- Found: the gaps were of a few kinds and occurred on many pages. Editors, writers of forewords and series of pages without a publication layer were not read. A day or month before the year was lost, a number of a text in a volume was called an issue or dropped, a volume cited with its imprint or under a publication header was not read, a town was lost beside a body, a region or a date, and a page that only refers to another one looked like a printing.
- Changed: `record_credits`, `record_series`, `stated_date`, `numbering_units`, `cited_container`, `_volume_of_text`, `container_town` and `only_refers` in `pipeline/lib/publications.py`, `bracket_town`, `ISSUE_RE` and `PAGES_RE` in `pipeline/lib/citations.py`, the export, `pipeline/acceptance.py` and the shape of a date in `data/schema/szd-pilot-shapes.ttl` ([TEI profile](tei-profile.md#contributions-in-volumes-and-journals)). The pipeline ran without an LLM call.
- Corrected: a first rule called more than two hundred texts issues, because the heading of a part or a volume without a year stands before their number. The first form of the rule for volumes took their author, extent or editor into the title (pages 4108, 3708 and 2286). An export made before the pipeline had written the producers lost the mark of the ten places an LLM had filled.
- Read: an LLM agent without knowledge of the rule compared all 114 contributors and series with the Wiki text and found two faults, both corrected (pages 2177 and 3183). Another read 143 entries without the reasoning of the author, and the new dates and numbers agreed. No person has read them.
- Evidence: `tests/test_record_credits.py`, `tests/test_stated_date.py`, `tests/test_citations.py`, `tests/test_volume_and_town.py`. No publication, identifier or word of the Wiki text was lost or new in any of the three steps.

### 2026-12-29 Journal archive and an old stash removed

- Decided: the operator approved the deletion of `knowledge/journal-archive.md` and of the stash of 2026-11-29 (`860f562`), an unverified start whose three topics were built in another way on 2026-12-16.
- Changed: the references lead to the archive in Git (`c8b4f73`).

### 2026-12-29 Knowledge documents compared with code, data and Git

- Trigger: the operator asked for a curation (`/promptotyping curate`, against the project). An agent compared the documents with their sources, a second one without the reasoning of the first read the TEI profile and the status. No person has checked the corrections.
- Found: three documents named `gams-www` `041254c` as the source of the typed contributor nodes. That commit never reached `main`, the types in production come from `f400fea`. The schema register described an ontology version that 3.0.0 has replaced.
- Corrected: [TEI profile](tei-profile.md) on which pages put persons into `monogr/respStmt` and on the limits of reading the opening line, [status](status.md) and [plan](plan.md) on the three files of 24, 28 and 29 December, R19 and R21 in [Specification](specification.md), [Testing](testing.md), [Data](data.md), the index and `data/schema/README.md`.
- Evidence: `git merge-base --is-ancestor` for each named commit, `pipeline/export_tei.py`, `pipeline/lib/publications.py`, `szd-TORDF.xsl` on `main`. External sources were not consulted.

### 2026-12-29 Rebuilt file in production

- Trigger: The operator ran the GAMS update and ingested the file.
- Found: The TEI on GAMS equals the delivered file element by element, and the RDF has the triples and the 7,106 publications of the local build. The log reported `Error ingesting datastream'RDF'` for both ingests of the day. Behind it stands a 504 Gateway Time-out in the log of Cirilo. After the first ingest the RDF was missing, after the second it was complete.
- Changed: The [plan](plan.md#program-from-2026-10-30) no longer takes the message in the log as the test of an ingest, only the comparison with GAMS.
- Evidence: read-back by the coordinating session on 2026-12-29. A second session compared the TEI again and counted the publications in the RDF.

### 2026-12-29 Coordinates follow the decided place

- Trigger: A session that drew a map from the data found Garden City, NY in Singapore.
- Found: `docs/data/locations.json` kept the QID and the coordinates of the first automatic matcher where a later decision had corrected the QID. All 358 places whose decision names a QID were compared with the coordinates Wikidata states for it. Garden City, Mountain View, Vigo, Yanji, Beltershausen and Morsbach lay in another place, and Hvannasund and Laaber lay off although their QID is right. The other differences above 10 km are other centres of large cities, or small ones. The map of this website left the corrected places out and so showed none of them wrongly. A test demanded that places with the same matched QID lie together, which kept Yanji at Beijing.
- Changed: The coordinates belong to the decided QID, `coordinatesFrom` names it where it differs from the matched one, and the map now draws these places. `wikidataId` stays the matched QID, because Gate 2 keeps it as the refused candidate. `Bloemfontein, Kaapstad (Capetown)`, which stood in California, has the position of the other spelling. Its two places keep it off the map.
- Unchanged: the TEI file, which has no coordinates and whose links were right, and `docs/data/klawiter.json`.
- Evidence: `data/provenance/location-coordinates-wikidata.json`, `tests/test_wikidata_locations.py`, which failed on the earlier file, and the rebuilt manifests of Gate 1 and Gate 2.

### 2026-12-29 Journal condensed, entries of 2026-03-29 to 2026-12-29

- Trigger: The operator asked to curate and distil everything cleanly.
- Starting state: `9f5ee29f24d2de20aa36bc249171bcb7a0f56893`. This file at that commit holds the earlier wording of every entry changed here. The entries of 2026-12-24 on the session handoff, the distillation, the curation with a fresh review and the SHACL consolidation, and all later ones, are not in the archive, so their wording is in Git alone.
- Range: every entry. Those of 2026-12-25 and later were shortened, the older ones joined into milestones.
- Changed: Statements that hold and stood only here or in the archive went into [Governance](governance.md), [TEI profile](tei-profile.md), [Testing](testing.md), [Plan](plan.md), [Specification](specification.md), [Frontend architecture](frontend-architecture.md) and the three print documents.
- Corrected: Governance and three further documents still said that no link of the TEI except one is confirmed, which the link rule of the same day had overtaken. Frontend architecture gave every title equal to the query the first place in the search, while the code gives it to names only. Print volumes sent a reader to the `SZD` repository for the print files, which left it on 2026-12-17.
- Evidence: an LLM agent compared journal and archive with the documents entry by entry and checked the statements on code in `docs/js/app.js`, `pipeline/06_validate.py`, `pipeline/acceptance.py` and `pipeline/link_rule.py`.

### 2026-12-29 Delivery file rebuilt, with links to the registers and a rule for the Wikidata links

- Trigger: The operator ended the pause. Earlier instructions, relayed by the coordinating session, asked for a leaner TEI file whose persons, organisations and works lead to the registers of Stefan Zweig Digital, and for a decision of every Wikidata link that is certain.
- Decided: The export stays the full form that is checked, and the file for GAMS is derived from it ([TEI profile](tei-profile.md#export-and-delivery-file)). A text cited in a volume or journal is a contribution. A Wikidata link counts as confirmed by rule only when `pipeline/link_rule.py` finds no other reading, and every other link stays a proposal. Neither state claims a check by a person.
- Found: The link rule confirms 269 of the 357 linked spellings. An LLM agent read their list and a random sample of 100 contributions ([TEI profile](tei-profile.md#links-to-wikidata), [contributions](tei-profile.md#contributions-in-volumes-and-journals)).
- Corrected: Two sentences of the link rule were changed after its first results, which its docstring marks. The larger namesake no longer drops out by the number of publications, and Standard Chinese counts as Chinese. The check of the passages had reported three series titles because of an error of its own, and the check of the link producers had not read the links inside `standOff`.
- Not read by a person: the links to the registers, the Wikidata links and the contributions.
- Evidence: [Status](status.md#checks-of-the-file-in-production), `tests/test_link_rule.py`, `tests/test_tei_delivery.py`, `tests/test_cited_container.py`, `data/provenance/wikidata-link-evidence.json`. The answers of Wikidata are also kept as a local backup outside the repository.

### 2026-12-29 Knowledge documents curated against the project, work paused

- Trigger: The operator asked for a curation, and then had all work paused.
- Found: An independent LLM agent compared the documents with code and data, and its findings were checked in the files. The search data test of `SZD` would have failed on the next file, because it demanded a fixed number of entries. `gold_standard.py probe` returned an empty result for sealed pages. The limits of the measured shares, four gaps of the second measurement and the delivery after its measurement were not stated.
- Corrected: the named places in the documents and the report, the probe, and the test in `SZD` (`83e9f3e2`), which now counts from the file and fails when an entry is missing.
- Not done: a check against sources outside the project. The comments of `pipeline/lib/editions.py` and `pipeline/lib/producers.py` still name a document that is gone, for the reason in the [plan](plan.md#m1-ready-for-review).
- Evidence: commits `7684b96` and `b31e98b`.

### 2026-12-28 Errors of the closing measurement corrected and measured again

- Trigger: The operator asked for the known errors to be corrected and for the origin of the Wikidata links to be stated.
- Changed: Pages without a publication header take year, place and title from the first citation they open with, titles come from the text instead of a page label, and translators of reviewed books no longer stand on the review. The TEI names the producer of the authority links, and the operator's assignment on page 212 goes before the proposal of the agents ([TEI profile](tei-profile.md)).
- Found: 150 newly drawn pages, read by two LLM agents, show about 0.6 % wrong values and 2.4 % gaps ([report](../snapshots/second-measurement-2026-12-28/report.md)).
- Corrected: A new rule had taken the record from 84 pages that refer to another one, and with it identifiers that are in production. The comparison with the file in production showed it. The rule is withdrawn, and the export stops when a registered identifier is missing.
- Evidence: `tests/test_publication_readings.py`, `tests/test_tei_export.py`, checks `authority-link-producer` and `edition-id-register` in `pipeline/acceptance.py`.

### 2026-12-28 Acceptance view and finished pilots removed

- Trigger: The operator asked what is overbuilt and agreed to the removal.
- Decided: The acceptance view (`docs/acceptance/`) goes, because the operator decides in the chat. `pipeline/acceptance.py` keeps every check. The pilots for the editions of three pages, for roles, for AI corrections and for entry 212 go with their tests and shapes. The review journal of entry 212 holds no decision. Commit `926ee95` is the last with all of them.
- Kept: what the pilots established and their three open corrections ([Data](data.md#joint-provenance-case-for-entry-212), [TEI profile](tei-profile.md#ai-correction-pilot)), the two registers under `data/provenance/`, and case 529, which the RDF explorer reads.
- Corrected: An independent review of the removal found outdated statements and unused branches, and two shape checks that only a deleted test made. The latter now stand in `tests/test_szd_preflight.py`.
- Decided earlier, recorded here because the file of the view is gone. On 2026-10-30 the operator answered yes to E8 (pages classified otherwise export the publications their entry describes), E3 (an author page becomes a person with linked contributions), E1 (the local page builds on the branch `gams-www-split`) and E4 (the bibliography enters the search of Stefan Zweig Digital), and no to E2 (no menu entry of its own at the top level). On 2026-12-18 the operator answered yes to E5 (`tei_all` is the gate, although two productive files of Stefan Zweig Digital are invalid against it and GAMS may therefore check less strictly) and E7 (`SZDKLA.<page>.<n>` is frozen for the Wiki-only delivery, identifiers independent of the page wait for the print merge). E6 is open in the [plan](plan.md#decisions-that-stay-with-the-operator).
- Evidence: `926ee95` and `tests/test_szd_preflight.py`.

### 2026-12-28 Doubled tests, texts and one workflow removed

- Trigger: The operator asked what is overbuilt or redundant and to remove it.
- Found: Two test modules were skipped without the stage rows even under `--require-test-inputs`. Six tests asserted what stricter ones assert as well, three bounds of `.github/baseline-metrics.json` had no other reader, and `validate-patch.yml` repeated a part of `tests.yml`. Several documents repeated the list of checks, the requirements R18 to R22 and the list of snapshots.
- Changed: The doubled passages are links to the one place that keeps them. The milestone table of 24 October left the plan, and its commits stand in the archive.
- Evidence: A review by an LLM agent without the reasoning of the author found for each removed test the one that covers it, and corrected five references. Shared fixtures in `tests/conftest.py`.

### 2026-12-28 Knowledge curated and distilled after the closing measurement

- Trigger: The operator's instruction to curate and distil, so that the measured file can be delivered and the measurement repeated without this session.
- Found: The plan let the operator ingest before the website release, although GAMS builds the search data with the stylesheet it serves at that moment. The overall error rate hid that edition statements are far less reliable than the other fields. A review by an LLM agent without the reasoning of the author found that a new draw would have used pages of the first sample again, that the preflight numbered identifiers by position, that `rates` dropped an unknown verdict without a word, and that the documented order of the delivery commands could not be completed.
- Corrected: `used_pages` and `rates` in `pipeline/gold_standard.py` with a test each, and `pipeline/szd_preflight.py`, which now reads the identifier register.
- Evidence: counts recomputed from `rates.json`. The preflight passed against fresh clones, and `SZD/local-test-build/test/tordf-klawiter.smoke.mjs` fails when one entry is removed.

### 2026-12-28 Closing measurement on the sealed pages

- Trigger: The last kinds of gaps were known, and the sealed sample could be used once.
- Found: After the remaining readings of credits, extents, imprints and later editions were corrected, about 4 % of the values the source gives are missing, against 8 % before, and about 1 % of the recorded values are wrong, as before. The comparison showed 780 of 786 errors put in on purpose ([report](../snapshots/closing-measurement-2026-12-28/report.md)).
- Decided: The measured export is delivered unchanged, so that the figures describe the published file. The errors found stay in it and are listed. The second measurement of the same day replaced this file before it was ingested.
- Evidence: 150 pages read twice without sight of the export, `adjudication.json`, `rates.json`. Two raised counts of German entries with a translator lay on sealed pages and were frozen without looking at them.

### 2026-12-28 Knowledge curated against the project and by a fresh review

- Trigger: The operator's instruction to curate. The main agent compared the documents with data and code, and an LLM agent reviewed them without the reasoning of the authors.
- Found: Status, plan and open points described the delivery before the release and ingest of 2026-12-28, with staging still as the route. The authors of the author pages counted as missing in the RDF, although they are there. The rule that agent decisions publish nothing contradicted the decision of 2026-12-18. The closing measurement could not run with the program of that moment. The authority links in the TEI named rules as producer, although agents had proposed them.
- Corrected: these statements in every document that repeats them, and the default path of three scripts, which read the retired worktree `SZD-split`.
- Evidence: Title, year, place, publisher and extent of all 5,054 delivered identifiers were compared with the next file. No identifier is missing, no year changed, and every larger change of a title completes a shortened one, so no identifier moved to another publication.

### 2026-12-28 Readings corrected and the export prepared for delivery

- Trigger: The operator's consent to correct the named errors one kind at a time, and the instruction to bring the new state to Stefan Zweig Digital.
- Changed: Publisher and place come from the publication's own imprint, and full titles, further edition statements, lists of people, the place of a periodical and the extent are read as the source writes them. `export_tei.py` names the LLM agents as producer of the links to the work index. No identifier changed.
- Not checked by a person: any of the readings.
- Evidence: the [report](../snapshots/publication-readings-2026-12-28/report.md), which names each kind of correction and compares the export with the same two readings.

### 2026-12-28 Publications on the pages of secondary literature

- Trigger: The operator's consent to correct one kind of error at a time, to measure each correction and to begin with the secondary literature by author. It covers the extension of the frozen identifier register that was deferred on 2026-12-24.
- Changed: `pipeline/lib/citations.py` reads plain citations on author pages, and each becomes a publication. `pipeline/export_tei.py --register-new-ids` appends identifiers for new publications and never changes an assigned one.
- Evidence: the [report](../snapshots/author-page-rule-2026-12-28/report.md) with the shares on 100 pages the rule was not written with. Nothing outside the author pages changed.

### 2026-12-28 First measurement against independent readings

- Trigger: The operator asked for a hard gold standard and agreed that LLM agents read a sample.
- Decided: Samples and rules are committed before any page is read (`7cae3ad`), and a sealed part stays unread until the corrections are finished.
- Found: Few recorded values are wrong. The largest gap is the secondary literature sorted by author, whose pages mostly had no publication record. No person has checked a reading, so the result is a proposal.
- Evidence: the [report](../snapshots/gold-standard-2026-12-28/report.md) with readings and settled cases beside it, `pipeline/gold_standard.py`.

### 2026-12-25 Journal condensed, entries of 2026-03-29 to 2026-12-24

- Starting state: `1687a9cd8c9c6085ab2c8b3c7d1a94b46d5d0c2b`.
- Range: every entry older than the five most recent ones, from Sessions 1 to 9 of 2026-03-29 to the knowledge curation of 2026-12-24.
- Changed: The unchanged wording of 90 entries went to `knowledge/journal-archive.md` (in Git, `c8b4f73`), oldest first. Links to the dissolved `knowledge/handoff.md` lead to [Open](journal.md#open), which took over the inbox on 2026-11-14.
- Evidence: A script compared the archive with the starting state entry by entry.

### 2026-12-25 Epics and user stories over the research tasks

- Trigger: The operator's instruction that every project specification holds epics and user stories.
- Changed: [Specification](specification.md#epics-and-user-stories) groups T1 to T20 under six research questions with their status and what the code does today. R18 to R20 are plain requirements instead of stories.
- Decided: An operator decision on a task counts as scope and no longer as adoption by researchers. No researcher has adopted a story.
- Corrected: The task sections T8 and T19 reported the first-match label and the page check tool as missing, although `docs/js/detail.js` and `pipeline/print_volumes/viewer/page.js` hold them.
- Evidence: reading of code and knowledge, without a test or a browser run.

### 2026-12-16–2026-12-24 Wiki-only delivery to Stefan Zweig Digital

- Trigger: On 2026-12-16 the operator decisions of 2026-11-29 and the findings of the data reviews were carried out. On 2026-12-18 the operator decided to deliver the wiki alone, without a human verification round. On 2026-12-24 the operator asked to remove contradictions, guard uncaptured source text, measure again blindly and deliver a file from a fresh clone, and afterwards to consolidate the schemas and curate the knowledge.
- Decided:
  - 2026-12-18: Agent audits replace the human round for this delivery. Links on which two agents agree enter the TEI as proposals with honest provenance, and the identifiers `SZDKLA.<page>.<n>` are frozen in `data/provenance/szd-edition-ids.json` ([Governance](governance.md#operator-principles)). E5 and E7 were answered, E6 stayed open.
  - 2026-12-24: Extensions of the TEI model wait for the operator (Open).
- Found:
  - 2026-12-19: The operator confirmed the direct ingest, and both language views responded, but the production RDF yielded no triples. The passage for `SZDKLA.4376.1` names the volume *Schack, Amok och andra noveller*, which the TEI lacked. A page heading alone is not enough evidence for a correction, and no agent reading was recorded as a human decision.
  - 2026-12-23: The public RDF equals the output of the older `szd-TORDF.xsl` (`gams-www` `bb9c6ee`, without a Klawiter template). It was most likely generated before the new stylesheet was in place. A cached copy would explain it as well, and the public side cannot separate the two. The query `query:szd.fulltext` also lacked the line `FROM <o:szd.klawiter>`, so new RDF alone would not have made the bibliography searchable.
  - 2026-12-24: Of the 133 publications without an imprint, 124 give none in the source. Three typing errors or folio counts (`2989.3`, `3178.1`, `3312.1`) and six reversed page ranges come from the source.
  - 2026-12-24: Two independent agents read 50 fresh publications blind and found 2.33 % wrong and 5.33 % wrong or missing across six core fields ([agent audit](../snapshots/data-review-2026-12-24/agent-audit.md)).
  - 2026-12-24: A fresh review found that `gams-www` `041254c` is required and not optional for the read-back, that the stylesheet dropped the authors of author pages, and that two test files skipped silently under `--require-test-inputs`.
- Corrected:
  - 2026-12-19: The parser stops at review and excerpt headings when it looks for hosts and extents, because a list after the main description can refer to another volume. This removed 18 unrelated hosts and six extents. Page 3353 has seven unnumbered pages instead of the 63 of the book with the excerpt.
  - 2026-12-23: The entry of 2026-12-19 had called the time of the served stylesheet unknown, while its `Last-Modified` header gives it.
  - 2026-12-24: Six fields the audit counted as missing already stood in the TEI, which lowers its rates to 1.67 % wrong and 3.33 % wrong or missing. `tests/test_szd_pilot.py` had failed because its fixture used an untyped contributor.
- Not carried out: the leak check of `p14_gate.py` on the machine without print data, and a fetch of `gams-www` from its server, replaced by the served stylesheets.
- Evidence: `3db6252`, `5bd3885`, `97c65a0`, `0f6be53`, `44d100b`, `4854c75`, `714b0d8`, `949eea4`, `30edab9`, `f502438`, `0f45f79`. In `SZD` `ab451ca5`, `21da2dd`, `0c791927`, `2d36f52b`, `cdd600e2`, `65befa5f`, `5213f05a` and `55693518`, in `gams-www` `bb9c6ee`, `e2b13a5` and `041254c`, in `ZIMLAB/szd` `2d95106`. Files by sha256: `0f1ea485a0b0998b686efe2873c115e7b824f99062d5257d1376ddd799f68954` (18 December), `bffc6b779d83f537e4e837c5813cbb08fe99436c5bfbddb350c069ac3223798a` (first build of 24 December), `8f8b95f63ed933576ccaad0b837af5fba417fa524066a06638b2470e78540d0e` (final). The check tables are in Git (`status.md` before 2026-12-28).

### 2026-12-23 Search of the published reader

- Trigger: An evaluation of the published page. A search for "Rilke" listed "Relgis, Eugen" first, and "Zettl" returned records without the word. The button "Export 171 as BibTeX" wrote 379 citations.
- Found: The FlexSearch charset `latin:advanced`, in use since `e520700`, folds consonants beside diacritics. The export followed its documented rule of one citation per publication, so the label was wrong and the content was not.
- Decided: One index of the words of the holding, which compares the typed word with all spellings of a letter. FlexSearch is removed, and its rank formula stays. The page of a name in the form "Surname, Forename" comes first when the query is that name, otherwise its sub-pages ([Frontend](frontend-architecture.md#research-views)). "Stephan" and "Tolstoy" therefore no longer find "Stefan" and "Tolstoj".
- Rejected: the charset `latin:simple`, because "Mueller" no longer found "Müller" and it leaves ß, œ, æ, ø, ł, đ and ı as they are. A second index of written-out forms, because it could not be ranked together with the first. The first place for every title equal to the query, because "Amok" then listed nine translations before the German edition.
- Evidence: `e520700` for the replaced charset. The cases in `tests/search_logic.test.js` fail on the previous code.

### 2026-11-29 Local RDF explorer and dashboard

- Trigger: The operator asked for interactive views of the whole stock, reviewed five pages, and asked for one dashboard without scrolling, a real zoom into the collections and far less text. His judgements stand in his words in [Design](design.md#operator-feedback).
- Decided: The explorer is for Distant Reading. Comparison, correction and export of single records belong to the Rescue Tool. The pages were merged into four destinations on the operator's decision. The further views were built by delegated agents, and the operator accepts the pages one at a time. The interface plan was not presented before the build, on the operator's instruction to build and let him choose.
- Found: One component holds about half of all print objects with a proposal and spans several hundred Wiki pages. Most field values that do not reach the TEI stand on pages that give no publication there. The page with the most publications has no print proposal.
- Corrected: Clean pairs are most groups but only about a fifth of the proposed print objects. The brief had expected most print objects to be clean pairs.
- Not carried out: an independent reader of the merged explorer, touch pinch on a device, 200 percent zoom, contrast and a screen reader.
- Evidence: `29deb52`, `1ebe9f8`, `56b5903`, `371914b`. Smoke, data and density tests passed on one rebuilt server.

<a id="2026-12-12-selection-by-bibliographic-relation"></a>

### 2026-11-28–2026-12-12 Data reviews, comparison of wiki and print, worked examples

- Trigger: The operator asked whether all data are captured correctly and commissioned critical reviews, a source review of the remaining semantic deviations, an image pilot, and aggregates as CSV and PDF.
- Found:
  - Four agent reviews with their own seeded samples. The Wiki is complete, and about one field judgement in twenty is wrong in the sample, with causes in the extent reader, the header grammar and the binding of place and translator. The exports are complete and faithful to each other, while the flat JSON-LD left LLM values unmarked. The findings on print and concordance stand in [Print pipeline](print-pipeline.md#agent-review-of-29-november) and [Merged bibliography](print-wiki-merge.md#agent-review-of-the-concordance-29-november).
  - Merge experiment. The strict blocking rule still joins different titles. Of 5,839 proposed identity pairs, transitive closure forms one component of 2,561 members. The Amok case shows how, since one print object would join Wiki editions of 1950 and 1956.
  - The [blind identity review](print-wiki-merge.md#blind-agent-pilot-for-publication-identity) found counterparts without a candidate, among them the Shanghai reprint of 1954 (Addendum II PDF p. 527, Wiki publication 1206-1954-a).
  - Blind image comparison. Two LLMs (GPT-6.1 Terra, GPT-6.2 Sol) agreed on 260 of the 265 clear starts each marked, and matched 252 and 256 of the 261 parser starts ([Print pipeline](print-pipeline.md#known-reading-gaps)).
  - Worked examples. [Wiki record 152](https://chpollin.github.io/klawiter-rescue/#entry=152) shows that a page link identifies no edition. The [pages 3036 and 3678](data.md#selecting-printed-translations-by-work-and-page) tell a translation from a film adaptation, and [entry 6769](data.md#interview-and-commentary-in-entry-6769) a newspaper citation from the later edition.
- Decided: The operator widened the header grammar and made Zweig the author of the historical studies ([Governance](governance.md#operator-principles)). Parser and matching changes use development examples of their own, and no comparison confirms anything.
- Corrected: the author rule and the extent statement in [Data](data.md#flat-compatibility-model). The literal spelling of one imprint supersedes the earlier oracle, which came from another revision.
- Not carried out: The implementation agent was stopped at the operator's request, so no unverified change was committed. The changes followed on 2026-12-16.
- Evidence: claim `30ae5bd47d418e37` (containment), [Wiki semantic source review](../snapshots/semantic-source-review-2026-11-28.md), [Wiki review](../snapshots/data-review-2026-11-29/wiki.md), [Exports review](../snapshots/data-review-2026-11-29/exports.md) and the local print reports.

### 2026-11-28–2026-11-29 Joint curation case and the Stefan Zweig Digital pilot

- Trigger: The operator commissioned one local workspace for the wiki and the three print volumes, with field decisions, source reconciliation and TEI for Stefan Zweig Digital ([Plan](plan.md#unified-curation-and-reviewed-delivery)).
- Found: The operator judged the separate comparison page for entry 212 unsuitable as an editorial workspace, and its journal has no saved decision.
- Decided: The operator chose a separate graph with LRM and Dublin Core terms for reuse beside the search graph of GAMS, and approved an edition-ID register and a Wiki-only pilot for the pages 212, 54 and 5746. The unresolved print notation stayed literal, and no review event was invented. The 1910 impression of entry 11 stays a scoped reading. The operator's authority link for page 212 was recorded.
- Corrected: An unprefixed calendar date no longer enters the sequence of print addresses. The false entry E 5 of the main volume disappeared, references to it remain open, and AA2 15 became an entry of its own. The changed text of the unanswered blind prompt AA2 14 is recorded in the local rehash list. The dissertation on page 4133 became a publication linked to the author page. A credit binds to its publication also when the translation statement names an intermediary edition first.
- Evidence: the companion change `75e418c` in the presentation repository and the regression tests of the publication, print rule and TEI suites. The pilots are in Git up to `926ee95`.

### 2026-10-28–2026-11-16 Knowledge base under the Promptotyping convention

- Trigger: The operator had the knowledge base unified along the templates and prepared as a case study. The line was to fix substance completely, to touch form only where outside readers need it, and to keep every entry, review and dated finding as evidence. Requests for a standing notice (2026-11-10), for the end of `knowledge/handoff.md` (2026-11-14) and an outside reading of the folder (2026-11-16) followed.
- Decided:
  - 2026-10-28: The status values `maintained`, `historical` and `implementation-record` stay as a registered deviation, and [Status](status.md) stays a document of its own, because README, case study and article cite it ([Governance](governance.md#status-vocabulary)). The print documents keep their names and two code comments their old reference until the next freeze, because both enter hashes of committed evidence ([Plan](plan.md#m1-ready-for-review)). `data/output/audits/final-independent-verification.json` keeps its absolute paths as the hand-written record of an external audit.
  - 2026-10-29: Where Governance and `CLAUDE.md` disagreed on volatile figures, `CLAUDE.md` holds, because 3c1bf45 is the later commit.
  - 2026-10-30: The paused AI operator does not return. One session works on the repository and delegates to subagents.
  - 2026-11-10: The start page and the README say in plain text that the publication is an experiment, what it is and is not, and where feedback belongs.
  - 2026-11-14: The journal opens with what is open.
  - 2026-11-16: Three lessons moved from incidents into [Project](project.md#what-the-project-has-learned), because two sibling projects had drawn the same core lesson without any folder naming the others.
- Found: No committed version of the reconciliation scripts ever carried an e-mail address in the Wikidata User-Agent, so the request of Session 39 was a one-off outside the code.
- Corrected: The pointer to the wording before the compaction of 2026-10-24 (`d7b0bd1`) names its direct parent `47c6a97`. The journal is identical there and at `226c21a`.
- Evidence: `2a9dbaa` (state before the unification, cited by the article), `e854f24`, `a21859c`, `820ef32`, `59ea67a`, `c8e36e9`, `3c1bf45`, `d7b0bd1`, `47c6a97`, `226c21a`, `c63ad3d`, `64cbaea`, `28e9962`, `cb13e6c`, `53b9397`, `8a01287`, `be9a72d`, `4bbc9fe`.

### 2026-10-25–2026-10-30 Record desk and TEI delivery

- Trigger: The second increment of the record desk, a guided review of the card of page 212 and of the start page by the operator, and the operator's decision, as the side of Stefan Zweig Digital, that the bibliography is delivered as TEI with a RELAX NG schema instead of an ODD.
- Found:
  - Record desk: The operator called the card "too text-heavy" and asked for signs instead of words. The start page said that every extracted value is bound to its passage, while 33,604 wiki values had no located passage against 45,267 that did.
  - First export (`ebe5ae3`): An independent review and an audit over all 4,758 pages found it valid and unfaithful. `ET.indent` changed the source text on 2,200 pages, 1,479 places lost their review state, 446 pages with several publications became one `biblStruct`, and 1,714 other pages became monographs. Of 28 deliberately wrong documents the profile schema rejected none, and 16 also passed all five tests. The RDF stylesheet of Stefan Zweig Digital had no branch for the object.
  - First acceptance view: The operator judged it a check report nobody would read, with too much information and no answer to what he must decide.
- Decided:
  - 2026-10-25: The operator had all work merged on main and pushed. The rule that pushes of `docs/` wait for acceptance is retired.
  - 2026-10-30: The producer of a value is a sign per kind of evidence with a legend per card ([Design](design.md#state-and-producer-marks)). TEI is a projection of the canonical data and is never curated ([TEI profile](tei-profile.md)).
  - 2026-10-30, after the audit: Faults are fixed at their shared functions and not per page, and the export stays a sample until its checks hold over all records. Source entries stand in `standOff`, so that the first title of the header is the object's. Every field is declared exported, pending or excluded with a reason, and an undeclared field fails the report.
- Rejected: the first TEI sketch of the coordinator, which misused `relatedItem` for source entries, asserted a proposed identity as structure and pointed `@resp` and `@source` at nothing.
- Corrected: The rewritten export keeps every source text character for character. The checks share no code path with the exporter for what they expect, after a shared default that read an unknown producer as a rule was removed from both.
- Evidence: `03bb9de`, `cb13e6c`, `a62b778`, `820ef32`, `e6bef6f`, `35f9574`, `ebe5ae3`, `eff4380`, `13873e9`, `4f91759` with `snapshots/test-state-2026-10-30.md`. The review and audit reports are not versioned.

### 2026-10-23–2026-10-24 Wiki data true to their source passage

- Trigger: Seven fresh-context reviews of data, interface, tests and drafts on 2026-10-23, and an audit of the data reach on 2026-10-24 (workflow run wf_236f71c6-273), whose findings were measured again at `8f86822`.
- Found:
  - Published wiki values mostly occur in their source, but on pages without edition headers they were often taken from the wrong passage (prose, glosses, translation sections). Five classes ran through the whole corpus, namely original titles, truncated translation lists, lost languages, an unresolved SQL escape, and the label `confirmed` on decisions made only by LLM agents. All eight earlier defects had passed the unit tests, and the confirmed editions rested on an agent reconciliation.
  - The zero coverage gaps of the card (`fffcb29`) rested on hidden markers the test counted.
  - A value the binding rule emptied read as a gap in the source. Redirects without a target left no trace, and the edition graph read a place as the publisher in two cases.
- Decided:
  - Every decision of an LLM agent is a proposal, so no link is published and no edition or claim is confirmed until a person or an exact rule decides. Flat values no rule binds are gaps, and translations are one statement per printing ([Data](data.md#statement-states)).
  - The operator decided that development stays local, that the redirect of the public address and the release tag leave the planning, and that one record desk replaces the wiki catalogue ([Governance](governance.md#operator-principles)).
  - The Redirect fixer's revisions do not date a page, because they are maintenance. Unresolved redirects are a report and no claim, because an absent target offers no competing interpretations. Page 3757 left the multi-edition corpus as a consequence of the ratified rule.
- Rejected: dating truncated histories from the patrol log, because it would be a second rule over another table.
- Corrected: Sofija had lost its decision with the fixture, and Tyresö was decided while the knowledge said otherwise. The coverage test counts only what a reader sees. The sentence in [Status](status.md) that no key lost its resolution held for the map change it described and did not cover the redirects missing from the frontend map, whose root cause was fixed on 2026-10-24.
- Changed: [Specification](specification.md) and [Design](design.md) entered the knowledge folder as drafts until the operator adopts the tasks.
- Evidence: `a4dbd63`, `3ee082a`, `51afa41`, `86670c8`, `e629538`, `a439e7e`, `0eb0f4c`, `be41766`, `7da1b99`, `71a0fe0`, `5db70c1`, `fffcb29`, `4f0f6bc`, `73cd855`, `dfe7549`, `217acef`, `8f86822`, `3efaa7a`, `64cbaea`, `e543942`, `2da2ebf`.

### 2026-10-23–2026-10-24 Print strand and the plan of the merged bibliography

- Trigger: The operator had the three print volumes surveyed. Rounds with agents and independent reviews led from the first probes to structured objects, a review layer and a measurement design.
- Found:
  - The hash check caught that [Print volumes](print-volumes.md) had swapped the hash prefixes of the two addenda. Five regular expressions held a backspace byte instead of a word boundary, introduced by shell editing.
  - A skeptical review of the probes found running heads read as entries, letter-suffixed insertions counted as duplicates, two checks that could not fail and an invalid publication count.
  - The first validator of the print objects could not fail on a verbatim value from the wrong passage. The fourth and the fifth review each found about twenty further classes of wrong values, and about a quarter of the sampled objects carried one in both rounds. The classes still open stand in [Plan](plan.md#taken-over-from-the-journal).
  - The former projection of the concordance had dropped the claim states, called every candidate a match and added matches without a claim.
  - The decision rule of `p13_review.py` would have confirmed any class without an observed error.
  - Two held-out objects of Addendum II lost an inherited imprint and could not be inspected, so the human round sees them.
- Decided:
  - Survey and probes: Parsing starts from coordinates (`pdfplumber`), with Docling at most for a reading view. Resolving references checks the numbering and not the boundaries. The benchmark pages are no longer held out once rules are tuned on their errors. A cited address is a work or containment edge and never an identity.
  - Plan: The target is called the merged Klawiter bibliography, because the result is no edition. Human confirmation is the limit of throughput, so automatic confirmation needs rule classes with measured precision. The operator is project lead and not a data annotator, and subject checks go to a person with domain expertise.
  - Operator: A test fixture confirms nothing, checks are assigned by kind of task, and print rights may wait until delivery. Principles replace single questions, and an interface people like working in replaces a budget of review hours ([Governance](governance.md#operator-principles)). Schema validity is no correctness, so the verification belongs in the interface.
  - Under the operator's delegation, revisable: The goal of [Merged bibliography](print-wiki-merge.md#goal) is the criterion of done. Print addresses and evidenced claims join the production run later as a frozen file without print text. The fields keep no blind phase, because a blind field sheet would add work for the reviewers without the operator asking for it.
  - A value with a substitute-font defect stays verbatim, because no value stands without its passage. The bibliography of 1965 is an alias of print records.
- Rejected:
  - The operator rejected the first viewer as unfit for the review ([Specification](specification.md#card-workbench-requirements)) and the view of index entries (one printed line as a tall field table, no review possible). A Questions view was withdrawn the same day, because questions for the operator come in the chat and the interface lets the data speak.
  - A separate review tool, several readings and three claim classes as separate types left the plan. The uncalibrated live LLM judge was removed.
  - The share of citation forms as a measure of publications per entry was withdrawn, because it miscounts.
- Corrected: The hashes and the regular expressions. Commit `7994ccb` fixes five confirmed pipeline defects with regression tests and removes the twenty place decisions of the fixture. A class now confirms only with a minimum of judged objects and values and an exact binomial test.
- Not decided: The operator sketched an adjudication board with source cards (wiki and print) on the left, claim cards linked to their sources in the middle and the curated, authority-linked entry on the right, replayable step by step. It maps onto step 9 of [Merged bibliography](print-wiki-merge.md#steps). The operator called the card board the right direction. The live LLM trial waits for the operator's consent.
- Evidence: `894441a`, `dd9b3e6`, `80a037b`, `5faa01e`, `8177418`, `45ee5ad`, `fb1fd93`, `64c9832`, `9ff6d1b`, `f48918e`, `8dfcea1`, `9822cf3`, `e00dcda`, `7994ccb`, `5e31143`, `0a50354`, `13f8fdf`, `52a408f`, `34c9cb9`, `5f5e0d3`, `3f8c60a`, `e9dde72`, `f7518ef`, `84777eb`, `a91b9dd`, `7129330`, `865c367`, `04c114e`, `226c21a`, `2d11759`, `7147b94`, `c63ad3d`, `c4ebddf`, `8f86822`, `37c0fb5`, `7cf307a`, `601b0a9`, `fa45537`, `2a1591b`, `90aa342`, `1489d95`, `16e56de`, `3b337ad`, `4db72b4`, `5f22dd3`.

### 2026-10-21 Hosted wiki shut down

- Found: The hosted copy of the MediaWiki (Cloud Run service `klawiter-wiki`, Google Cloud project `klawiter-szd`) ran on PHP 8.1, which no longer receives security updates. The wiki was not edited after the 2021 dump in `data/raw/`, so the dump remains the complete source.
- Decided: No PHP or MediaWiki upgrade, and the static interface replaces the wiki. The project was shut down in agreement with the project partner at the Literaturarchiv Salzburg. Google deletes it for good after 2026-11-20. The redirect of `klawiter.stefanzweig.digital` left the planning on 2026-10-24.
- Evidence: `538ec08`.

<a id="2026-09-05--sessions-30-to-34-completion-review-complete-source-fixtures-blind-reviews-source-repairs"></a>

### 2026-09-05–2026-09-28 Sessions 30 to 42: Source repairs, publication layer and release review

- Trigger: A completion review, complete source fixtures with two blind source reviews, a repair round and a release review. The operator delegated open questions twice. The answers are recorded as "decided by the main instance after delegation by the operator on 2026-09-22, revisable" and the domain decisions as "decided by the main instance after delegation by the operator on 2026-09-23, revisable".
- Found: Thirty-four values kept one damaged letter, because the byte was lost before the cache was frozen (gaps by rule since 2026-10-24). One Wikidata request of Session 39 sent the operator's e-mail address in its User-Agent header, outside the code.
- Decided:
  - Tests: Known failures stay visible and may not be replaced by new errors under an unchanged count. Expectations are repaired only against reviewed source context, never by copying extractor output. A failing assertion does not establish an error of the data, because some mismatches reflect competing policies for a single value.
  - Publication layer: It reaches only the frontend record, and the work/edition graph stays canonical for pages with several editions, because the layer in the canonical RDF needs an extension of the vocabulary. A credit is read only where its label names a role, and a name variant stays unresolved. The imprint spelling on page 6342 stays that of the source, because correcting it would be a silent change of identity.
  - Delegated on 2026-09-22: The worksheet cases 1 to 4 are accepted in the display of that day, the author of a citation follows the role in the source, and titles recorded as deleted in the wiki are outside version 1.0. The graphic novel on page 4916 was read as an adaptation (a proposal again since 2026-10-24).
  - Delegated on 2026-09-23: The edition departs from `page_latest` only where the Redirect fixer demonstrably overwrote a content page. Editing per publication stays outside 1.0.
  - Operator: The dump stays public in the Git history, permission to publish under CC BY 4.0 exists, the Literaturarchiv Salzburg is the publishing institution, the title is "Stefan Zweig Bibliography", and the publication is not called a digital edition. The operator withdrew worksheet case 5, the partner acceptance and the Zenodo deposit, which an earlier decision had made conditions of version 1.0.
  - Places and pages: A place with a question mark receives no identity, and St. Petersburg and Hyderabad stay open, because deciding them needs evidence from outside the source ([Data](data.md#reconciliation)). An author page keeps its page title. Page 1875 keeps its six volumes in one publication, because splitting them would change ratified editions and needs a new field contract.
- Evidence: `d345ee6`, `b1e451f`, `5e842bb`, `9ba0815`, `0a8f0ae`, `bc5e8af3`, `7f458ff`, `0b6dba5`, [Fixture review](../snapshots/test-fixture-review-2026-09-05.md), [Technical remediation](../snapshots/technical-remediation-2026-09-05.md).

### 2026-03-29–2026-08-27 Sessions 1 to 29: Pipeline, tests, editing layer and work/edition model

- Trigger: The repository was founded on 2026-03-29. Rounds on data quality, editing, the edition model and the release candidate followed.
- Found:
  - Two agents verified that the pipeline processes every main-namespace page. Page 2979 lost its text at the source three minutes after its creation.
  - `06_validate.py` and `verify.py` had silently processed no entries. A comparison with ten pages of the live wiki found about a quarter of the compared fields wrong.
  - Extraction by regular expressions reached its limit, because a page with several editions was treated as one flat entry. Much of the publisher gap is structural, since poems in anthologies and journal articles have no publisher of their own.
  - Six missing container terms had let SHACL check an almost empty edition graph.
- Decided:
  - Only the latest revision of each page in the main namespace is extracted. The LLM fills gaps and never overwrites a rule value. Linking to authority data is permitted and inventing values is forbidden. Editing works on localhost only, as the security model of a static site without authentication.
  - Testing functions is not testing data, a silent pass is worse than no test, and verification must be broader than the repair. A constant is defined once, with the pipeline as its source. The census is a third verification tool beside `verify.py` and `06_validate.py`. Whether to show page 2979 is an editorial matter.
  - Several editions on one page are an error of level and no error of extraction, and manual correction does not heal it. The target model is work and edition in schema.org with evidence per edition. The four operator gates of 2026-07-18 stand in [Governance](governance.md#ratified-scope).
  - Evaluation is qualitative, and the correction ratio is no evidence of success. Triage hints carry no score. The four user roles rank equally, and conflicts of aim go to the operator.
  - Version 0.9 is a technically complete release candidate, and 1.0 arises through operator acceptance. Titles carry `dir="auto"` with a script subtag such as `ar-Latn`, because the holdings are transliterated.
- Rejected: a whitelist of blocks for the mojibake repair, because it would discard legitimate non-Latin repairs. A forced right-to-left direction of titles. EQUALIS as evaluation framework.
- Corrected: An encoding fix that claimed no mojibake remained had left 9.1 percent. The statement that the frontend loads its libraries from a CDN was wrong. The namespace URI was corrected to the project page under the operator's account.
- Evidence: `930fae2`, `ca339ba`, `c04fbbc`, `d3699d7`, `6b6ba19`, `ad270b1`, `037e7d3`, `80a664c`, `3fc3789`, `6a52ca7`, `c32ab03`, `148a739`, `aefc5f9`, `1902abc`, [Review 0.9](../snapshots/release-review-2026-08-27.md).
