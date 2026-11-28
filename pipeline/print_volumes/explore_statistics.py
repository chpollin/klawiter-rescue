"""Aggregate Klawiter's local wiki and print outputs and render the same measures.

Run after the wiki and print builds with uv run --locked --group analysis
python pipeline/print_volumes/explore_statistics.py --output DIRECTORY.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from collections.abc import Hashable, Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from _common import PROJECT_ROOT, REPORT_DIR
from _fields import summary
from p07b_overlap import _jsonl, _wiki_target
from p08_field_check import CLAIMS, FLAT, _entries, compare_corpus

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure
    from pandas import DataFrame

FIELDS = {
    "year": "Jahr",
    "location": "Ort",
    "publisher": "Verlag",
    "pageCount": "Umfang",
    "translator": "Übersetzerangabe",
}
BOOK_FIELDS = ("year", "location", "publisher", "pageCount")
LANGUAGES = {
    "de": "Deutsch",
    "zh": "Chinesisch",
    "es": "Spanisch",
    "fr": "Französisch",
    "en": "Englisch",
    "bg": "Bulgarisch",
    "sq": "Albanisch",
    "ar": "Arabisch",
}
PERIODS = ("Vor 1920", "1920-1949", "1950-1979", "1980-1999", "Ab 2000", "Unbekannt")
BOOK_PERIODS = ("Vor 1950", "1950-1979", "1980-1999", "Ab 2000", "Unbekannt")
EXTENT_EDGES = (1, 16, 32, 64, 128, 256, 512, 1024, 2048)
VOLUMES = {"I": "Hauptband", "A1": "Addendum I", "A2": "Addendum II"}
PAIR_FIELDS = {
    "place": "Ort",
    "publisher": "Verlag",
    "translator": "Übersetzerangabe",
    "extent": "Umfang",
}
OUTCOMES = {
    "agree": "Übereinstimmung",
    "differ": "Abweichung",
    "wiki_only": "Nur Wiki",
    "print_only": "Nur Druck",
    "both_missing": "Beidseitig leer",
}
ROUTES = (
    "Textähnlichkeit",
    "Feldabgleich",
    "Nur Titel und Jahr",
    "Kein Vorschlag",
    "Ausgenommen",
)
WIKI_SOURCE = FLAT.relative_to(PROJECT_ROOT).as_posix()
RECORD_SOURCE = "data/print/derived/records/entries-*.jsonl"
PAIR_SOURCE = "p08_field_check.compare_corpus"
OVERLAP_SOURCE = "data/print/derived/reports/p07b_overlap.json"
BLUE = "#365b87"
GREEN = "#087b6d"
ORANGE = "#a44a2a"
GOLD = "#dbab46"
LIGHT = "#dbdfe1"


@dataclass(frozen=True)
class Metric:
    view: str
    group: str
    category: str
    unit: str
    statistic: str
    numerator: int | None
    denominator: int
    value: float | None
    source: str
    field: str = ""


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _shares(
    view: str,
    group: str,
    unit: str,
    source: str,
    counts: Mapping[Hashable, int],
    denominator: int,
    *,
    field: str = "",
) -> Iterator[Metric]:
    for key, count in counts.items():
        if not 0 <= count <= denominator:
            raise ValueError(
                f"Invalid count for {view}/{group}/{key}: {count}/{denominator}"
            )
        yield Metric(
            view,
            group,
            str(key),
            unit,
            "share",
            count,
            denominator,
            count / denominator if denominator else None,
            source,
            field,
        )


def _counts(
    view: str,
    group: str,
    unit: str,
    source: str,
    observations: Iterable[Hashable],
    categories: Iterable[Hashable] = (),
) -> Iterator[Metric]:
    counter = Counter(observations)
    counts = dict.fromkeys(categories, 0)
    counts.update(counter)
    yield from _shares(view, group, unit, source, counts, counter.total())


def _positive_int(value: object) -> bool:
    return type(value) is int and value > 0


def _period(value: object, *, combine_early: bool = False) -> str:
    if not _positive_int(value):
        return "Unbekannt"
    if value < 1950 and combine_early:
        return "Vor 1950"
    for end, label in zip((1919, 1949, 1979, 1999), PERIODS[:4], strict=True):
        if value <= end:
            return label
    return "Ab 2000"


def _language(value: object) -> str:
    return LANGUAGES.get(value, "Weitere") if value else "Unbekannt"


def _mask(*values: object) -> str:
    return "".join("1" if value else "0" for value in values)


def _extent_bins() -> tuple[str, ...]:
    return tuple(
        f"{start}-{end - 1}"
        for start, end in zip(EXTENT_EDGES, EXTENT_EDGES[1:], strict=False)
    ) + (f"Ab {EXTENT_EDGES[-1]}",)


def _extent_bin(value: int) -> str:
    return next(
        (
            f"{start}-{end - 1}"
            for start, end in zip(EXTENT_EDGES, EXTENT_EDGES[1:], strict=False)
            if start <= value < end
        ),
        f"Ab {EXTENT_EDGES[-1]}",
    )


def _wiki_metrics(editions: list[dict], books: list[dict]) -> Iterator[Metric]:
    unit = "wiki_page"
    yield from _counts(
        "publication_decade",
        "Alle Ausgabeseiten",
        unit,
        WIKI_SOURCE,
        (
            str(row["year"] // 10 * 10)
            if _positive_int(row.get("year"))
            else "Unbekannt"
            for row in editions
        ),
    )
    yield from _counts(
        "language",
        "Alle Ausgabeseiten",
        unit,
        WIKI_SOURCE,
        (_language(row.get("languageCode")) for row in editions),
        (*LANGUAGES.values(), "Weitere", "Unbekannt"),
    )
    yield from _counts(
        "book_extent_availability",
        "Wiki-Buchseiten",
        unit,
        WIKI_SOURCE,
        (
            "Befüllt" if _positive_int(row.get("pageCount")) else "Leer oder ungültig"
            for row in books
        ),
        ("Befüllt", "Leer oder ungültig"),
    )
    samples = {"Gesamt": []} | {period: [] for period in BOOK_PERIODS}
    for row in books:
        extent = row.get("pageCount")
        if _positive_int(extent):
            samples["Gesamt"].append(extent)
            samples[_period(row.get("year"), combine_early=True)].append(extent)
    yield from _counts(
        "book_extent",
        "Wiki-Buchseiten mit Umfang",
        unit,
        WIKI_SOURCE,
        map(_extent_bin, samples["Gesamt"]),
        _extent_bins(),
    )
    from pandas import Series

    for period, values in samples.items():
        series = Series(values, dtype="float64")
        for name, probability in (("Q1", 0.25), ("Median", 0.5), ("Q3", 0.75)):
            quantile = float(series.quantile(probability)) if values else None
            yield Metric(
                "book_extent_quantile",
                period,
                name,
                unit,
                "quantile_pages",
                None,
                len(values),
                quantile,
                WIKI_SOURCE,
            )

    other = [row for row in editions if "schema:Book" not in row["@type"]]
    for group, rows in (("Wiki-Buchseiten", books), ("Andere Ausgabeseiten", other)):
        yield from _shares(
            "field_coverage",
            group,
            unit,
            WIKI_SOURCE,
            {
                label: sum(bool(row.get(key)) for row in rows)
                for key, label in FIELDS.items()
            },
            len(rows),
        )
    producer_labels = {
        "regex": "Regel",
        "derived": "Ableitung",
        "llm": "LLM",
        "editor": "Redaktion",
    }
    for field, label in FIELDS.items():
        yield from _counts(
            "field_provenance",
            label,
            unit,
            WIKI_SOURCE,
            (
                producer_labels.get(
                    (row.get("_provenance") or {}).get(field), "Sonstige"
                )
                if row.get(field)
                else "Leer"
                for row in editions
            ),
            ("Regel", "Ableitung", "LLM", "Redaktion", "Sonstige", "Leer"),
        )


def _gap_metrics(books: list[dict], records: dict[str, dict]) -> Iterator[Metric]:
    masks = [f"{bits:04b}" for bits in range(16)]
    yield from _counts(
        "book_field_pattern",
        "Wiki-Buchseiten",
        "wiki_page",
        WIKI_SOURCE,
        (_mask(*(row.get(field) for field in BOOK_FIELDS)) for row in books),
        masks,
    )
    printed = (
        obj
        for record in records.values()
        for obj in record["objects"]
        if any(kind["value"] == "book_edition" for kind in obj.get("types", ()))
    )
    observations = []
    for obj in printed:
        fields = summary(obj)
        observations.append(
            _mask(
                fields["year"], fields["place"], fields["publisher"], obj.get("extent")
            )
        )
    yield from _counts(
        "book_field_pattern",
        "Druck-Buchausgaben",
        "print_object",
        RECORD_SOURCE,
        observations,
        masks,
    )


def _selection_metrics(
    editions: list[dict],
    proposed: set[int],
    compared: set[int],
) -> Iterator[Metric]:
    groups = {
        "Alle Ausgabeseiten": editions,
        "Mit Vorschlag": [row for row in editions if row["sourcePageId"] in proposed],
        "Im Paarvergleich": [
            row for row in editions if row["sourcePageId"] in compared
        ],
    }
    for group, pages in groups.items():
        source = f"{WIKI_SOURCE} | {PAIR_SOURCE} | {CLAIMS.relative_to(PROJECT_ROOT).as_posix()}"
        for view, categories, observations in (
            ("selection_period", PERIODS, (_period(row.get("year")) for row in pages)),
            (
                "selection_language",
                (*LANGUAGES.values(), "Weitere", "Unbekannt"),
                (_language(row.get("languageCode")) for row in pages),
            ),
        ):
            yield from _counts(
                view, group, "wiki_page", source, observations, categories
            )


def _comparison_metrics(report: dict, census: dict, overlap: dict) -> Iterator[Metric]:
    for volume, label in VOLUMES.items():
        count = report["pairs"].get(volume, {}).get("compared_publication", 0)
        fields = report["fields"].get(f"{volume}/publication", {})
        for key, field in PAIR_FIELDS.items():
            source = fields.get(key, {})
            counts = {
                outcome: source.get(state, 0) for state, outcome in OUTCOMES.items()
            }
            if sum(counts.values()) != count:
                raise ValueError(
                    f"p08 counts do not match the pair census: {volume}/{key}"
                )
            yield from _shares(
                "field_agreement",
                label,
                "publication_pair",
                PAIR_SOURCE,
                counts,
                count,
                field=field,
            )

        row = overlap["print_totals"][volume]
        values = (
            row.get("text", 0),
            sum(n for route, n in row.items() if route.startswith("field:")),
            row.get("title-year", 0),
            row.get("none", 0),
            sum(n for route, n in row.items() if route.startswith("not matched: ")),
        )
        total = census[volume]["objects"]
        if sum(values) != total or sum(row.values()) != total:
            raise ValueError(
                f"p07b contains unknown routes or disagrees with the print census: {volume}"
            )
        yield from _shares(
            "concordance_route",
            label,
            "print_object",
            OVERLAP_SOURCE,
            dict(zip(ROUTES, values, strict=True)),
            total,
        )


def calculate() -> list[Metric]:
    editions = [
        row
        for row in _json(FLAT)["entries"]
        if row.get("pageNamespace") == 0 and row.get("wikiPageKind") == "edition-page"
    ]
    if not editions or len(editions) != len({row["sourcePageId"] for row in editions}):
        raise ValueError("Expected uniquely identified wiki edition pages")
    books = [row for row in editions if "schema:Book" in row["@type"]]
    records = _entries()
    comparison, _, compared = compare_corpus(records)
    proposed = {
        page for claim in _jsonl(CLAIMS) if (page := _wiki_target(claim)[1]) is not None
    }
    if not compared <= proposed:
        raise ValueError(
            "The publication comparison contains wiki pages without proposals"
        )
    return [
        *_wiki_metrics(editions, books),
        *_gap_metrics(books, records),
        *_selection_metrics(editions, proposed, compared),
        *_comparison_metrics(
            comparison,
            _json(REPORT_DIR / "p03_records.json"),
            _json(REPORT_DIR / "p07b_overlap.json"),
        ),
    ]


def _table(
    metrics: list[Metric],
    view: str,
    col: str = "category",
    *,
    value: str = "value",
):
    from pandas import DataFrame

    rows = [asdict(row) for row in metrics if row.view == view]
    return DataFrame(rows).pivot(index="group", columns=col, values=value)


def _format_count(count: int) -> str:
    return f"{count:,}".replace(",", ".")


def _axis(ax: Axes) -> None:
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelsize=8)
    ax.grid(axis="x", color="#e2e8ea", linewidth=0.65)
    ax.set_axisbelow(True)


def _percent(ax: Axes) -> None:
    from matplotlib.ticker import PercentFormatter

    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
    ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))


def _size(metrics: list[Metric], view: str, group: str) -> int:
    return next(
        row.denominator for row in metrics if row.view == view and row.group == group
    )


def _export_page(pdf: PdfPages, fig: Figure) -> None:
    from matplotlib import pyplot as plt

    pdf.savefig(fig)
    plt.close(fig)


def _inventory(pdf: PdfPages, metrics: list[Metric]) -> None:
    from matplotlib import pyplot as plt

    fig, panels = plt.subplots(2, 2, figsize=(10, 6.25), layout="constrained")
    years, lang, extent, quartiles = panels.flat
    for ax in panels.flat:
        _axis(ax)
    group = "Alle Ausgabeseiten"
    dates = _table(metrics, "publication_decade", value="numerator").loc[group]
    known = dates.drop(labels="Unbekannt", errors="ignore")
    labels = [int(key) for key in known.index]
    years.bar(labels, known, width=8, color=BLUE)
    years.set(
        title=f"Publikationsjahr ({_format_count(int(known.sum()))})",
        xlabel="Jahrzehnt",
        ylabel="Wiki-Seiten",
    )
    languages = _table(metrics, "language", value="numerator").loc[group]
    language_subset = languages[list(LANGUAGES.values())].sort_values()
    lang.barh(language_subset.index, language_subset, color=GREEN)
    lang.set(title="Häufigste Sprachcodes", xlabel="Wiki-Seiten")
    counts = (
        _table(metrics, "book_extent", value="numerator")
        .iloc[0]
        .reindex(_extent_bins())
    )
    counts = (
        counts[counts.index != _extent_bins()[-1]] if not counts.iloc[-1] else counts
    )
    extent.bar(range(len(counts)), counts, color=BLUE)
    extent.set_xticks(range(len(counts)), counts.index, rotation=35, ha="right")
    extent.set(
        title=f"Buchumfang ({_format_count(int(counts.sum()))})",
        ylabel="Wiki-Buchseiten",
        xlabel="Seitenzahl je Intervall",
    )
    values = _table(metrics, "book_extent_quantile").reindex(BOOK_PERIODS)
    for index, (period, stats) in enumerate(values.iterrows()):
        if stats.notna().all():
            quartiles.plot(
                [stats["Q1"], stats["Q3"]], [index, index], lw=6, color="#b8d6d3"
            )
            quartiles.scatter(stats["Median"], index, color=GREEN, s=34, zorder=3)
    quartiles.set_yticks(
        range(len(values)),
        [
            f"{period} ({_size(metrics, 'book_extent_quantile', period)})"
            for period in values.index
        ],
    )
    quartiles.invert_yaxis()
    quartiles.set(
        title="Buchumfang nach Zeitraum", xlabel="Seitenzahl (Q1, Median, Q3)"
    )
    _export_page(pdf, fig)


def _coverage(pdf: PdfPages, metrics: list[Metric]) -> None:
    from matplotlib import pyplot as plt

    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.65), layout="constrained")
    fields = list(FIELDS.values())
    for ax in (left, right):
        _axis(ax)
        _percent(ax)
        ax.set_yticks(range(len(fields)), fields)
        ax.invert_yaxis()
    groups = ("Wiki-Buchseiten", "Andere Ausgabeseiten")
    data = _table(metrics, "field_coverage")[fields]
    for index, (group, color) in enumerate(zip(groups, (BLUE, GREEN), strict=True)):
        total = _size(metrics, "field_coverage", group)
        left.barh(
            [y + (index - 0.5) * 0.32 for y in range(len(fields))],
            data.loc[group],
            height=0.30,
            color=color,
            label=f"{group} ({_format_count(total)})",
        )
    left.set_title("Befüllte Felder nach Typ")
    left.legend(loc="upper left", bbox_to_anchor=(0, -0.13), frameon=False, fontsize=8)
    provenance = _table(metrics, "field_provenance").reindex(fields)
    labels = ("Regel", "Ableitung", "LLM", "Redaktion", "Sonstige", "Leer")
    _stack(right, provenance, labels, (BLUE, GREEN, ORANGE, "#785e83", GOLD, LIGHT))
    right.set_title(
        f"Feldprovenienz ({_format_count(_size(metrics, 'field_provenance', fields[0]))})"
    )
    right.legend(
        loc="upper left", bbox_to_anchor=(0, -0.13), frameon=False, fontsize=8, ncols=3
    )
    _export_page(pdf, fig)


def _stack(
    ax: Axes, frame: DataFrame, labels: Iterable[str], colors: Iterable[str]
) -> None:
    import numpy as np

    left = np.zeros(len(frame))
    for label, color in zip(labels, colors, strict=True):
        values = frame[label].fillna(0).to_numpy(dtype=float)
        if values.any():
            ax.barh(
                range(len(frame)),
                values,
                left=left,
                height=0.61,
                color=color,
                label=label,
            )
        left += values


def _patterns(pdf: PdfPages, metrics: list[Metric]) -> None:
    from matplotlib import pyplot as plt

    counts = _table(metrics, "book_field_pattern", value="numerator")
    shares = _table(metrics, "book_field_pattern")
    groups = ("Wiki-Buchseiten", "Druck-Buchausgaben")
    masks = sorted(shares.columns, key=lambda mask: (-shares[mask].max(), mask))[:8]
    fig, (matrix, *axes) = plt.subplots(1, 3, figsize=(10, 3.8), layout="constrained")
    for ax in (matrix, *axes):
        _axis(ax)
        ax.set_yticks([])
        ax.set_ylim(len(masks) - 0.5, -0.5)
    matrix.grid(False)
    matrix.set_xticks(range(len(BOOK_FIELDS)), [FIELDS[key] for key in BOOK_FIELDS])
    matrix.tick_params(axis="x", labeltop=True, labelbottom=False)
    matrix.set_xlim(-0.45, 3.45)
    matrix.set_title("Buchangaben   ● Befüllt   ○ Leer", fontsize=10, pad=16)
    for y, pattern in enumerate(masks):
        matrix.scatter(
            range(len(BOOK_FIELDS)),
            [y] * len(BOOK_FIELDS),
            s=30,
            facecolors=[GREEN if bit == "1" else "white" for bit in pattern],
            edgecolors=[GREEN if bit == "1" else "#91a4a9" for bit in pattern],
        )
    for ax, group, color in zip(axes, groups, (BLUE, GREEN), strict=True):
        _percent(ax)
        total = _size(metrics, "book_field_pattern", group)
        ax.set_title(f"{group} ({_format_count(total)})", fontsize=10)
        values = shares.loc[group, masks]
        ax.barh(range(len(masks)), values.fillna(0), height=0.59, color=color)
        for y, mask in enumerate(masks):
            value = values[mask]
            if value == value:
                ax.text(
                    value + 0.02,
                    y,
                    _format_count(int(counts.loc[group, mask])),
                    fontsize=8,
                    va="center",
                )
    _export_page(pdf, fig)


def _selection(pdf: PdfPages, metrics: list[Metric]) -> None:
    from matplotlib import pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.35), layout="constrained")
    groups = ("Alle Ausgabeseiten", "Mit Vorschlag", "Im Paarvergleich")
    vocab = (*LANGUAGES.values(), "Weitere", "Unbekannt")
    for ax, view, categories, title in zip(
        axes,
        ("selection_period", "selection_language"),
        (PERIODS, vocab),
        ("Publikationszeitraum", "Sprache"),
        strict=True,
    ):
        _axis(ax)
        _percent(ax)
        values = _table(metrics, view)
        ax.set_title(title)
        ax.set_yticks(range(len(categories)), categories)
        ax.invert_yaxis()
        for index, (group, color, marker) in enumerate(
            zip(groups, (BLUE, GREEN, ORANGE), ("o", "s", "^"), strict=True)
        ):
            total = _size(metrics, view, group)
            ax.scatter(
                values.loc[group, list(categories)],
                [y + (index - 1) * 0.18 for y in range(len(categories))],
                color=color,
                marker=marker,
                s=19,
                label=f"{group} ({_format_count(total)})",
            )
        ax.set_xlim(-0.025, 0.61)
        ax.set_xticks([0, 0.2, 0.4, 0.6])
    axes[0].legend(
        loc="upper left", bbox_to_anchor=(0, -0.10), frameon=False, fontsize=8
    )
    _export_page(pdf, fig)


def _pair_plots(pdf: PdfPages, metrics: list[Metric]) -> None:
    from matplotlib import pyplot as plt
    from matplotlib.patches import Patch
    from pandas import DataFrame

    labels = tuple(OUTCOMES.values())
    colors = (GREEN, ORANGE, BLUE, GOLD, LIGHT)
    fields = list(PAIR_FIELDS.values())
    fig, axes = plt.subplots(
        1, 3, figsize=(10, 3.55), layout="constrained", sharey=True
    )
    for ax, group in zip(axes, VOLUMES.values(), strict=True):
        _axis(ax)
        _percent(ax)
        rows = [
            asdict(row)
            for row in metrics
            if row.view == "field_agreement" and row.group == group
        ]
        frame = (
            DataFrame(rows)
            .pivot(index="field", columns="category", values="value")
            .reindex(fields)
        )
        _stack(ax, frame, labels, colors)
        ax.set_title(
            f"{group} ({_size(metrics, 'field_agreement', group)} Paare)", fontsize=10
        )
    axes[0].set_yticks(range(len(fields)), fields)
    axes[0].invert_yaxis()
    handles = [
        Patch(color=color, label=label)
        for label, color in zip(labels, colors, strict=True)
    ]
    fig.legend(
        handles=handles, loc="outside lower center", frameon=False, fontsize=8, ncols=5
    )
    _export_page(pdf, fig)

    fig, ax = plt.subplots(figsize=(10, 3.15), layout="constrained")
    _axis(ax)
    _percent(ax)
    routes = _table(metrics, "concordance_route").reindex(VOLUMES.values())
    _stack(ax, routes, ROUTES, (GREEN, BLUE, GOLD, LIGHT, "#9baeb5"))
    ax.set_yticks(
        range(len(routes)),
        [
            f"{group} ({_format_count(_size(metrics, 'concordance_route', group))})"
            for group in routes.index
        ],
    )
    ax.invert_yaxis()
    ax.set_title("Druck-Wiki-Abgleich je Band")
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        frameon=False,
        fontsize=8,
        ncols=5,
    )
    _export_page(pdf, fig)


def _write_pdf(path: Path, metrics: list[Metric]) -> int:
    from matplotlib import pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    plt.switch_backend("Agg")
    plt.rcParams.update(
        {"font.family": "DejaVu Sans", "font.size": 9, "pdf.fonttype": 42}
    )
    with PdfPages(
        path,
        metadata={
            "Title": "Klawiter | Statistische Exploration",
            "CreationDate": None,
            "ModDate": None,
        },
    ) as pdf:
        for render in (_inventory, _coverage, _patterns, _selection, _pair_plots):
            render(pdf, metrics)
        return pdf.get_pagecount()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--output", type=Path, required=True, help="Directory for the local CSV and PDF"
    )
    args = parser.parse_args()
    try:
        metrics = calculate()
        args.output.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output) as temp:
            csv_path = Path(temp) / "klawiter-metrics.csv"
            pdf_path = Path(temp) / "klawiter-plots.pdf"
            with csv_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=list(Metric.__dataclass_fields__),
                    lineterminator="\n",
                )
                writer.writeheader()
                writer.writerows(map(asdict, metrics))
            pages = _write_pdf(pdf_path, metrics)
            for artifact in (csv_path, pdf_path):
                artifact.replace(args.output / artifact.name)
    except (OSError, ValueError, KeyError) as error:
        print(f"FEHLER: {error}", file=sys.stderr)
        return 1
    print(f"OK {len(metrics)} metrics and {pages} PDF pages in {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
