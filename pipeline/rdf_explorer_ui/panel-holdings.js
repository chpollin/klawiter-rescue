// Bestand panel: one cell per Wiki page and print object, one block per
// source. Inside a block the cells run in rows by colour category, selected
// units first, so each category reads as an area and its selected part as
// the solid share of that area. Unselected units stay dimmed in place.
const COLORS = [
  ["abgleich", "Druckabgleich"],
  ["typ", "Typ"],
  ["feld", "Feld"],
];
const SHORT = ["Wiki", "Hauptb.", "Add. I", "Add. II"];
const LABEL_ROW = 15;
const GAP = 8;

export function mount(root, core) {
  const title = root.querySelector(".panel-title");
  const figure = root.querySelector(".panel-figure");
  const body = root.querySelector(".panel-body");
  const pick = document.createElement("select");
  const pickLabel = document.createElement("label");
  pickLabel.append("Farbe ", pick);
  root.querySelector(".panel-tools").append(pickLabel);
  const canvas = document.createElement("canvas");
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "application");
  canvas.setAttribute(
    "aria-label",
    "Bestand, eine Zelle je Wiki-Seite und Druckobjekt, nach Quelle. Pfeiltasten wählen eine Zelle, Eingabe öffnet sie.",
  );
  body.append(canvas);
  const ctx = canvas.getContext("2d");
  const ranges = [0, 1, 2, 3].map(() => [Infinity, -1]);
  for (let unit = 0; unit < core.total; unit++) {
    const range = ranges[core.source(unit)];
    range[0] = Math.min(range[0], unit);
    range[1] = Math.max(range[1], unit);
  }
  let blocks = [];
  let pitch = 2;
  let cursor = null;
  const patterns = new Map();

  const colorChoice = () => {
    const value = core.view("farbe");
    return COLORS.some(([key]) => key === value) ? value : "typ";
  };
  const colorDim = () => {
    const choice = colorChoice();
    return core.dim(choice === "feld" ? "feld-" + core.field : choice);
  };

  function fillPicker() {
    pick.replaceChildren(
      ...COLORS.map(
        ([key, label]) =>
          new Option(
            label,
            key,
            false,
            key === colorChoice(),
          ),
      ),
    );
  }
  pick.onchange = () => core.setView("farbe", pick.value === "typ" ? null : pick.value);

  // A proposal and an LLM value are hatched, so they never read as strong as
  // a decision or a rule value would.
  function fillFor(category, ratio) {
    if (category.mark !== "proposed" && category.mark !== "llm") return category.color;
    if (!patterns.has(category.color + ratio)) {
      const tile = document.createElement("canvas");
      const size = Math.max(4, Math.round(4 * ratio));
      tile.width = tile.height = size;
      const t = tile.getContext("2d");
      t.fillStyle = "#fbf8f4";
      t.fillRect(0, 0, size, size);
      t.strokeStyle = category.color;
      t.lineWidth = size / 2.4;
      t.beginPath();
      for (const shift of [-size, 0, size]) {
        t.moveTo(shift, size);
        t.lineTo(shift + size, 0);
      }
      t.stroke();
      patterns.set(category.color + ratio, ctx.createPattern(tile, "repeat"));
    }
    return patterns.get(category.color + ratio);
  }

  function layout(width, height) {
    const color = colorDim().values;
    const sizes = ranges.map(([first, last]) => last - first + 1);
    const room = height - LABEL_ROW;
    // The largest pitch at which all four blocks fit side by side.
    pitch = Math.sqrt(((width - 3 * GAP) * room) / core.total);
    for (;;) {
      const rows = Math.floor(room / pitch);
      const used = sizes.reduce((sum, n) => sum + Math.ceil(n / rows) * pitch, 0);
      if (used + 3 * GAP <= width || pitch < 0.6) break;
      pitch *= 0.98;
    }
    const rows = Math.max(1, Math.floor(room / pitch));
    let x = 0;
    blocks = ranges.map(([first, last], index) => {
      const units = [];
      for (let unit = first; unit <= last; unit++) units.push(unit);
      units.sort(
        (a, b) =>
          color[a] - color[b] || core.selected[b] - core.selected[a] || a - b,
      );
      const columns = Math.ceil(units.length / rows);
      const block = { index, x, columns, units, position: new Map() };
      units.forEach((unit, at) => block.position.set(unit, at));
      x += columns * pitch + GAP;
      return block;
    });
  }

  function cellRect(block, at, ratio) {
    const column = at % block.columns;
    const row = Math.floor(at / block.columns);
    const x0 = Math.round((block.x + column * pitch) * ratio);
    const y0 = Math.round((LABEL_ROW + row * pitch) * ratio);
    const x1 = Math.round((block.x + (column + 1) * pitch) * ratio);
    const y1 = Math.round((LABEL_ROW + (row + 1) * pitch) * ratio);
    return [x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0)];
  }

  function draw() {
    const width = body.clientWidth;
    const height = body.clientHeight;
    if (!width || !height) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    layout(width, height);
    const dim = colorDim();
    const style = getComputedStyle(document.documentElement);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const block of blocks)
      block.units.forEach((unit, at) => {
        ctx.globalAlpha = core.selected[unit] ? 1 : 0.2;
        ctx.fillStyle = fillFor(dim.cats[dim.values[unit]], ratio);
        ctx.fillRect(...cellRect(block, at, ratio));
      });
    ctx.globalAlpha = 1;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.font = '600 11px "Source Sans 3", "Segoe UI", sans-serif';
    ctx.fillStyle = style.getPropertyValue("--ink").trim();
    ctx.textBaseline = "alphabetic";
    for (const block of blocks) {
      const room = block.columns * pitch + GAP - 3;
      const full = core.SOURCES[block.index];
      ctx.fillText(ctx.measureText(full).width <= room ? full : SHORT[block.index], block.x, 11);
    }
    if (cursor !== null) {
      const block = blocks[core.source(cursor)];
      const [x, y, w, h] = cellRect(block, block.position.get(cursor), 1);
      ctx.lineWidth = 2;
      ctx.strokeStyle = style.getPropertyValue("--ink").trim();
      ctx.strokeRect(x - 3, y - 3, w + 6, h + 6);
    }
  }

  function redraw() {
    fillPicker();
    const [wiki, print] = core.size();
    figure.textContent = core.units(wiki, 0) + ", " + core.units(print, 1);
    const choice = colorChoice();
    title.href = core.deepLink("bestand.html", {
      farbe: choice === "typ" ? null : choice === "feld" ? "feld-" + core.field : choice,
    });
    draw();
  }

  function hit(event) {
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top - LABEL_ROW;
    if (y < 0) return undefined;
    const block = blocks.find((b) => x >= b.x && x < b.x + b.columns * pitch);
    if (!block) return undefined;
    const at = Math.floor(y / pitch) * block.columns + Math.floor((x - block.x) / pitch);
    return block.units[at];
  }

  function describe(unit) {
    const dim = colorDim();
    return [
      core.title(unit),
      core.meta(unit),
      dim.label + ": " + dim.cats[dim.values[unit]].label,
    ];
  }

  function point(unit) {
    const block = blocks[core.source(unit)];
    const [x, y, w, h] = cellRect(block, block.position.get(unit), 1);
    const box = canvas.getBoundingClientRect();
    return { x: box.left + x + w / 2, y: box.top + y + h };
  }

  canvas.addEventListener("pointermove", (event) => {
    const unit = hit(event);
    if (unit === undefined) core.hideTip();
    else core.showTip({ x: event.clientX + 12, y: event.clientY + 4 }, describe(unit));
  });
  canvas.addEventListener("pointerleave", () => core.hideTip());
  canvas.addEventListener("click", (event) => {
    const unit = hit(event);
    if (unit === undefined) return;
    cursor = unit;
    draw();
    core.open(unit, canvas);
  });
  canvas.addEventListener("focus", () => {
    if (cursor === null) return;
    core.showTip(point(cursor), describe(cursor));
  });
  canvas.addEventListener("blur", () => core.hideTip());
  canvas.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if ((event.key === "Enter" || event.key === " ") && cursor !== null) {
      event.preventDefault();
      core.hideTip();
      core.open(cursor, canvas);
      return;
    }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: "up", ArrowDown: "down" }[event.key];
    if (step === undefined) return;
    event.preventDefault();
    if (cursor === null) {
      cursor = blocks.flatMap((b) => b.units).find((unit) => core.selected[unit]) ?? 0;
    } else {
      let block = blocks[core.source(cursor)];
      let at = block.position.get(cursor);
      if (typeof step === "number") {
        at += step;
        // Arrow keys run on into the neighbouring block.
        if (at < 0 && block.index > 0) {
          block = blocks[block.index - 1];
          at = block.units.length - 1;
        } else if (at >= block.units.length && block.index < 3) {
          block = blocks[block.index + 1];
          at = 0;
        }
      } else at += step === "up" ? -block.columns : block.columns;
      at = Math.max(0, Math.min(block.units.length - 1, at));
      cursor = block.units[at];
    }
    draw();
    core.showTip(point(cursor), describe(cursor));
  });

  new ResizeObserver(draw).observe(body);
  core.subscribe(redraw);
  redraw();
}
