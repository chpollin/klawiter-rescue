# Protocol of the measurement

Fixed on 2026-12-28 before any drawn page was read. The measurement answers how often a value of the export is wrong, missing or attached to the wrong publication. It reaches from the source text kept in the TEI to the fields made from it. It does not test whether Klawiter was right.

## Samples

`pipeline/gold_standard.py draw` drew them from the export delivered to Stefan Zweig Digital, whose hash stands in `sample.json`.

- Random: 150 pages from five strata by category, in proportion to their size with at least twelve pages each. Rates for the bibliography weight the strata by `frame`.
- Hard: ten pages for each of five properties that led earlier reviews to errors. They show kinds of errors and are never counted into a rate for the bibliography.
- Sealed: 150 further pages drawn like the random sample. Nobody reads them, and no rule is written or checked with them, until the corrections are finished. Then they measure the result once.

Pages that tests, snapshots, pipeline code or the reading of 2026-12-28 name are excluded. The search for them takes page numbers generously, so it also excludes some untouched pages. Pages above 20,000 characters lie outside the frame.

## Readings

Two LLM agents, A and B, read every page of the random and hard samples from packets that hold only the source text. They see neither the export nor each other, and follow [the reading guide](reading-guide.md). Several instances share one reading. Both readings come from the same LLM, and rules of the pipeline were developed with LLM agents too, so a shared error can stay hidden. Agreement is therefore evidence and no proof.

## Comparison

1. The program rejects a value that does not stand in the cited line.
2. A defect counts where both readers find the same one. Where the readers disagree with each other, the case goes to the operator.
3. The operator also checks a random part of the cases where readers and export agree, and reads part of the pages without seeing any reading, so that the error of the reading itself becomes visible.
4. Every rate is given with a 95 % Wilson interval, by field.

Readings are proposals of LLM agents. They confirm no value, and only the operator's decision makes a page part of the gold standard. No value of the data changes before the comparison is finished.
