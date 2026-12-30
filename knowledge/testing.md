---
title: Quality Assurance
aliases: [testing, tests, validation, quality assurance]
project:
  name: Klawiter Bibliography
  repository: https://github.com/chpollin/klawiter-rescue
method:
  name: Promptotyping
  url: https://lisa.gerda-henkel-stiftung.de/digitale_geschichte_pollin
status: maintained
language: en
version: 1.2
tags: [testing, validation, quality, evidence]
created: 2026-04-01
updated: 2026-12-30
authors: [Christopher Pollin]
template:
  name: Vorlage Testing
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/testing.md
related: [data, pipeline-architecture, frontend-architecture, governance]
---

# Quality Assurance

## Check Commands

This is the one list of check commands. `CLAUDE.md`, Verification Duty, repeats the binding ones verbatim. Before a commit the following run from the repository root, in this order:

```bash
python -m uv run python pipeline/run_pipeline.py
python -m uv run pytest -q --require-test-inputs
python -m uv run pytest -q -m semantic --require-test-inputs
python -m uv run ruff check pipeline tests
python -m uv run ruff format --check pipeline tests
git diff --check
```

The production run comes first, because the suites read the generated outputs and the stage intermediates it writes, and a suite run before it checks the state before the change. `--require-test-inputs`, registered in `tests/conftest.py`, makes a missing Node.js or missing stage CSVs a failure instead of a skip, as `CI=true` does in CI, so a local pass cannot hide unrun frontend or extraction tests behind skips. The stage intermediates are covered throughout. `test_full_corpus_tei_coverage_matches_baseline` (`tests/test_tei_coverage.py`) skips unless `pipeline/export_tei.py` has written `data/output/tei/klawiter-all.xml`, which `run_pipeline.py` does not invoke. Tests that need the local print data skip where it is absent. The validation against `tei_all` in `tests/test_tei_export.py` is skipped as well where the schema is not cached. CI has neither file, so it validates the TEI only against the project schema on sample pages. The coverage test does not check whether the local export is newer than the data. For a partial run `python -m uv run python pipeline/run_pipeline.py --to-stage 04 --no-postprocess` writes the stage intermediates alone, and `--durations=10` names the slowest tests when a run grows slow. The semantic suite reports each retained deviation as a failure. Its failures must be exactly the known cases in the baselines described below.

A change of the data that goes to Stefan Zweig Digital needs the TEI checks as well, after the commands above and in this order. The first command stops with "missing edition ID in register" when a new publication has no identifier, and `--register-new-ids` appends it for a publication of the publication layer. An edition page without a layer is registered under its page record. The option does not add such a key, and a page that gains a layer later changes its key, so its published number would leave the file. A full export stops when a registered identifier has no publication any more (`lost_identifiers`), and `acceptance.py` reports the same for the pages it checks (`edition-id-register`). Such a page needs a decision by hand ([Specification](specification.md#requirements), R22).

```bash
python -m uv run python pipeline/export_tei.py
python -m uv run python pipeline/szd_preflight.py
python -m uv run python pipeline/acceptance.py
```

`acceptance.py` validates the long lists of the export and of the delivery file in parts that together hold every element once, because the full TEI schema took over ten minutes on the whole document.

The preflight refuses an `SZD` checkout with uncommitted changes, and `acceptance.py` fails while `SZD` still holds the older file. The delivery therefore runs in this order.

1. Export, then the preflight against clean checkouts ([SZD read-back](#szd-read-back)).
2. Run `acceptance.py`, which writes `data/output/tei/SZDKLA.xml` from the export. Copy that file to `SZD/data/Klawiter/SZDKLA.xml` and run `acceptance.py` again.
3. Run `python scripts/check_data.py` in `SZD` and `npm test` in `SZD/local-test-build`.
4. Commit the file in `SZD` and enter its hash and commit in [Status](status.md#delivery-to-stefan-zweig-digital).

While a delivered file waits for its ingest or for the comparison after it, `SZD` keeps that file, because the comparison reads it there. A newer file is then checked in a clone of `SZD` outside the repositories. Copy the file into the clone, commit it there without pushing, copy `local-test-build/node_modules` into it, pass the clone as `--szd` to `szd_preflight.py` and `acceptance.py` and run step 3 inside it. The commit in `SZD` follows after the comparison.

Ruff checks the working tree of `pipeline` and `tests`, which hold every Python file of the repository, under the rules of `pyproject.toml`, and it reports every syntax error of those files. CI runs the same two ruff checks as the hooks of `.pre-commit-config.yaml` through `python -m uv run pre-commit run --all-files`. That form checks only files Git tracks, so a new module stays unchecked until it is staged, and the binding list therefore calls ruff directly.

After a change under `pipeline/print_volumes/` or to the print data, the print strand adds its own checks. The gate and the render check read the local data under `data/print/`, so they run only on a machine that holds it, and CI runs none of them.

```bash
python -m uv run pytest -q pipeline/print_volumes
python -m uv run python pipeline/print_volumes/p14_gate.py --export
node pipeline/print_volumes/viewer/check_render.mjs
node pipeline/print_volumes/viewer/check_review.mjs
```

`pipeline/print_volumes` lies outside the `testpaths` of `pytest.ini`, so the default suite never collects it, and a run limited to that folder does not load `tests/conftest.py` and rejects `--require-test-inputs` as unknown. `p14_gate.py --export` checks the inputs against their hashes, rebuilds records and JSON-LD twice for byte identity, validates, checks the frozen samples against their pins and fails on unexpected twelve-word print matches in its scan scope, including versioned tests, `README.md` and `CLAUDE.md`. Two unchanged Wiki fixtures use exact content hashes and short Wiki excerpts use path-specific hashes in `pipeline/print_volumes/wiki_test_leak_pins.json`. A hash is added there only after the run of words was found in the published Wiki text, never because the check is red. `--keep-going` runs every check after a failure.

The browser smoke test `smoke.mjs` drives the card workbench in Chromium and posts decisions under reviewer names of its own. It therefore runs against a trial review server with its own decision log, started in a second terminal, and never against port 8767, where the real review records the decisions of persons and which `smoke.mjs` refuses.

```bash
python -m uv run --group print python pipeline/print_volumes/review_server.py --port 8773 --log <scratch>/decisions.jsonl
node pipeline/print_volumes/viewer/smoke.mjs --port 8773
```

`<scratch>` is any folder outside `data/print/review/`. Playwright is no project dependency, and where `import "playwright"` fails, `PLAYWRIGHT_DIR` names a folder whose `node_modules` hold it. [Card workbench acceptance](specification.md#card-workbench-acceptance) lists what the three viewer checks cover.

The default pytest set excludes the `semantic` marker. It still checks the exact known deviations: page ID, field and observed mismatching value must match `.github/semantic-baseline.json` for the frontend or `.github/extraction-baseline.json` for the rule extractors. A repaired case cannot conceal a new failure elsewhere. The separate semantic suite reports any retained cases individually. Both use the same exact comparison, allowing only explicitly recorded source-backed title variants.

Committed JSON exports, metrics and hand-reviewed fixtures are required. Missing or malformed files fail rather than skip, and the sample never falls back to an untracked intermediate. Node.js and the regenerable stage CSVs may be absent for a partial local run; `--require-test-inputs` or `CI=true` makes their absence an error. Unknown markers/configuration keys also fail. Isolated pytest runs in `tests/test_test_inputs.py` verify these failure paths without touching the real data.

CI runs the strict default suite, then the semantic diagnostics with `continue-on-error` so that explicitly retained failures can be reported separately. Both produce JUnit artifacts in `test-results/`. Only the diagnostics are non-blocking; the exact semantic regression guard runs in the blocking default suite.

### SZD read-back

After an ingest, `scripts/production_package/read_back.py` in `SZD` compares what GAMS serves with the delivered file and with the RDF built from it ([procedure](https://github.com/chpollin/SZD/blob/master/knowledge/deployment-architecture.md#reading-back-an-ingest)). It sends a request only with `--fetch`, so nobody repeats it to wait for a result.

The following check works offline on the two saved datastreams TEI_SOURCE and RDF of `o:szd.klawiter`, both from the same ingest.

```bash
python -m uv run python pipeline/szd_preflight.py --readback SZDKLA.xml SZDKLA.rdf.xml
```

The local preflight and the read-back both compare the nonempty publication inventory with the SZD manifestation IRIs, validate the search graph with `data/schema/szd-pilot-shapes.ttl` and require search text and collection membership for every publication. They compare title, place, publisher and date of each publication, so a stale value shows even when its identifier is right. Because `pilot:AgentNodeShape` requires typed `szdo:Person` or `szdo:Organisation` contributor blank nodes, `--readback` requires RDF generated by `szd-TORDF.xsl` of `gams-www` `f400fea` or newer, which production runs since 2026-12-28. An empty graph has no focus nodes for this profile and can pass SHACL alone. The read-back accepts equivalent RDF/XML serializations. The local build also checks for duplicate publication elements before graph parsing. It does not rebuild the export or contact GAMS.

The preflight counts publications. The entries from which no publication was read stand in the RDF as descriptions without a class, and `local-test-build/test/tordf-klawiter.smoke.mjs` in `SZD` checks that each of them has its title and text there. Production has them since 2026-12-29. `--readback` does not look for them, so a downloaded RDF is searched for `#src-wiki-` as well, whose number must match the entries without a publication named in [Status](status.md#delivery-to-stefan-zweig-digital) for the ingested file.

The report lists IDs without a title under `withoutTitle`. Inspect the publication and the corresponding Wiki passage before proposing a correction. A page may describe several editions or a contribution in a different publication. Test the search query separately, including a record without a title. The query itself is a datastream, and `https://gams.uni-graz.at/archive/objects/query:szd.fulltext/datastreams/QUERY/content` must contain `FROM <o:szd.klawiter>`, or a complete RDF stays unfound.

The preflight refuses a checkout with uncommitted changes and renders with the Node packages of `SZD/local-test-build`. Where a sibling checkout holds the work of another session or lacks `node_modules`, clone both repositories afresh, install the packages in the clone and pass the clones as `--szd` and `--www`.

Without access to the presentation repository, the preflight can run against the served stylesheets. Clone an existing checkout of `gams-www` outside both repositories, replace its `szd-*.xsl` with the files under `https://gams.uni-graz.at/szd/`, add `szd-klawiter.xsl`, commit there and pass the folder as `--www`. The report then names a local commit, so record the date of the reading with it.

## Test Layers

### Record Completeness

`pipeline/census.py` and `tests/test_census.py` check the identities source = JSON-LD and frontend = JSON-LD minus redirects. Missing, invented and duplicate records cause a failure. The one bibliographic page without a text body is explicitly bounded as a named stub. `tests/test_source_inventory.py` checks the archival dump against its SHA-256 inventory, and `tests/test_source_revisions.py` binds the Redirect fixer rule to the dump tables, including the restoration of page 35 and the ten withheld cases.

### Schema and Value Ranges

`tests/test_schema.py` checks all records for types, year ranges, language codes, empty values, wiki markup and known encoding artifacts. This layer detects structural errors, yet cannot judge plausible but factually wrong values on its own. A check after a repair therefore covers more than the patterns the repair knows. An early encoding fix that claimed to have removed all mojibake had left some behind.

### Consistency and Regression

`tests/test_consistency.py`, `tests/test_heuristic.py` and `tests/test_regression.py` check cross-relations, distributions and known error limits. `.github/baseline-metrics.json` contains the ratcheting-capable bounds. A demonstrated improvement lowers an error bound or raises the stable redirect resolution; a deterioration must not be frozen as a new baseline.

The title fallback uses MediaWiki page titles instead of edition headers as record titles; the redirect map additionally contains page-title aliases from stage 05. An unresolved `seeAlso` reference is a diagnostic signal and must not be called a genuine source red link without source adjudication. The frozen counts are held in `.github/baseline-metrics.json`.

### Extraction and Normalization Units

Unit and real-entry tests cover encoding, wiki parser, field patterns, vocabulary, normalization, patch replay, provenance and the production runner. `tests/test_volume_statement.py` holds the wording from which the author, number, pages and columns of a volume and the further authors of a text are read, and the pages whose book must not take the volume of another text. `tests/test_passages.py` holds passages about another publication with the role each must get, and the statement behind a reference that must stay. `tests/test_record_credits.py` holds real opening lines from which editors, contributors and series are read, and those the rule has to refuse or cut ([TEI profile](tei-profile.md#contributors-and-series-of-pages-without-a-publication-layer)). `tests/test_stated_date.py`, `tests/test_cited_container.py`, `tests/test_citations.py` and `tests/test_volume_and_town.py` do the same for dates, volumes, numbers and towns, `tests/test_link_rule.py` for the link rule. Regression tests preserve the source-conditioned empty stub and the handling of `[ca. year]` headers.

`tests/test_sample_20.json` now contains the complete normalized source text for all twenty records, source BLOB/text IDs, raw and normalized text hashes, and one hundred reviewed expectations for publisher, location, translator, numbered-page extent and category language. Positive expectations carry exact source-line selectors; null expectations have explicit review notes. The fixtures are compared against complete stage-02 rows. Their texts were also checked directly against the raw BLOB records during restoration.

The old `existing` extraction snapshots and `needed` hints were removed. Every field now receives both a default regression check and an exact semantic diagnostic, including null values. These are field-level checks with documented scope: bibliographic fields follow the first cited item unless the note states an ambiguity, while category language tests the first language-bearing category. They do not establish edition-level coherence for an entire multi-edition page. In particular, the bilingual thesis page 4445 has an Arabic category before German, independently of the first German thesis imprint.

The initial restored fixture exposed twenty rule/expectation disagreements against unchanged production code. The [fixture review](../snapshots/test-fixture-review-2026-09-05.md) and [independent evaluation](../snapshots/independent-evaluation-2026-09-05.md) preserve that historical inventory. Source-reviewed remediation and later repairs resolved part of them. `.github/extraction-baseline.json` lists the retained cases under `knownMismatches` and records their exact observed values separately from the unchanged correct expectations. Partial name-transcription improvements on pages 1891 and 285 are documented without accepting their unresolved publication scope.

The [technical remediation](../snapshots/technical-remediation-2026-09-05.md) distinguishes rule changes from published changes and explains why removing citation locators lowers extent coverage legitimately. No test tolerance was widened to accept deteriorating output.

### Work/Edition Gate

Gate 1 checks the complete graph:

- SHACL for work, edition, annotation, carrier, claim, interpretation, ReviewAction and work identity candidate;
- exact text selectors and SHA-256;
- stable and unique identifiers;
- complete prioritized queue;
- separation of confirmed relations and contested claims;
- a decided claim binds its edition to the accepted reading only, keeps its rejected readings and records the decision in its review history;
- deterministic rebuild from frozen inputs.

The results are recorded in `validation-report.json` and EARL.

### Reconciliation Gate

Gate 2 checks:

- complete separation of candidate, decision, open claim and publishable link;
- exact source evidence for every unresolved case;
- occurrences or a spelled-out null finding for every agent subject with a candidate;
- supersession history for decision patches;
- input hashes for edition graph, location data, review, decisions, SZD index and classified source;
- identical JSON-LD and frontend projection;
- restored and withheld source revisions against their decisions (`sourceRevisions`);
- deterministic rebuild.

`tests/test_reconciliation.py` secures the data contracts, `tests/contested_claims.test.js` the display and export of contested statements. Source-page occurrence completeness is checked for every frozen agent subject. The complete reconciliation builds once per session. The unresolved-agent decision tests each reuse one real person or publisher and all its source rows, then compare its evidence with the full integration result; they do not rebuild unrelated work and location candidates.

### RDF field preservation

`tests/test_rdf_field_preservation.py` expands JSON-LD with RDFLib and asserts the exact nested source-summary and contested-evidence literals, links and registered vocabulary terms, including the `klawiter:hasContestedClaim` reference of a flat place node under an open claim. A valid top-level JSON document alone does not detect a child property silently dropped during RDF expansion.

`06_validate.py` fails when one of the two published graphs expands to fewer triples than the floor in `RDF_TRIPLE_FLOORS`. In August 2026 six missing context terms had left SHACL an almost empty edition graph, which it reported as conforming.

### Source-bound RDF case 529

Run the [local export](../pipeline/README.md#local-rdf-case-529) with the real Wiki and print exports available. It validates source anchors, the print record checksum, concordance evidence and SHACL, then checks that both Turtle and JSON-LD round-trip to the same graph. The regression test rejects an asserted identity for an open proposal and checks the separate witnesses, SKOS category and IRI migration map. The local print test is skipped when the rights-restricted inputs are absent.

### Local RDF explorer

Run `python -m uv run pytest -q tests/test_rdf_explorer.py` with the local print inputs. This checks distinct page IDs, selected evidence profiles, the print lookup and conservation of counts between the source inventory and chart groups. The smoke test `node tests/rdf_explorer_smoke.cjs` uses the running explorer at port 8774. It exercises chart selections, scale and URL restoration, the mobile field selector and full matrix, the legacy source view, browser notes and the local print lookup. For a local Playwright installation use `PLAYWRIGHT_DIR` and optionally `PLAYWRIGHT_CHANNEL`. The return path and layout were checked in Edge at desktop and mobile widths using the real local export.

The cell test builds the holdings index and checks that every unit stands once, that the print match classes reproduce the overview counts for print objects and for each Wiki page function, that every located value lies inside the text shown beside it, and that the Amok page carries the two competing proposals of one print object. The smoke test also exercises the holdings page: combined criteria and their counts, colouring, arrangement, restoration from the address, a cell chosen by keyboard, the Amok unit with its links, the print unit behind a link, the search and the narrow width without horizontal scroll. `EXPLORER_URL` points the smoke test at another port.

Each further page has a data test and a smoke test of its own, `tests/test_rdf_explorer_network.py`, `test_rdf_explorer_fields.py` and `test_rdf_explorer_works.py` with the matching `rdf_explorer_*_smoke.cjs`. The data tests assert the partitions of their counting rules, their totals against the concordance inventory, the overview counts or the publication files, and the Amok case. The smoke tests read their base address from `EXPLORER_URL`.

The dashboard has three smoke tests, `rdf_explorer_dashboard_smoke.cjs` for the core, the filter column, the holdings and time panels and the dialog, and `rdf_explorer_panel_fields_smoke.cjs` and `rdf_explorer_panel_network_smoke.cjs` for the two further panels. Each asserts that the document and every panel fit the fixed sizes without scrolling, that a mark sets a criterion the other panels follow, and that the state survives a reload.

Since the merge, `rdf_explorer_smoke.cjs` also asserts that an address with `k=` criteria gives the same selection on Bestand and the dashboard, that the publication timeline of the Amok page shows its five publications with the arc of one shared print object, and that the list sorts by publications. `rdf_explorer_fields_smoke.cjs` covers the three views of Felder and the forwarding of old overview addresses, and `rdf_explorer_works_smoke.cjs` the forwarding of the works page.

These checks establish the rendering and the implemented counting contract. Scholarly validation of source readings, candidate accuracy and review workflow acceptance have their own checks.

The comparison regression checks that source totals survive partition by period and exact pattern, that its field-pattern margins reproduce the existing statistical analysis and that a Wiki date bin agrees with the source projection. The browser smoke test also checks selection by period and source and the count scale after reloading.

### Frontend Logic

`tests/test_frontend_logic.py` automatically discovers every `tests/*.test.js` behavior file and runs `node --check` for every `docs/js/*.js` module. Adding a file needs no manual Python bridge entry.

Node tests cover source-evidence logic, triage order, reconciliation lookup, a stable patch export, the separation of contested claims, the routing guard including the edit-mode gate, the redirects of the published deep links, the section suffix of static pages, the visibility rule of the edit switch and the order of the candidate queue. `tests/entry_card.test.js` holds the card contract, meaning the single-entry state the `#entry=` route sets, the head that keeps type and title there, the named field rows with their provenance and review marks, the missing field without a placeholder, the quoted extent notation, the source identifiers at the source block, the linked address in the source text and the note on a page with several publications. It also holds the publication layer, the marked source block of a publication and its absence without text offsets, the citation buttons per publication, the block per publication with its own extent, the credits of a contribution against the credits of the publication, the review hint, the name-variant block, the page-kind label with its count in both card heads, the credit phrase that says more than its role, the contested mark that answers to the address of its claim block, and both load paths of the per-page file, the fetch with its visible load state and the failure that falls back to the flat fields. The workbench route is asserted in both directions, as a redirect of `#quality` and as the one page route on which the edit switch appears. `tests/edit_session.test.js` holds the session state, meaning the rendered correction value with its struck-through predecessor, the add control on an empty field, "edited" instead of "approved", the index over contested claims, the category link, the review-status chip and the opened source in the reading view, and the playground route. It also holds the scope of the edit layout, the read-only publication blocks against the editable page record and the status line that names the scope on a page with several publications. `tests/citation_export.test.js` holds what a citation describes, the publication with its own imprint, extent, credits and container, the two editions of one page apart, the collected export of a page and the fall back to the flat fields while the page file is not loaded. It also holds the author rule by source role with the name-form check and the per-publication exception, the full place wording with the contested note, the numbered `pagetotal` with the source notation in the note, and the batch export that writes one citation per publication and reports how many. Added to that are the search guarantees in `tests/search_logic.test.js` (diacritic folding of the index without consonant folding, every spelling of a special letter in source and query, the hits of all title words of the holding against an independent word-start search, highlighting against escaping, minimum query length, facet drilldown, label resolution and the cap notice), the label of the batch export and the publication axis in the same file, where a page of the real holding with two years and two languages is filtered and counted and each facet count is checked against the list its value opens, and the history guarantee and error routes in `tests/routing_guard.test.js`. The Python suite checks the generated data contracts, including the frontend projection contract.

These checks exercise logic and syntax; they do not prove DOM interactions, accessibility or performance in a browser. On 23 September a Playwright run at 320, 390 and 1440 pixels checked the repaired paths on real data, among them the mobile filter drawer, keyboard-only use, the publication route and its citation, co-imprints, series glosses, decided and source-revision claims and the map. Its scripts stay outside the repository, so it is dated evidence rather than a regression suite.

A local smoke test runs with a static server over `docs/`:

```bash
python -m http.server 8000 --directory docs
```

The application is then reachable at `http://localhost:8000/`; the curation surface is active only there.

`tests/record_coverage.test.js` renders the permalink card of every content page with its publication file. It checks that every non-empty field stands visibly, in a tooltip or on a row marked `data-key`, and that every value occurring in its source passage carries a provenance disclosure marked `data-provenance-for`. The known gaps are pinned in `tests/record_coverage_expected.json`. A field with no declared place fails the test, and so does a gap that grows or closes without the expectation changing. Since 2026-10-24 the card shows its page kind, its cited print addresses and the review producer of a publication. An audit of the same day found that the card satisfied the test with invisible markers (`<span hidden data-key>` and `data-provenance-for` on elements that show no provenance), so the expectation file's empty gaps were not real. The test drops every hidden element before it matches, counts a provenance disclosure only where a visible badge stands, and pins the remaining gaps in `tests/record_coverage_expected.json` (record `_provenance`, `@type`, `fieldEvidence`, remaining `review` and `ruleGaps` cases and remaining values without a visible chain). A separate assertion guards values rendered as code artefacts in the visible text, now pinned at zero (`renderedGarbage.records: 0`). [Plan](plan.md), One record desk, owns closing the remaining pins.

Frontend, canonical JSON-LD and classified rows are shared session fixtures. Semantic diagnosis and its default guard use the same comparison and page-ID index. Edition tests share one corpus build but receive deep copies, so review overlays cannot leak between tests.

### Invariants over all records

`tests/test_record_invariants.py` checks every published record, not a sample: every LLM value occurs as a whole word in its source; flat `year`, `publisher` and `pageCount` agree with the first publication wherever a publication layer exists (note `location` and `translator` are not yet asserted by that invariant); a publisher is no editor credit, pronoun or sentence opening; flat `year` lies between 1897 and the last revision year of the dump outside four documented page exceptions (`6416`, `40`, `6808`, `6965`); the translations list keeps every language heading of its section; every regex value survives a round trip to the raw dump text; no published string carries a dump escape, U+FFFD or a C0 control character; contents pagination (parsed page numbers `< 3000`) does not exceed the stated extent by more than 30 pages (outside three source-verified typo/folio exceptions); no publication duplicates its edition statement as a note or equates place and publisher. Known exceptions are listed by page identifier with a reason, never as a count, so a new case fails and a repaired one must leave the list. `tests/test_record_regressions.py`, `tests/test_contradiction_fixes.py`, `tests/test_uncaptured_fixes.py` and `tests/test_audit_2026_12_24_fixes.py` hold the real-record cases of each defect class, with source texts checked against the dump. `pipeline/lib/tei_coverage.py` and `tests/test_tei_coverage.py` measure exact word-character coverage of `<standOff>/<quote>` in TEI, classify uncovered lines into 14 deterministic domain categories and guard `.github/tei-coverage-baseline.json` against coverage regressions or new uncaptured gaps (in default runs where `export_tei.py` has not written `data/output/tei/klawiter-all.xml`, the full-corpus test skips and the 6 sentinel pages remain guarded). `tests/records_view.test.js`, `tests/edit_session.test.js` and `tests/test_tei_export.py` additionally cover list filters, `year-desc` sorting, pagination, full-result batch BibTeX export, `localStorage` session persistence, cancel-after-export retention and complete TEI export on pages with more than 31 publications. A further test forbids carriage returns in tracked evidence files, since a manifest hash taken on a Windows working copy cannot be reproduced from a clean checkout.

The review round of 2026-10-23 is the reason for this layer: eight defects found by reviews had passed every unit test, because the tests used shortened or synthetic strings, asserted current behaviour, or ratcheted counts that a fix commit could raise. Coverage baselines now fail on movement in both directions beyond a small tolerance unless a reviewed update is recorded.

## Agentic Review

The edition sample comprises 76 segments from three complex pages. Two independent initial reviews worked against schema, source excerpt and hash. An independent stronger verification agent reconciled the deviations. The result accepted 75 segments as agent proposals and kept one work binding as an open claim; the delegated adaptation reading of 2026-09-22 was demoted to an agent proposal on 2026-10-24, so the claim stays open ([Data](data.md), work binding of `klawiter:edition/4916-2016-b`).

The location review examined the remaining low-scored cases independently. Confirmations and corrections were adopted as decisions. Five cases stayed open in domain terms and were materialized as contested claims.

Agentic decisions are traceable through reviewer, input hash, result and evidence file. They are proposals by agent review and confirm nothing (2026-10-24). A later external expert review is additional validation.

The ratio of corrections to reviewed values is no evidence of success, and the wiki curation is evaluated qualitatively against the source. A figure of correctness that counts as established arises only where persons decide on a frozen sample under rules fixed in advance, as planned for the print strand ([Merged bibliography](print-wiki-merge.md), Measurement). Until then the figures of agent readings are estimates. On 2026-12-24, two independent blind agents audited a stratified sample of 50 publications on fresh pages (excluding 388 rule-development, fixture and earlier-review pages; [agent-audit.md](../snapshots/data-review-2026-12-24/agent-audit.md)), establishing agent-review per-field rates with 95% Wilson confidence intervals and a 10-publication cross-check list for human review; these remain agent proposals until checked by persons.

## Measurement against independent readings

`pipeline/gold_standard.py` estimates how many values of the export are wrong and how many are missing. The usual tests cannot say this, because they check known cases and what the export contains. A publication that was never read leaves no trace in either. The first measurement found that nearly all pages of secondary literature by author had no publication, while every test passed.

The [reading guide](../snapshots/gold-standard-2026-12-28/reading-guide.md) says how a page is read, and the [protocol](../snapshots/gold-standard-2026-12-28/protocol.md) was fixed before the first page was read. All three measurements departed from the protocol in two points. The coordinating agent settled the disagreements, where the protocol names the operator, and the operator has not yet read a part of the pages. The intervals of the overall shares come from resampling whole pages and only those of single fields from Wilson. Whether points 3 to 5 become the rule for further measurements is open (proposal, agent, 2026-12-28).

1. The sample is drawn and committed before anyone reads a page. It leaves out every page used for development.
2. Two LLM agents read the source text alone. Their packets contain no extracted value (`packets`).
3. The program compares both readings with the export (`compare`). The coordinating agent settles the disagreements at the source text, with sight of the export, and records a reason for each (`adjudication.json`). `rates` weights the result.
4. Part of the sample stays sealed until the rules are finished and is used once. After that its pages are known cases, and a new measurement needs new pages. `draw` leaves out every page of an earlier sample under `snapshots/`.
5. The measured export is delivered as it is. The second measurement is an exception, because identifiers in production had to come back after the readings ([report](../snapshots/second-measurement-2026-12-28/report.md#a-change-after-the-readings)). Correcting it afterwards would leave a figure that belongs to no published file. The errors found are listed in the report and corrected for a later file.
6. `probe` puts errors into the export on purpose and counts how many the comparison shows, so that a low error rate cannot come from a blind comparison.

A further measurement runs these commands, with the readings made between the second and the third. `--later-export` is needed when the export changed after the draw, and `--sealed` takes the sealed part.

```bash
python -m uv run python pipeline/gold_standard.py draw TEI sample.json
python -m uv run python pipeline/gold_standard.py packets TEI sample.json PACKETS
python -m uv run python pipeline/gold_standard.py compare TEI sample.json a.json b.json report.json
python -m uv run python pipeline/gold_standard.py rates sample.json report.json adjudication.json rates.json
python -m uv run python pipeline/gold_standard.py probe TEI sample.json a.json b.json probe.json
```

`adjudication.json` is a list with `id`, `field`, `verdict` and `reason`. A verdict is `correct`, `wrong`, `label` (a page label in place of the title), `incomplete`, `debatable`, `missing` or `empty`, and `rates` refuses any other. The shares count publications that have a record. Pages without any record are counted apart (`unrecordedPages`), and a publication missing on a page that has another one appears only in the report of `compare`.

Compare fields before relying on the overall share, because a field with few values weighs little in it ([Status](status.md#what-is-known-about-the-correctness)). Both readers are instances of the same LLM and no person has checked a reading, so the figures are proposals.

## Semantic Sample

The semantic suite has two distinct targets: seventy frontend field assertions from the ten records in `tests/wiki_ground_truth.json`, and one hundred rule-extraction assertions from the twenty complete texts in `tests/test_sample_20.json`. The respective baselines record retained deviations under `knownMismatches`. The `wiki_url` values of the first file and the wording "live wiki page" in `.github/semantic-baseline.json` say where the expectations were taken. The hosted wiki went offline in October 2026, so these addresses no longer resolve, and the tests read only the local file. The [source review](../snapshots/semantic-source-review-2026-11-28.md) documents the earlier deviations and identifies page 4133 as a scope problem. The frontend fixture now checks the sourced dissertation separately from its author page, including the absence of a separately stated place. Both mismatch inventories are empty. Neither selected sample estimates a corpus-wide error rate.

The per-field tests stay deliberately marked separately. `.github/semantic-baseline.json` names the exact known cases and records the input hash, ten page IDs, seven fields and the commit at which failures were observed. Collection rejects a changed fixture hash, a removed/replaced/duplicate page or a missing field; the default guard also checks its comparison inventory. Isolated mutation tests demonstrate that changing only the hash cannot conceal lost coverage. Its mismatch count must agree with `.github/baseline-metrics.json`. A replacement on another page/field or a changed mismatching value fails the default gate.

Page 6342 exposed a difference between the source revision used by the former oracle and the pinned dump. The expectation now uses the literal imprint in the pinned revision. Normalizing the publisher name requires separate evidence.

Titles require exact equality with the expected title or an explicit per-entry `accepted_title_variants` value. Page 285 permits its exact source page title with the `(VIST)` disambiguator; stage-02 metadata verifies that variant. Invented suffixes, extensions of that variant, and transferring its suffix to another page fail both checks. The contribution-title rule accepts the opening quoted text only when it exactly matches the part of the Wiki title before a language qualifier and the source category independently supplies that language. The exact title span remains available.

When changing a reference fixture, review the source and field scope first, document the reason beside the expectation, and update the fixture hash. Change the page/field inventory only when the intended sample changes. When correcting production output, remove resolved cases from the mismatch list and lower the bound after source review. Resolved cases emit a warning until retirement; the same old value could otherwise recur without a new failure. Never regenerate expectations or mismatch allowances from failing output to make a run pass.

### Remaining Test Work

The ten legacy skips have been removed. The source disproved the old range-only exception for page 162: its book has 254 numbered pages, whereas page 1999 only has citation locators, including p. 425. Complete texts restored the four truncated language contexts. Null fields are now explicit assertions. The oracle inventory and title-comparison gaps are closed. Settle ambiguous expectations at publication/contribution scope, correct confirmed extraction defects, retire resolved baseline cases and require their exact semantic assertions to pass. Do not copy extractor output into expected values.

The optional live LLM judge was removed on 2026-10-24, because its model judgments were never recalibrated after the fixture change of September and a model judgment is no source-bound evidence. Deterministic source expectations provide the test oracle, subject to the explicit scope limitations and unresolved interpretations documented in [independent evaluation](../snapshots/independent-evaluation-2026-09-05.md).

Browser checks now exercise missing-language and multiple-value handover, reload/back state, visible navigation and absence of horizontal overflow at 320, 390 and 1440 pixels. Both Chromium smoke modes exercise the print workbench over a trial server with synthetic decisions kept in a separate scratch log. The records mode also checks the reader card without writing a decision. Queue lifecycle is covered by repeated-render Node tests. The evidence of the dashboard check is `snapshots/evaluations/2026-09-05/dashboard-browser-qa.json`. Broader browser validation of exports and correction persistence remains open. A broader stratified semantic sample and measured accessibility/performance budgets are still needed before claiming product acceptance. Passing the refactored suite does not close those gaps.

## CI reproduction boundary

Gate 1 and Gate 2 rebuild their core documents inside the validators. CI then runs `pipeline/verify_committed_evidence.py`, reading the reviewed manifests directly from Git HEAD so regeneration cannot replace the reference. Every stable key/value must match, including source/input/code hashes, counts, validation and operator points. Only the run timestamp and hashes of the explicitly timestamped EARL/PROV/validation artifacts may differ; their files must still exist and match the current manifest hashes. All referenced input and artifact bytes are checked, including the ignored reconciliation candidates and review queue. The existing explicit Git-diff artifact list remains an additional comparison.

`tests/test_committed_evidence.py` exercises missing files/keys, changed candidate/queue bytes with and without refreshed hashes, changed stable input/count/code metadata, JSON type changes and the allowed timestamp-only differences. A missing source cannot turn into a green empty check.

Freeze a reviewed semantic change by committing both current gate manifests with the matching code, inputs and generated outputs. Before that commit, comparison against HEAD correctly detects the pending change. For local review only, `--reference-dir <snapshot-root>` accepts the already reviewed manifests at their repository-relative paths. It does not update the reference or alter production artifacts. CI uses HEAD and no override.

Before freezing evidence on an existing Windows checkout, inspect referenced tracked text inputs with `git ls-files --eol`. An older working copy can retain CRLF bytes after `.gitattributes` starts requiring LF, even when `git diff` is empty. Confirm that normalizing those bytes produces the exact committed blob before aligning the local copy and rebuilding the affected gate. Keep raw archival bytes unchanged. The first remote reproduction check caught such a mismatch in a location input of Gate 2 in September 2026.

## Production Evidence

| Evidence | Statement |
|---|---|
| `data/output/quality-report.json` | record counts, coverage and schema notes |
| `data/output/verification-report.json` | occurrence-based field verification |
| `data/output/census-report.json` | preservation of record identities across the stages in scope |
| `data/output/editions/validation-report.json` | Gate 1 contract |
| `data/output/reconciliation/validation-report.json` | Gate 2 contract |
| `data/output/*/earl.jsonld` | machine-readable check results |
| `data/output/audits/` | baseline, repeatability and independent final check. `final-independent-verification.json` keeps its absolute paths, because it is the hand-written record of an external audit that no script regenerates |

## Limits of What Is Asserted

The leak check of `p14_gate.py` scans versioned code, knowledge and tests as well as published data directories (`PUBLISHED_DATA_SCOPE`: `docs/data/`, `data/output/`, `data/provenance/`, `data/reconciliation/`) field-aware, exempting only named Wiki source-text fields (`WIKI_SOURCE_FIELDS`) and four explicit files (`PUBLISHED_DATA_EXEMPT_FILES`); it does not run when local print PDFs are absent from the machine. In `pipeline/acceptance.py`, review-state expectations are derived independently from open reconciliation claims and place readings (since 2026-12-16), while structural field extraction checks still share pipeline helpers ([export review](../snapshots/data-review-2026-11-29/exports.md)). In `pipeline/szd_preflight.py`, the defaults are the sibling checkouts `SZD` and `ZIMLAB/szd`, and `--szd` and `--www` name clean clones; `_check_search_fields` checks `title`, `pubPlace`, `publisher` and `dateOfPublication` across all manifestations, while contributor checks cover only the `SZDKLA.5746.1` probe, `szdo:author` is not checked, `szdo:language` is shape-checked rather than bulk-compared against TEI, HTML rendering probes `SZDKLA.212.1`, and `SZD/scripts/check_data.py` checks `@ref`/`@target` rather than `<relation passive>` `sameWorkAs` links. Finally, `.github/baseline-metrics.json` agrees with `data/output/quality-report.json` on the field counts and differs by one or two on some entry types.

For day and month, volume and number, town, contributors, series and the mark of a page that only refers to another, `acceptance.py` calls the same reading functions as the exporter. It shows that the reading reached the TEI and not that the reading is right, and it does not check whether a person stands with the text or with the volume. Only a reading against the Wiki text shows that.

The automatic checks document the record census, schema conformance, known bounds, selector integrity, decision separation and repeatability against fixed inputs. In the PDF strand, the input gate checks file identity and page inventory. The character-to-line check compares the number of non-space characters received from the PDF parser with the number retained in the generated lines. The object validator checks fields against their text spans. The [PDF verification boundary](print-pipeline.md#pdf-verification-boundary) explains what the visible page can still contradict.

The [image pilot](print-pipeline.md#independent-image-comparison) scores agreement on entry starts relative to each independent agent reading. The [blind identity pilot](print-wiki-merge.md#blind-agent-pilot-for-publication-identity) diagnoses mistaken identity, missing candidates and ambiguous Wiki endpoints on its fixed sample. Equal allocation by volume and candidate count supports comparisons within the diagnostic strata. The human protocol remains the basis for estimates of identity precision and recall across the corpus.

Two structural limits of the round-trip verification must be named. First, the circularity. `verify.py` checks extracted values against the same raw text from which they were extracted; a systematically wrong string that is present in the text passes the check. The comparison documents fidelity to the source, no factual correctness. Second, the substring weakness of the `correct` definition. A value counts as documented as soon as it occurs as a substring in the raw text; a shortened value, or one originating from the wrong edition block, can thereby count as correct, especially on multi-edition pages. For that reason the occurrence display in the editing mode makes multiple occurrences explicit.

Not documented are a corpus-wide accuracy rate confirmed by persons (the [second measurement of 2026-12-28](../snapshots/second-measurement-2026-12-28/report.md) is an estimate from two LLM agent readings), a human confirmation of the graphic-novel work identity (whose delegated 2026-09-22 reading stays an agent proposal on an open claim since 2026-10-24) and the correctness of unreviewed candidates (including the translator and publisher review stock). The complete queues keep these cases visible. [[governance]] lists what the operator accepts.
