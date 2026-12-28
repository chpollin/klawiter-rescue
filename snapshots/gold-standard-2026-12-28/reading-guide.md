# Reading guide

You read entries of Randolph J. Klawiter's Stefan Zweig bibliography and write down which publications each page describes. Record what the source says, also where it looks mistaken. Do not correct, complete or look anything up.

## Input

A packet holds pages. `T` is the page title, `C` the categories, every further line of the source starts with its number. Typing errors are part of the source.

## What counts as a publication

- `record`: a publication the page itself describes. A block opened by a header such as `[1952]: S. Fischer Verlag, Frankfurt am Main` is one record. A numbered item such as `[2]. 1948. "Vorwort" in ...` is one record. A page without headers or numbers has one record, the publication described first. The country or city of a bracket after a header belongs to it.
- `later`: a further edition or reprint named inside another record that has its own publisher, its own place or its own page count. Give only year, place, publisher and pages. A mere list of printings (`*2nd edition. 4,000 copies. 1943`) gives no `later`.
- Not listed: contents of a volume, works discussed in a review, `See` and `See also` references, collections in which a single text also stands (`Essays [Leipzig, 1990], No. 9`), online copies.
- A page that describes no publication (an exhibition, a film, a mere list of references) has an empty list `items`.

## Fields of a record

Copy every value exactly as it stands, without the final comma or full stop. A field stays out if the source gives nothing for this record. Leaving it out is a statement: the source does not say it.

- `title`: title of the described publication or, for an article or a single text, the title of that text. Without quotation marks, without the German original title in brackets. If the text gives no title and the page title names the work, use `T`.
- `year`: year of publication. The first year where a header gives several.
- `place`: each place separately.
- `publisher`: each publisher separately. For an article in a newspaper or journal only if the source names a publishing house, never the name of the newspaper.
- `translator`: each person who translated this publication separately, also `Foreword translated by`. Not the translator of a book under review.
- `editor`: each person after `Edited by` separately, for this publication or the volume it stands in.
- `edition`: the edition statement of this record, such as `3rd edition` or `New special edition`. Where a record lists its printings, the first one. Never the statement of another edition.
- `pages`: the extent of the whole publication, such as `493p.` or `394/(7)p.`. Never a range such as `pp. 9-22`.
- `language`: the language of the publication, from the categories or the text.

A value that stands before the records and holds for all of them, such as a translator in the first line, belongs to each record.

## Output

One JSON file per packet, a list with one object per page, in the order of the packet:

```json
[
 {"page": "884",
  "items": [
   {"kind": "record", "title": ["De wereld van gisteren", 3], "year": ["1948", 1],
    "place": [["Amsterdam", 1]], "publisher": [["Uitgeverij Allert de Lange", 1]],
    "translator": [["F[rederik] W[ilhelm] van Heerikhuizen", 3]],
    "pages": ["532p.", 3], "language": ["Dutch", "C"], "unsure": []}
  ],
  "note": ""}
]
```

- Every value is a pair of the text and the number of the line it stands in, or `"T"` or `"C"`. `title`, `year`, `edition`, `pages` and `language` hold one pair, the other fields a list of pairs.
- `unsure` names the fields where the source allows more than one reading. `note` says in a few words why, and stays empty otherwise.
