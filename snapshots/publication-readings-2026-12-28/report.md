# Readings corrected after the first measurement, 2026-12-28

The [first measurement](../gold-standard-2026-12-28/report.md) and the [rule for the pages of secondary literature](../author-page-rule-2026-12-28/report.md) named kinds of errors and gaps. This report says what was corrected and how the export compares with the same two readings afterwards. The rules were corrected with these readings in view, so the comparison shows progress and is no independent measurement. The 150 sealed pages were not opened.

## Corrected

- Publisher and place come together from the publication's own first imprint. A publisher or place of a reviewed, discussed or reprinted book is no longer taken.
- A title that the page label cut short is read in full from the entry.
- `Licensed edition` and `Special edition` are read as an edition, and `lst edition` as the first.
- A credit that lists several people gives one credit per person.
- A place in brackets after a periodical belongs to the periodical.
- The extent keeps the notation of the source with its prefatory and unnumbered pages.
- The newspaper of a review printed under a book is no longer the host of the book (pages 1642 and 3009). The comparison itself found this case.
- Links to the work index name the LLM agents that proposed them (`#app-agents`). They had named the language model that filled gaps.

## Comparison with the same readings

Counts of values on the 150 pages of the random sample, where both readings agree. `gold_standard.py compare` produced them, and no case was settled by hand afterwards.

| Export against the readings | Delivered on 24 December | This state |
|---|---:|---:|
| Same value | 752 | 992 |
| Missing | 56 | 35 |
| Incomplete | 7 | 6 |
| Different wording | 21 | 9 |
| Different value | 10 | 10 |
| Value the readings do not give | 5 | 3 |
| Pages with a publication in both readings and none in the export | 41 | 6 |

The two columns do not cover the same publications, because this state holds more of them. Most of the remaining differing values are page labels in place of a title and questions of which edition a list of printings describes.

## Left open

Each case needs a rule of its own for one or few pages, or a decision about the reading:

- Page `5121` counts two volumes in one extent, `824.4` names the translators of the version it was made from, `6427.1` the editor of a reprint, `3217.1` a page locator as extent.
- Four pages only refer to another page and still have a record (`1554`, `5859`, `5925`, `6162`).
- Pages with categories in several languages give no language to a publication.
- Seven differing titles are the label of a page about a person.

The closing measurement with the sealed pages is still to be made. It runs once.
