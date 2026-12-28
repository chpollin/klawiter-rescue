# Closing measurement, 2026-12-28

Two LLM agent readings of the 150 sealed pages against the export of the same day (LF SHA-256 `5d21d138e5580bfaa268dbfc6b23d55d448916ece7f7b7b6bc3120a60fc7d84e`), which goes to Stefan Zweig Digital unchanged. The rules stand in [the protocol](../gold-standard-2026-12-28/protocol.md) and [the reading guide](../gold-standard-2026-12-28/reading-guide.md). No sealed page was printed or read while rules were written. The export was fixed before the first page was read, and no value of it was changed afterwards.

The coordinating LLM agent settled the cases in which the readers disagreed or differed from the export, at the source text and with sight of the export. The verdicts with their reasons stand in `adjudication.json`, all counts in `rates.json`. No person has checked a reading. The figures are therefore proposals and no gold standard.

## Result for the bibliography

Shares weighted over the five strata, with a 95 % interval from resampling whole pages. The [first measurement](../gold-standard-2026-12-28/report.md) used other pages drawn by the same rule from the export of 24 December.

| Question | First measurement | Closing measurement |
|---|---:|---:|
| Wrong or attached to the wrong publication | 0.8 % (0.2 to 1.6) | 0.9 % (0.4 to 1.5) |
| Page label instead of the title | 0.8 % (0.2 to 1.5) | 1.0 % (0.4 to 1.7) |
| Open to more than one reading of the rules | 0.6 % (0.2 to 1.0) | 0.8 % (0.2 to 1.5) |
| Missing or incomplete, of the values the source gives | 8.0 % (5.2 to 10.7) | 3.8 % (2.4 to 5.4) |
| Pages that describe a publication and have no record | 41 of 138 | 7 of 137 |

The gaps have halved, and pages of secondary literature by author now have their publications (37 of 40, against 3 of 39). The share of wrong values has not changed measurably. It was low before, and the export now holds many more values. No wrong year, extent, publisher, editor or language was found. For each of these fields the interval still allows a rate between 2.5 and 13 %, which is widest where few pages state the field.

## Wrong values

- Edition of a later printing or of the original (`92.1`, `474.1`, `6369.1`).
- Place of a journal named for the original text (`6423.1`, `4420.1`), or of the second of two printings in one bracket (`479.1`).
- Translator of the reviewed book on a page that lists Zweig's reviews (`6732.1`, `3547.1`).
- A line about the programme as title (`2070.1`).

## Gaps

- Pages without a record: `2491`, `1067`, `7170`, `2104`, `5981`, `4744` and `2835`. Most are a single article in a newspaper or on a website. On `3123` the first of two publications is missing.
- Place in brackets after a book or journal (`4327.1`, `512.1`, `1155.1`, `2680.1`, `4580.1`, `7442.1`), or a second place after a slash (`5664.1`, `7335.1`, `7151.1`).
- `First edition` and `2nd ed.` after the series or the extent (`4293.1`, `4293.2`, `4902.1`), `Braille edition` (`264.2`).
- Language where the page has categories in several languages (`1949.1` to `1949.4`).
- Translators named per volume or with initials (`92.1`, `1796.1`, `5832.1`), editors named inside a longer sentence (`2932.1`, `169.1`, `5550.1`).

The readers follow the rule that a page without headers or numbers holds one record. The export has more publications on five such pages (`2447`, `2222`, `1978`, `3638`, `6330`), and they are real. Four pages that only refer to another page still have a record (`2662`, `5894`, `5923`, `819`), and so have three pages about operas and films (`4510`, `4585`, `4824`).

## Corrected before the measurement

The kinds of gaps the [report on the corrections](../publication-readings-2026-12-28/report.md) had left open, each tested on real pages in `tests/test_publication_readings.py`:

- misspelt credits (`Translaetd by`), credits with an article or a second person, names with initials, brackets or an opening quote, and every person of an enumeration
- extents without `p` (`192/(3).`), with a point before the unit, and unnumbered pages (`(2) p.`)
- an imprint with two spaces before the place
- statements of a later edition under `Subsequent editions`, which no longer reach the first one
- a list that begins with the publication itself (`2791.1`)

No identifier changed.

## Do the readings find errors at all

`gold_standard.py probe` put single errors into the export of 24 December on the pages of the first random sample, only where the comparison had held a value as settled, and counted how many came up.

| Error put in | Shown |
|---|---:|
| Record removed | 186 of 186 |
| Value added | 200 of 200 |
| Value removed | 200 of 200 |
| Value replaced, mostly by one of the same page | 194 of 200 |

The six that stayed hidden are titles that contain one another, such as `Balzac` and `Balzac. Eine Biographie`. The probe tests the comparison with the readings. It does not show how often both readers misread a page in the same way.

## Limits

- Both readers are instances of the same LLM, and the rules were developed with LLM agents too. An error they share stays invisible until a person reads pages without help.
- The measurement asks whether the export says what Klawiter wrote. It does not ask whether Klawiter was right.
- The sealed pages are open now. They can test later rules only as known cases, and a further measurement needs pages drawn anew.
