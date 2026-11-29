# Review of the Wiki strand against the MediaWiki dump

Independent agent review of 29 November 2026. It asks whether the project has captured the data of the Klawiter Wiki completely and correctly. The review read the dump under `data/raw/` with its own parser (not the pipeline's), recounted the pages, and compared the generated artifacts as they stood in the working tree on that day (`data/output/klawiter.jsonld`, `docs/data/klawiter.json`, `docs/data/publications/`, `data/output/census-report.json`, `data/intermediate/02_encoding_fixed.csv`). Repository HEAD moved from df8ef27 to 54cc490 during the review. Neither commit touched the Wiki outputs read here, and the pipeline was not run. All judgements below are an agent's reading of the source text. They confirm nothing in the data and change no state.

The earlier [semantic source review](../semantic-source-review-2026-11-28.md) checked 18 recorded deviations on 13 pages. None of the findings below repeats one of those cases.

## Findings

Each finding names pages, the field, what the source says and what the data say, and how far the pattern reaches. Reach figures come from scripts that ran over all records. Sample figures come from reading the source text.

### 1. Page locators become extents

The flat `pageCount` is meant as numbered extent ([Data and model](../../knowledge/data.md#flat-compatibility-model)), and the documentation itself excludes a citation locator. The reader still falls back to a "p. N" locator where a page has no "Np." extent.

- 4183: the newspaper article appears on "p. 2", and `pageCount` is 2.
- 6795: an article in *Internationale Literatur* on "p. 143", and `pageCount` is 143.
- 7303: a poem in *Deutsche Dichtung* on "p. 135", and `pageCount` is 135.
- 7193: 699, from "p. 699" of the second listed item.
- Further confirmed contexts: 308 (7), 313 (15), 1400 (3), 1408 (217), 1661 (29), 1671 (234), 790 (128 from "pp. 128 and 201-202").
- Readings from other text: 4583 takes 1 from a URL fragment, 1140 takes 30 from the prose "25 or 30 pages", 2286 takes 8 from "No. 8", 7349 takes 78 from "P. 78 contains an autograph", 2088 takes 11 from the end of the range "pp. 10-11".

Reach: the evidence offsets show 339 values read directly after "p." and 8 after "pp.", 347 of 2,205 flat page counts (15.7%). The classification is mechanical. I read the passage of 18 of them, and every one was a locator.

### 2. Extents from a passage other than the described publication

On pages without a publication header, `find_page_count` takes the earliest extent anywhere in the text. That extent can belong to a reviewed book, a reprint or a later item.

- 2236 is the review article in *Die Zukunft*, pp. 311-312. `pageCount` 168 is the extent of the reviewed Verhaeren volume listed under "Review of".
- 1632: 443 belongs to a monograph further down the author page. The first item is a contribution, pp. 426-434.
- 1645: 390 belongs to *European of Yesterday* (1972). The first item is a review in the *TLS*, p. 1024.
- 6462: 176 belongs to a *Dostojewskij in Selbstzeugnissen* volume. The described publication is the 25-volume edition of 1921/1922.
- 150: 89 comes from the "Reprinted in" statement of 1927. The 1917 printing reads "89/(2)." without "p." and so gives the same number from its own passage.

Reach: not counted corpus-wide, because recognising the described passage needs reading. Taken together with finding 1, 10 of the 18 populated page counts in the sample are wrong.

### 3. Publication headers outside the supported grammar

The publication layer and Gate 1 recognise `'''[YYYY]` and `'''[ca. YYYY]` only. Every other bold year header in the dump stays unrecognised, and its block either vanishes or merges into the preceding publication.

| Header form in the source | Headers | Pages | Examples |
|---|---:|---:|---|
| year range `[1965-1966]` | 35 | 33 | 90, 94, 105, 1876, 2845, 2861 |
| year list `[1920/1925/1928]` | 12 | 11 | 9, 36, 783, 2506, 2549 |
| other forms (`[1965 and 1974]`, `[1927?]`, `[2000. Reprinted 2009]`, `[1900s]`, the typo `[1982}`) | 52 | 44 | 41, 194, 206, 289, 726 |
| year with copyright year `[1944, c. 1943]` | 4 | 4 | 388, 6493, 6676 |
| `[2000]` after a heading, missed on page 42 | 1 | 1 | 42 |

In all, 105 headers on 90 pages describe publications that the layer does not contain. The run excluded page 3757, whose year headers stand before locators and are excluded by a documented rule. It also excluded 268 unbracketed year lines on 17 pages, most of them dates inside contents lists, which I did not judge.

The consequences differ by position.

- On 46 pages every header has an unsupported form, so the page has no layer at all and its publications stay unseparated (90, 94, 98, 105, 113, 119, 1876, 2506 and others).
- On 23 pages the opening publication is lost and the layer begins with the second (9, 194, 289, 388, 565, 723, 726, 727, 742, 783, 914, 1915, 2184, 2549, 2845, 2861, 3430, 3438, 3472, 3503, 4516, 6493, 6676). Page 9, for example, loses Insel-Verlag, Leipzig, 1920–1928, the first edition of *Baumeister der Welt* in three volumes.
- A missed header after a recognised one merges into that one's block. On page 36 the block of `36-1959-b` runs on through `[1960/1964]: Deutscher Bücherbund, Düsseldorf`. Within the layer the attribution stays clean (finding 11), so the values of the absorbed block are lost and not misassigned.

In the segmentation sample, 18 of 20 pages split exactly as their headers and 2 (726, 2845) lose their opening publication.

### 4. Flat records that join two publications

Stage 03 takes year, publisher and extent from the first recognised publication. It still reads place and translator with the body patterns over the whole text. Where finding 3 removes the opening publication, the flat record therefore joins two publications.

- 9: place Leipzig (Insel-Verlag, 1920–1928) beside year 1936, publisher Reichner Verlag and extent 650.
- 6493: place Philadelphia (Jewish Publication Society, 1944) beside publisher Crown Publishers and year 1956.
- 6676: place Berlin from `[1927, c 1915]: Deutsche Buchgemeinschaft, Berlin` beside year 1955.
- 194, 388, 565, 723, 914, 2845, 3430, 4516 and others: place and translator from the missed block, the year from the next.

Reach: on all 23 pages of finding 3 that lose their opening publication, the evidence offsets put the flat place (on 13 also the translator) before the first recognised publication and year, publisher or extent inside it.

The same split operates where the first publication lacks a place. On 25 layer pages the flat place comes from a passage outside the first publication. I read all 25. About nine draw it from a wrong passage, and the others take the place of the first item's container, which follows the project's convention.

- 165: Wien from a citation of 2013, with year 1901.
- 1818: Beograd from a 1965 journal citation on a thesis page dated 1957.
- 1902: Weimar from the gloss "Goethe zwischen Karlsbad und Weimar", a title.
- 2613: Zürich from the `[2015]` header, year 2013.
- 4269: Tyresö (LLM) from the 2001 block. The first block, 1996, reads `[s.l.]`, so the correct value is a gap.
- Also 321, 2861, 3447 and 6676.

A milder form reaches 163 layer pages. The flat place is one component of the first publication's place statement, but not the place of its flat publisher. On 54 the flat place is New York beside Gottfried Bermann-Fischer Verlag, Stockholm, and on 4411 it is Berlin beside Insel-Verlag, Leipzig.

### 5. LLM values: verbatim, but not always the right thing

All 735 frozen LLM values were checked for occurrence. 728 occur in the page's own text as whole words after whitespace normalisation. The other seven join two names or publishers that occur separately (805, 806, 977, 1846, 1836, 1838, 2401). On layer pages 146 of 152 LLM values stand in the first publication's block. Tyresö on 4269 and Anja Kootz on 5110 stand in another block, and four translators on 760, 805, 977 and 1846 stand outside every block.

Verbatim occurrence does not establish the role. In the sample of 30 LLM values, 6 are wrong:

- 1811, 2965, 4704: the periodical's title becomes the publisher ("Prosvetena žena", "Volksfront / The People's Front", "Modern Age. A Conservative Review").
- 356: publisher "Acantilado / Quaderns Crema" belongs to the separate 2002 book. The flat year 1984 comes from the first item, a contribution in a collection.
- 2712: place "Planegg" is the postal address of an antiquarian bookseller (a "Postfach" line), not a place of publication.
- 6651: translator "Translator not indicated", a statement of absence taken as a name. It is the only such value in the corpus.

In the stratified sample a seventh case appears. On 7172 the publisher "Fischer Taschenbuch" is the series of a 1993 reprint, while the described publication is the 1911 article in the *Neue Freie Presse*.

Reach of the periodical class: 41 of the 258 LLM publishers stand in the source as an italic title directly after "in" (1701, 1811, 2014, 2963, 2964, 2965, 3225, 3226, 3251, 3254, 3255 and others). A few of these may be publishing houses that also issue a periodical, such as Büchergilde Gutenberg on 2031. The figure is therefore an upper bound.

### 6. The binding rule and the LLM fill disagree

On a page without a publication header, `statement_bindings` empties a place, publisher or translator that it cannot bind to the described publication. Stage 03b then fills empty fields from the cache without applying the same binding. On 121 records a rule gap and an LLM value stand side by side.

- 905: the imprint "(La Tour d'Aigues): Éditions de l'Aube, (1998)" yields an LLM place and a rule gap for the publisher.
- 187: "Translated by Airis Erme. … Tallinn: Athena, 1998" keeps the year by rule and the publisher Athena by LLM. Place and translator become gaps by rule.
- 529, the page of the local RDF pilot: "(Tallinn): Monokkel, 1999" keeps the publisher by LLM and gaps the place by rule.

Of the 13 rule gaps in the sample, 9 are correct (a newspaper article has no publisher, an exhibition no place). Two are wrong, place and translator on 187, where the statement is unambiguous and its year was kept. Two are debatable. On 278 and 443 the same convention that keeps the bracketed container place on similar pages (315, 1039) yields a gap. On 443 the year comes from the very bracket whose place was gapped.

### 7. Titles from page labels

Where the first line is a citation, stage 03 uses the page title, a documented rule (`NON_TITLE_CLASSES`). On article and hub pages the record's title then names the subject or carries a wiki disambiguator in place of the text's title.

- 2231: "Herzl, Theodor" for the essay "Erinnerung an Theodor Herzl".
- 7205: "Daudet, Philippe". 4411: "Gorki, Maxim / Forewords".
- 278, 315: "Scharlach (VIST)", "Die Liebe der Erika Ewald (VIST)".
- 5044: "Šachová novela / Slovak", while the text titles it *Šachová novela*.
- 4813: the page title's typo "Vingt-quatre heures de la vie vie d'une femme", while the text spells the title correctly.
- 7172: "Der Rhythmus von New York", while the text spells "Newyork".

Reach: 46 titles carry "(VIST)", 51 "(IS)", and up to 234 end in a " / X" suffix (not all of them disambiguators). In the work-hub sample 10 of 15 titles are of this kind. The rule is documented, so this finding concerns its effect. A reader of the record sees a subject heading where the text gives a title.

### 8. Explicit language statements left unread

`find_explicit_language` reads a "Language:" line only on films and only when it stands once. 28 pages name exactly one language and carry no language code.

- 18 dramatic readings, which the rule does not reach. 4813 reads "Language: French".
- 7 films that repeat the same line for two productions, such as 4460 "Language: Spanish".
- 3 films whose label the map does not hold: "Mandarin" (4722), "Chechen" (4473, a Czechoslovak production of 1984, so the label may itself be a slip in the source), and "Bulgarian [Also available in …]" (4444).

148 pages name several category languages and carry one flat code. That is correct for work hubs, where the code describes the first publication. On South Slavic pages such as 435, 6047 and 6065, `hr` is chosen among Bosnian, Croatian, Serbian and Serbo-Croatian, a choice the source does not decide. The project already records this as an open question. "Aramaic" on one page has no code.

### 9. The wiki's main page as a dated record

Page 6415, the main page "Stefan Zweig Bibliography", is a namespace-0 content record of kind `undetermined`. It carries year 1930, read from the compiler's life dates under his memorial portrait. One page is affected, but it is the most visible one.

### 10. Encoding and text fidelity

The text survives the pipeline nearly intact. The remaining deviations are small and should be documented.

- No flat or layer value carries mojibake or a replacement character, apart from the source-borne damage on 7432 (the only current text whose bytes hold U+FFFD).
- The stage 02 text equals my direct UTF-8 decoding of the dump on 4,736 of 4,758 main-namespace pages. 15 pages differ by decoded HTML entities (`&nbsp;`, `&#91;`, `&#93;`). On 7 pages (4731, 4732, 4745, 4748, 4755, 4775, 4847) stage 02 deletes a stray Arabic kasra (U+0650) that the source places before a Latin letter, as in "[ِAbu Dhabi]". The deletion is harmless, but [Pipeline architecture](../../knowledge/pipeline-architecture.md#extraction-and-encoding) says deliberately present characters stay unchanged.
- Because of the entity decoding, the publication slice offsets and hashes are offsets into the stage 02 text and not into the dump bytes. 3,273 of 3,274 slice hashes reproduce from the dump in its quote-escaped form. On page 42 the preceding `&#91;…&#93;` shifts the second slice by eight characters.
- The source writes ũ for ü in 36 words (Wũrzburg, Zũrich, Mũnchen, fũr). Three place values carry it verbatim: 54 `Zũrich` in the layer, and the flat places 6934 `Wũrzburg` and 7437 `Ürũmchi`. These are faithful to the source, but they split place facets and reconciliation.
- 4460 reduces "México D.F." to the place "México", which reads as the country.
- About eight extents of the form "(40)p." count unnumbered pages as `numbered` (36, 156, 277, 279, 401). On `36-1997-a` the two-volume notation "575/(1) & 469/(7)/(6)p." yields `numbered: 6`.

The label-to-code pairs of all records were listed and match the IANA subtags, including `sh` for Serbo-Croatian and `ro` for Rumanian and Moldavian. The sample showed no year taken from a title or a life span, apart from page 6415.

### 11. Census and attribution hold

The record census holds when recounted from the dump without the pipeline's code.

- The page table holds 6,725 current pages (namespace 0: 6,296, category: 420, the rest 9). The JSON-LD has 6,725 distinct source pages without duplicates or additions.
- 1,546 pages carry the redirect flag, and every one of them has a `#REDIRECT` text. The 1,538 redirects of the outputs are these minus the eight pages restored from before a Redirect fixer overwrite (35, 279, 793, 2816, 2817, 4248, 4428, 5839), whose frontend `sourceTextId` is the restored human revision.
- Four current pages have no text body (2365, 2979, 5356, 7625), as documented.
- The frontend holds 5,187 records, all non-redirect pages plus the eight restored ones, with no duplicates. Every other `sourceTextId` equals the text address of `page_latest`. All 1,666 publication files belong to frontend records.
- All 4,424 regex years, 1,805 of 1,808 regex publishers and 3,494 of 3,510 regex places occur verbatim in their page text. The one of the other 16 places I read in the source, 271, is a documented normalisation (Moskau to Moskva), and the values of the rest (Moskva, Praha, Wien) suggest the same without my having read them. The 3 publishers keep a bracket gloss beside an Arabic or Czech name. LLM occurrence is reported under finding 5.
- Within the publication layer, 98,486 located value spans were tested against their publication's block, from its header to the next header. Only 120 lie outside, and all are language values read from a section heading above the block, which is legitimate.

## Error rates by stratum

Sample drawn with `random.Random(20261129)` from main-namespace records with text, 15 pages per page function. "Other" combines `other` and `undetermined`. Each page was judged on year, place, publisher, extent, translator and language code, 90 judgements per stratum. A gap counts as an error only where the source holds a value for the described publication. Titles are reported apart, because the page-title rule is documented.

| Stratum | Pages | Field judgements | Wrong | Debatable | Rate | Worst field |
|---|---:|---:|---:|---:|---:|---|
| Edition page | 15 | 90 | 8 | 0 | 8.9% | extent, 5 of 15 |
| Work hub | 15 | 90 | 5 | 1 | 5.6–6.7% | extent, 4 of 15 |
| Author page | 15 | 90 | 3 | 0 | 3.3% | extent, 2 of 15 |
| Other and undetermined | 15 | 90 | 4 | 1 | 4.4–5.6% | language code, 2 of 15 |
| All | 60 | 360 | 20 | 2 | 5.6–6.1% | extent, 11 of 60 |

- Extent alone: 11 of 60 pages wrong, and 10 of the 18 populated values in the sample wrong.
- Titles: 1 edition page, 10 work hubs and 2 other pages carry a page label or its typo instead of the text's title. Author pages keep the author name by design and were not judged.
- LLM values, separate sample of 30: 6 wrong (20%). With the 7 LLM values of the stratified sample, 7 of 37.
- Rule gaps: 13 judged, 9 correct, 2 wrong, 2 debatable.
- Segmentation, separate sample of 20 pages with three or more publications: 18 split exactly as the source. The 2 others lose their opening publication.

Limits of these rates: 15 pages per stratum give wide intervals. One more error per stratum moves its rate by about 1.1 percentage points, and the 95% interval for 5 of 90 runs roughly from 2% to 13%. The strata are not weighted by their size in the corpus. Extent errors concentrate on article and hub pages, so the corpus rate for extent depends on the mix. The automatic count of 15.7% locator extents is a lower bound for that field.

## What was not checked

- Corpus-wide counts of extents and places from a wrong passage (finding 2, and finding 4 beyond its listed pages). These need reading, so only sample rates exist.
- Translation statements, contributions and credits of the publication layer, beyond the block attribution test.
- Whether the source itself is right. A faithful value from a source slip ("Chechen", "Wũrzburg", "Iinsel-Verlag") was judged correct as extraction.
- Historical revisions, the archive table and the ten withheld Redirect fixer cases.
- Years taken from titles, corpus-wide. None appeared in the sample, and a life-span search found only page 6415.
- Language selection on South Slavic pages, which the source does not settle.
- No test, validator or pipeline stage was run, and no print data were read.

## Recommendations, ordered by effect

1. Drop the "p. N" and "pp. N" fallback of `find_page_count` and bind the extent to the first statement on headerless pages (`pipeline/lib/patterns.py`, `find_page_count` and `PAGE_COUNT_PATTERNS`). This turns about 350 wrong extents into honest gaps and removes the extents from later passages (findings 1 and 2).
2. Scope the flat place and translator to the first publication, as year, publisher and extent already are (`pipeline/03_parse_entries.py`, the call of `first_publication_fields`, and `pipeline/lib/publications.py`, `first_publication_fields`). This removes the joined records of finding 4.
3. Widen the header grammar to ranges, year lists, "and", "?", "Reprinted", copyright years, decades and the `}` typo (`EDITION_YEAR_PREFIX` in `pipeline/lib/patterns.py`, `EDITION_HEADER_RE` in `pipeline/lib/editions.py`). This reaches 105 headers on 90 pages. It changes the ratified Gate 1 corpus, its identifiers and selectors, so it needs an operator decision before implementation (finding 3).
4. Give stage 03b the checks stage 03 applies (`pipeline/03b_llm_enrich.py`, the acceptance after `occurs_in_source`). It should refuse a publisher that the source sets as a periodical title after "in", refuse statements of absence, and apply `statement_bindings` to place, publisher and translator. This reaches at most 41 publishers, 1 translator, and the 121 records of finding 6.
5. Read an explicit language line also on dramatic readings and when one language is repeated, and add "Mandarin" to the map (`find_explicit_language` in `pipeline/lib/patterns.py`, with the rule in [Data and model](../../knowledge/data.md#flat-compatibility-model)). This reaches 28 pages.
6. Treat page 6415 as a structure page in `pipeline/lib/page_kinds.py` and give it no year.
7. Document the entity decoding and the kasra deletion of stage 02 (`pipeline/02_fix_encoding.py`), and state that slice offsets refer to the stage 02 text.
8. Read "(N)p." as unnumbered extent, and read multi-volume notations joined by "&" per volume (`_page_count` in `pipeline/lib/editions.py` and the extent reader of `pipeline/lib/publications.py`).
