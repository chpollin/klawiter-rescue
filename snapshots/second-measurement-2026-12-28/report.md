# Second measurement, 2026-12-28

Two LLM agent readings of 150 pages against the export that corrects the errors of the [closing measurement](../closing-measurement-2026-12-28/report.md). The pages were drawn anew from the export (`sample.json`, part `sealed`) before anyone read them, and none of them belongs to an earlier sample, a test or a review. The rules stand in [the protocol](../gold-standard-2026-12-28/protocol.md) and [the reading guide](../gold-standard-2026-12-28/reading-guide.md). The parts `random` and `hard` of the same sample are unread and can serve a later measurement.

The coordinating LLM agent, who also wrote the corrections, settled the 41 cases in which the readers disagreed or differed from the export, at the source text and with sight of the export. It applied the decisions of the closing measurement where the same kind of case came up. The verdicts with their reasons stand in `adjudication.json`, all counts in `rates.json`. No person has checked a reading. The figures are proposals and no gold standard.

## Result for the bibliography

Shares weighted over the five strata, with a 95 % interval from resampling whole pages.

| Question | Closing measurement | Second measurement |
|---|---:|---:|
| Wrong or attached to the wrong publication | 0.9 % (0.4 to 1.5) | 0.6 % (0.1 to 1.2) |
| Page label instead of the title | 1.0 % (0.4 to 1.7) | none found in 166 titles |
| Open to more than one reading of the rules | 0.8 % (0.2 to 1.5) | 0.6 % (0.2 to 1.2) |
| Missing or incomplete, of the values the source gives | 3.8 % (2.4 to 5.4) | 2.4 % (1.3 to 3.7) |
| Pages that describe a publication and have no record | 7 of 137 | 2 of 137 |

The labels in place of titles are gone. The other shares are lower as well, but their intervals overlap, so the difference may be due to the draw.

## Wrong values

- `4019.1`, year. 1932 is the date of the manuscript, the text was printed in 2016.
- `4920.1`, place. "Missionary Skills" is the English name of a website, the place is Kuwait.
- `5734.1`, translator and extent. Both belong to the novel a publisher's advertisement announces.
- `5188.1`, editor. Zweig edited a book named in the contents.

These values were left as they are, because a correction would again change the file after its measurement.

## Gaps

- Place in brackets after a collection (`1501.1`, `1508.1`, `5535.1`, `472.1`), and the place that stands only in the name of a university (`2131.1`).
- Extent in leaves (`2131.1`, `6557.1`) or in volumes (`141.1`, `286.2`).
- Translators named in a sentence of its own or with the languages between the words (`2213.1`, `6630.1`, `6632.1`, `5535.1`, `3262.1`), and the second of two (`5202.1`).
- Editors named with an occasion or together with other roles (`7326.1`, `7453.1`, `2017.1`).
- A publisher named in a sentence of its own (`4920.1`), an edition whose wording the source misprints (`286.2`), and the second language of a page or reprint (`1967.1`, `3262.1`).
- Pages without a record: `3166` and `1989`. On five more pages a publication is missing beside recorded ones: three on `302`, two on `2873`, and one each on `2631`, `7014` and `1705`.

The readers follow the rule that a page without headers or numbers holds one record. The export has more publications on nine such pages (`1705`, `1967`, `1610`, `2638`, `3363`, `4031`, `6932`, `6956`, `7014`). Whether each of them is right was not measured.

## A change after the readings

The export of the draw had lost 84 identifiers that are in production. They belong to pages that name a text and refer to another page for it, and a new rule had taken their record away. The comparison with the file in production showed this after the readings were compared. The rule is withdrawn, because identifiers in production stay, and because the operator has not decided whether such pages keep a record. `pipeline/export_tei.py` now stops when a registered identifier is missing. No value of any other page changed, and the comparison with the export after that change (`--later-export`, LF SHA-256 `d6e8e8fc67845cdaa791d96c0b011ff24489775ee39ae19d612ba9d4c84afe4f`) gives the same rates. On the sample, `5722`, `5937` and `5941` now have a record again although they only refer, as `7391` had before. `4624` describes a film and has a record too.

## Limits

- The shares cover publications that the export and both readings have. The missing and the additional publications named above stand beside them, not in them. 50 pages were outside the frame of the draw, because they have no text or a very long one (`outsideFrame` in `sample.json`).
- Both readers are instances of the same LLM, and the rules were developed with LLM agents too. An error they share stays invisible until a person reads pages without help.
- The measurement asks whether the export says what Klawiter wrote. It does not ask whether Klawiter was right.
- For single fields the numbers are small. Of 17 editors one is wrong, which allows a rate between 1 and 27 %.
