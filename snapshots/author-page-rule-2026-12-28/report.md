# Publications on the pages of secondary literature, 2026-12-28

The [first measurement](../gold-standard-2026-12-28/report.md) named the largest gap of the bibliography. Pages of secondary literature sorted by author kept their text and their author but had mostly no publication. `pipeline/lib/citations.py` now reads the plain citations on these pages.

## Procedure

1. 100 of the 891 pages without a publication were drawn before the rule was written (`held-out.json`) and not looked at while it was developed on the others.
2. Two LLM agents read the 100 pages from the source text alone, without the data, the rule or each other, following [the reading guide](reading-guide.md).
3. The data built with the finished rule were compared with both readings. This is `first-comparison.json`, made with `lib/citations.py` in the version whose SHA-256 begins with `94a5e97e`.
4. The errors it showed were corrected as general rules, checked on the development pages, and the comparison was repeated (`after-corrections.json`).

Only the third step measures the rule on unseen pages. The fourth is optimistic, because the corrections were found on the same 100 pages. The next independent test is the sealed sample of the first measurement.

## Result

Shares with a 95 % interval from resampling whole pages:

| Question | Before | First comparison, unseen pages | After the corrections |
|---|---:|---:|---:|
| Publications of the readings that are missing | 100 % | 9.8 % (5.0 to 14.7) | 6.9 % (3.0 to 10.6) |
| Wrong values among the recorded ones | none recorded | 1.5 % (0.5 to 2.4) | 0.4 % (0.1 to 0.7) |
| Stated values that are missing or incomplete | not applicable | 6.5 % (4.4 to 8.5) | 3.8 % (1.6 to 6.0) |

The compared values are title, year, place, publisher, language, persons and the journal or volume with issue and pages. Contents lists were not part of the readings, see below.

A value counts as wrong where both readings give another one or none. Four records of the first comparison were not paired with a reading and are not in these shares. Two on page 2286 had swallowed the following citation, one on page 2208 mixed a text with its corrected reprint, and one on page 2308 is a work by others that both readers left out. A fifth, on page 2208, is correct but has neither year nor place to pair it by.

## Effect on the whole bibliography

- 911 pages have publications for the first time, 1,865 in all.
- Every publication that existed before is unchanged, and no page of another kind changed in any value. The comparison covered all publications and all records.
- On these pages the flat record now takes year, place, publisher, translator and extent from the first publication. This closed 276 gaps the binding rule had left. It had often taken them from the book a review discusses, for example the publisher of the reviewed edition on pages 2001, 2108 and 2124.

## An error the comparison did not show

The invariant tests of the repository found that contents lists on these pages were attached to the wrong book. Between two cited books can stand a third that the rule does not read, and its contents went to the book before it. A list could also run on into the next citation. On the development pages this concerned about a tenth of the listed contributions. A contents list now belongs only to the citation directly before it and ends with its block. The remaining lists were checked by these tests and by looking at every page where the correction removed an item, not by independent readings.

## What stays open

- Citations without quotation marks, italics or a volume are not read, for example a title followed only by `See:` and an address (pages 2471, 2634).
- A contents list whose book is not read has no publication and is missing.
- Page 2286 is written without markup and is read only in part.
- A volume with its own wiki page often names no place in the citation. The gap is right for the citation, and the place stands on the page of the volume.
- Pages with categories in several languages give no language to a citation.
- Both readers are instances of the same LLM. No person has checked a reading, so the shares are proposals.
