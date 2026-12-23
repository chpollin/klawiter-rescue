# Pipeline entry points

Run commands from the repository root after the dependency setup in the [project README](../README.md). The [pipeline architecture](../knowledge/pipeline-architecture.md) explains the transformations; [data contracts](../knowledge/data.md) define the published layers, and [testing](../knowledge/testing.md) defines the checks and their limits.

```bash
python -m uv run python pipeline/run_pipeline.py
```

The default `frozen` mode reads the versioned LLM enrichment cache and makes no model request. `--llm-mode off` skips enrichment and sends rule output to normalization. `--llm-mode live` deliberately permits model calls, requires `GEMINI_API_KEY`, and produces results that need source review before adoption as frozen input.

For a bounded rebuild, name stage IDs explicitly and disable post-processing when the last stage is before `06`:

```bash
python -m uv run python pipeline/run_pipeline.py --from-stage 03 --to-stage gate2 --no-postprocess
python -m uv run python pipeline/run_pipeline.py --llm-mode off
```

The runner executes `01`, `01v`, `02`, `03`, `03b`, `03c`, `04`, `gate1`, `gate1v`, `gate2`, `05`, and `06`. Stage `01v` invokes the dump-to-extract census. The default post-processing order is `verify`, `census`, `provenance`, `triage`, `patches`, `titles`, `vocab`, and `gate2v`; `vocab` runs `build_vocab_pages.py`. The runner stops on a nonzero child-process exit. Reported bibliographic issues may remain even when a run completes.

`--from-stage` and `--to-stage` accept the main stage IDs declared in [run_pipeline.py](run_pipeline.py), including `01v`. Post-processors are not range endpoints. A partial run requires the earlier artifacts it consumes; it does not prove a complete rebuild. Numeric positional stage arguments are unsupported.

## Local ownership

| Component | Responsibility |
|---|---|
| [lib/config.py](lib/config.py) | Shared paths, I/O and logging |
| [lib/encoding.py](lib/encoding.py), [lib/wiki_parser.py](lib/wiki_parser.py), [lib/patterns.py](lib/patterns.py) | Source repair, wiki structure and field extraction |
| [lib/editions.py](lib/editions.py) | Work/edition segmentation and scoped source evidence |
| [lib/reconciliation.py](lib/reconciliation.py) | Candidates, reviewed decisions, open claims and publishable links |
| [05_to_jsonld.py](05_to_jsonld.py) | Canonical flat JSON-LD and frontend projection |
| [apply_patches.py](apply_patches.py) | Released field corrections as the final frontend overlay |
| [build_vocab_pages.py](build_vocab_pages.py) | Vocabulary index and term pages |
| [print_volumes/](print_volumes/) | Line extraction and probes of the print-volume PDFs, outside the production run; see [Print pipeline](../knowledge/print-pipeline.md) |

Keep source material under `data/raw/` unchanged. Rebuild intermediates and published artifacts through their responsible scripts. Frozen inputs and decisions remain separate from generated output; see the [correction-store contract](../data/corrections/README.md) for field replay and reconciliation patches.

After a full run, `python -m uv run python pipeline/verify_committed_evidence.py` compares the rebuilt Gate 1/2 manifests with the reviewed ones in Git HEAD. After a source-reviewed change, freeze the current manifests with their matching code, inputs and artifacts in the same commit; do not regenerate a separate allowance list to absorb drift. The comparison contract and the local `--reference-dir` review are defined in [testing](../knowledge/testing.md#ci-reproduction-boundary).

## Local statistical exploration

After building the wiki export, the print records, concordance and overlap, run the analysis with an output directory for local artefacts.

~~~bash
uv run --locked --group analysis python pipeline/print_volumes/explore_statistics.py --output /path/to/local-analysis
~~~

The script writes klawiter-metrics.csv and klawiter-plots.pdf. Each frequency row records the observation unit, source, numerator and denominator, plus their ratio in the value column. Quantiles record the number of usable extents as the denominator and the linearly interpolated page count as the value. Their numerator is empty. The four-digit book pattern uses 1 for a present field in the order year, place, publisher, extent. The CSV includes all patterns.

The wiki figures cover edition pages in the main namespace and count each page once per group. The print inventory counts objects. The field comparison counts selected publication pairs and uses all pairs of each volume as its denominator, including missing values. The selection profile counts distinct wiki edition pages associated with those pairs. The underlying concordance contains proposals, and the comparison measures agreement within the selected pairs. Keep the generated print-derived artefacts local.

## Image comparison of print entry boundaries

The local pilot freezes the target pages and renders each target with its neighbours. The first command needs the three pinned PDFs and the older benchmark sample manifests. The second command needs the image annotations and the existing p01 and p03 outputs.

    uv run --locked --group print python pipeline/print_volumes/image_sample.py
    uv run --locked --group print --group analysis python pipeline/print_volumes/image_compare.py

Use the [image reading protocol](../knowledge/print-pipeline.md#independent-image-comparison) to prepare the annotations. In the ignored output directory, use terra-evaluation.json and sol-evaluation.json or complete numbered shards such as terra-evaluation-I-1.json. Every target must be present once for each reader, including pages with no starts. Add --phase calibration to score the calibration images independently.

The output contains page counts, metrics with numerators and denominators, discrepancies with their image positions, input fingerprints and Matplotlib figures. Read the metric direction as the share of boundaries in the named left or right source that were matched. A zero denominator leaves the ratio empty.

## Local joint TEI corpus

Run `uv run --locked python pipeline/export_joint_tei.py` after generating the Wiki projection, structured print JSON-LD and print claims. It writes `data/print/derived/tei/joint/klawiter-wiki-print.xml` and its checksummed manifest. The TEI corpus includes the Wiki content-page bibliography, the structured print bibliography and apparatus, and stand-off identity proposals with their original endpoints and status. It embeds the structured Wiki projection, print JSON-LD chunks and local claim inputs in recoverable gzip/base64 archives. The command checks the pinned P5 RELAX NG schema, local proposal pointers and archived input fingerprints before writing.

The joint research corpus stays under the ignored print tree. For a staging candidate use the [Wiki-only SZD preflight](#local-szd-staging-preflight). [Scope and verification](../knowledge/tei-profile.md#local-joint-research-corpus)

## Local merge experiment

Run this command after the Wiki projection and print stages p03 and p07.

    uv run --locked python pipeline/print_volumes/merge_lab.py

The ignored report `data/print/derived/reports/merge_lab.json` records input fingerprints, candidate blocks within each source, typed links with the IDs of their supporting claims, sources without proposals, and a replay of entry 212 alongside conflict and containment controls. Inputs and the editorial journals stay read-only. The [merge model](../knowledge/print-wiki-merge.md#local-merge-experiment) defines the units and the limits of the trial.

Use repeated `--select CLAIM_ID` and `--withdraw CLAIM_ID` arguments to replay other identity proposals. This writes `merge_lab_custom.json` with the separate trial selection and evidence.

## Blind comparison of proposed publication identities

Run after the Wiki and print builds.

    uv run --locked --group print python pipeline/print_volumes/blind_identity.py
    uv run --locked python pipeline/print_volumes/blind_wiki_search.py --build

Each reader gets one `blind-<volume>.json` and its rendered pages. The separate key belongs to the analyst. Use the Wiki search command with one or more quoted queries or with `--page ID` for the full page. It indexes only the restored Wiki text. Store complete JSON arrays in `answers-<volume>-<batch>.json` under the ignored blind-identity directory. Each row names the case, state, target, wiki_page, wiki_quote, print_page, print_quote, queries, reason and direction. For `part`, use `contains` or `containedIn` from print to Wiki.

    uv run --locked python pipeline/print_volumes/blind_identity_compare.py

After all answers are saved, the comparison reads the key, checks the frozen source fingerprints and Wiki passages, and writes `comparison.json`, `metrics.csv` and a case list in `review-queue.csv`. See the [measurement protocol](../knowledge/print-wiki-merge.md#blind-agent-pilot-for-publication-identity).

    uv run --locked python pipeline/print_volumes/blind_identity_handoff.py
    uv run --locked python pipeline/print_volumes/blind_identity_handoff.py --responses /path/to/human-responses.csv

The first command builds the local packet and a blank form with one row per review task. It checks the frozen inputs and retains each original claim. The response command validates the run ID, case, evidence, scope and direction, and writes a separate local handoff for the named reviewer. For a newly found Wiki counterpart, enter `klawiter:entry/<ID>` and copy at least eight words identifying the edition. The validator checks the excerpt in the frozen Wiki page, and the response retains that page as the evidence scope.

## Role pilot

Run `uv run --locked python pipeline/role_pilot.py` to build the TEI and Turtle for Wiki entries 212, 11 and 2035 in a fresh directory under `data/cache/role-pilot/`. Keep `roles.xml` and `roles.ttl` together so their relative fragment IRIs resolve. The command validates TEI P5, exact Wiki selectors and SHACL. See the [role pilot profile](../knowledge/tei-profile.md#role-pilot).

## Local RDF case 529

Run `uv run --locked python pipeline/curation_case_529.py` after generating the Wiki entry JSON-LD, the full Wiki-only TEI and the local structured print exports. The command reads the two witnesses and the existing concordance result. It writes checked Turtle, graph-equivalent JSON-LD and an IRI migration map under `data/print/derived/curation/entry-529/`. The local case instantiates the [source-bound RDF model](../knowledge/data.md#source-bound-rdf-pilot) and records no review decision. The output remains in the ignored print tree.

## Three-page SZD pilot

    uv run --locked python pipeline/szd_pilot.py
    uv run --locked python pipeline/szd_pilot.py --review212 data/print/derived/curation/entry-212/review.sqlite3

The pilot produces `selection.json`, `SZDKLA.xml`, a standards RDF graph at `SZDKLA.rdf.xml` and a checksum report. The separate SZD search RDF remains at `rdf/pilot/SZDKLA.rdf.xml`. Both graphs are kept under a new directory in `data/cache/szd-pilot`. It uses the stable edition register and the existing offline SZD harness. The optional journal is read-only. It must match the Wiki projection used for the pilot. The TEI contains only Wiki-sourced material. See the [profile](../knowledge/tei-profile.md#registered-editions-and-selected-values) for the review boundary.

## Publication title review

The full run refreshes `docs/local/title-review.json`. To regenerate only the queue from a current build, or check a downloaded batch without changing any record, run the respective command.

    uv run --locked python pipeline/title_review.py
    uv run --locked python pipeline/title_review.py --check PATH_TO_DOWNLOAD.json

Serve `docs/` on loopback and open `#titles`. Follow the [release contract](../data/corrections/README.md#missing-publication-titles). After a reviewed batch enters the store, run the full pipeline and export the Wiki TEI again. Compare the changed publication IDs, field evidence and remaining gaps. The SZD transfer and Cirilo ingest remain separate actions.

## Source review and proposed corrections

    uv run --locked python pipeline/publication_audit.py --out PATH_TO_REPORT.json
    uv run --locked python pipeline/ai_correction_pilot.py --out NEW_LOCAL_FILE.xml

Run both commands after the pipeline finishes, including the field patch step. The audit checks the registered publications, including flat records. A finding asks a question about the source. It can describe a correctly recorded value. The local queue selects missing titles and a subset of structural findings from the publication layers. The pilot requires the pinned P5 cache populated by acceptance. It writes a separate [annotated TEI](../knowledge/tei-profile.md#ai-correction-pilot) outside the delivery.

## Comparing SZD with a saved export

    uv run --locked python pipeline/szd_preflight.py --readback SZDKLA.xml SZDKLA.rdf

Use the TEI and RDF/XML files of the same version. The check compares publication identifiers, title, place, publisher and date for each record, alongside SHACL and search text checks. A successful comparison does not test the live search index.

## Local SZD staging preflight

    uv run --locked python pipeline/szd_preflight.py

The preflight builds the current Wiki-only TEI, checks its two schemas, PID and source invariants, and runs the local Stefan Zweig Digital data checker, German and English page transforms and the RDF transform. The evidence directory contains a single ingest file, `ingest/SZDKLA.xml`, and separate HTML, RDF and checksum reports. The default sibling checkouts are `SZD-split` and `ZIMLAB/szd`. Override them with `--szd` and `--www`. The report records the exact data-checker and presentation revisions used for the local transfer.
