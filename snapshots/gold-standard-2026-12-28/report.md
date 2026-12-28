# First measurement, 2026-12-28

Two LLM agent readings of 200 pages, made without sight of the export, against the export delivered to Stefan Zweig Digital. The rules stand in [the protocol](protocol.md), the settled cases with their reasons in `adjudication.json`, all counts in `rates.json`. The coordinating LLM agent settled the cases at the source text and knew the export while doing so. No person has checked a reading yet, so these figures are proposals and no gold standard.

## Result for the bibliography

Weighted over the five strata of the random sample, with a 95 % interval from resampling whole pages:

| Question | Share of recorded values | Interval |
|---|---:|---|
| Wrong or attached to the wrong publication | 0.8 % | 0.2 to 1.6 % |
| Page label instead of the title | 0.8 % | 0.2 to 1.5 % |
| Open to more than one reading of the rules | 0.6 % | 0.2 to 1.0 % |

About 8 % (5 to 11 %) of the values the source gives for a recorded publication are missing or incomplete.

Both readings found no wrong year, place, language or extent in the random sample. For each of these fields the interval still allows an error rate of about 3 to 5 %.

## The largest gap

Pages of secondary literature sorted by author keep the author as a person and the text of the entry, but mostly no publication. Of 39 such pages that describe a publication, 36 have no record. The stratum makes up about a quarter of the bibliography. Outside it, 5 of 99 pages that describe a publication have none.

## Kinds of errors

- A statement of another publication on the same page: publisher of a reprint (`2352.1`) or of a discussed novel (`7007.1`), editor of a reprint (`6427.1`) or of the series (`2141.1`), edition of a later online version (`405.1`), translator of the version a book was made from (`824.4`).
- First printing misspelt in the source as `lst edition`, so that the second was taken (`4321.1`, `4321.2`).
- Year or place left inside the publisher (`5308.1`, `2860.1`).
- Page label as title, with the subject in front or a disambiguator behind (`2993.1`, `7255.1`).

## Kinds of gaps

- `Licensed edition` and `Special edition` are not recorded as edition.
- `Edited from Zweig's literary remains ... by` is not recognised as an editor.
- Place, publisher or editor of the volume a single text stands in (`7347.1`, `591.1`).
- A place in brackets after a journal or a short title (`2887.1`, `1509.1`).
- Several translators, of whom only the first is recorded (`405.1`, `4395.1`).
- Roman and unnumbered pages (`xii/268p.` as 268).

Four pages that only refer to another page carry a record of title and language (`1554`, `5859`, `5925`, `6162`).

## Limits

- The readers agree almost everywhere. They are instances of the same LLM, so a shared misreading stays invisible until a person reads pages without help.
- The guide left cases open that both readers named: lists of articles without numbers, reprints in anthologies, an edition statement beside a list of printings. On such list pages only the first article counts, so the number of unrecorded publications is higher than the number of pages.
- Pages used in development are excluded. Their quality may be better than measured here.
- One value of the comparison was first judged wrong by the coordinating agent and corrected on a second look (`6855.1`).
