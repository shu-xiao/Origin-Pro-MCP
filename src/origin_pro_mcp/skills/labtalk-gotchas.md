# LabTalk Gotchas

LabTalk/COM quirks found by live probes on Origin Pro 2020 (or 2018 where noted). Most explain a "success" that changed nothing.

## When To Use

Use this before writing raw `run_labtalk` scripts, or when a styling or analysis call silently does nothing or looks wrong, especially on a loaded graph.

## Setting plot styles with `set`

- **One `-flag` per `set <ds> -flag val;` call.** Combining flags (`-c` + `-cf`, or `-k` + `-kf` + `-z`) reliably corrupts the plot while reporting success: colors turn BLACK or the symbol blanks out. `set_plot_style` and `apply_publication_style` already send them one by one.
- **`set` silently fails when the graph is not active.** Run `win -a <graph>` first.
- Width units differ:

| LabTalk flag | What it sets | Unit |
| --- | --- | --- |
| `set <ds> -w <n>` | data-line width | ~200 units per point (500 ≈ 2.5pt) |
| `set <er> -erw <n>` | error-bar LINE width | POINTS |
| `set <er> -erwc <n>` | error-bar CAP (whisker) width | POINTS |

  A `-w`-scale value (e.g. 550) in `-erw` makes the bars explode. `-ew` does nothing on an error plot; use `-erw`.
- Symbol codes for `-k`: 1 square, 2 circle, 3 triangle-up, 4 triangle-down, 5 diamond, 6 plus, 7 x/cross, 8 asterisk. Avoid 9-12 (a dash, a bar, or a literal glyph).
- **Error-bar plots are separate entries in `DataPlots`.** Give them only a color and `-erw`/`-erwc`; symbol or line commands redraw them as connected lines.
- `%C` can fail through COM. Use plot names from `FindGraphLayer().DataPlots`, as the typed tools do.

## Ticks, labels, and titles

- **Never write `layer.x2.majorTicks` or `layer.y2.majorTicks`**: 0 wipes the NUMBER LABELS on ALL FOUR axes. To remove tick marks use `layer.<ax>.ticks = 0` (`axis(op="tick", tick_direction="none")`).
- Tick-label gap (`set_tick_labels(offset_pct=...)`): `layer.x.label.offsetV` for the X axis, `layer.y.label.offsetH` for the Y axis, i.e. the perpendicular direction. Positive pulls labels TOWARD the axis; 0 is Origin's default.
- Ticks sit at multiples of `inc` from 0 and `layer.x.anchor` does nothing. Workaround: shift the data and relabel with `layer.x.label.formula$="x+1"`.
- One tick label cannot be moved or hidden (`nSpecialTicks`, `label.skip`, `label.first` do not work; "Special Ticks" is GUI only). The two "0" labels at the origin do not collide anyway: X's is below the frame, Y's to its left.
- Bold titles with markup, `\b(Label)`; the `.bold` properties are unreliable. Labels support only `\b \i \u \+ \- \g \f`; for ×, Å, μ, ° use the character, not `\x()`.

## Right axis of a dual-Y graph

The visible right axis is layer 2's **`y2`**. Layer 2's `y` is a hidden LEFT axis, so `layer.y.*` and `yl` there do nothing visible.

```text
win -a <graph>; page.active=2;
layer.y2.color=color(214,96,77);        // right axis LINE + its ticks
layer.y2.label.color=color(214,96,77);  // right tick-NUMBER labels
doc -uw;
yr.text$="\b(Magnetization (emu/g))";   // title: a separate object, YR; bold via \b()
YR.color=color(214,96,77);              // title color (YR.bold=1 does nothing)
YR.fsize=35;                            // title size
```

`add_second_y_axis(..., color="r,g,b")` does the first part. On layer 1, `layer.y.color` colors only the line and ticks; the LEFT title needs `YL.color=color(...)`.

**Line width on layer 2** needs the full sequence `win -a <graph>; page.active=2; set <ds> -w <n>; doc -uw;` plus about 2 s to settle. It saturates around `-w 8`; for a thicker line, plot a scaled copy of the data on layer 1 and use `set_plot_style(line_width=...)`.

## New, loaded, and changed graphs

- **After `create_graph` the data workbook can still be the active window** (2018). Run `win -a <graph>` before a `label` or `layer.*` command, or it goes to the workbook.
- **New page**: the FIRST 1-3 raw `set`/`layer.*` commands after `create_graph`/`add_plot_to_graph`/`plotxy` can do nothing, even when they return true. The typed tools wait for the page; with raw LabTalk, issue a throwaway `doc -uw;` and send the command again, or pass `window=<graph>` and expect one retry.
- **Graph loaded from a `.opju`**: it can report zero plots, and styling then does nothing. The typed tools activate the page, re-acquire the layer, and raise if plots are still missing; then recreate the graph (`create_graph`) instead of editing it.
- **`plotxy` into an existing layer changes the axis ranges** (Origin 2018), and still reports success. Use `rescale:=0`, or save and restore:

```text
double x1=layer.x.from, x2=layer.x.to, y1=layer.y.from, y2=layer.y.to;
plotxy ... ;
layer.x.from=x1; layer.x.to=x2; layer.y.from=y1; layer.y.to=y2;
doc -uw;
```

- **`plotxy` groups the curves it adds** (2018), so one curve's color is taken over by the group. Run `layer -gu;` or `ungroup_plots` before styling.
- **`plotxy` rebuilds the legend** (2018). Set the legend last.
- **Several graphs from a template in ONE script can become layers of one graph** (2018). Create one graph per `run_labtalk` call.
- New graphs land in the current Project Explorer folder (2018); go there first with `pe_cd`.
- **Removing one of several plots of the same dataset**: `layer -e <dataset>` and `range r; delete r` remove EVERY copy. Use `remove_plot(plot_index=n)`.

## Legends

- By default each legend line is `\l(n) %(n)`, the Long Name of plot n; error-bar plots count in n but have no line. `set_legend(entries=...)` writes its texts into the legend and leaves the Long Names alone. `legend -r`, or adding a plot by script, brings the Long Names back; the plot, fit, and style tools keep the texts. Renaming a column also changes an axis title built from it, such as `%(?Y)`.
- To move a legend outside the frame, set `legend.attach = 1` and then `legend.left` TWICE; Origin clamps the first assignment back inside.

## Worksheets and data

- **`[Book]Sheet!col(n).type = ...` is silently ignored.** Activate the sheet and use `wks.col(n).type`.
- **Missing-value cell**: `col(<c>)[<r>]=0/0;`. `NANUM` does nothing. `set_worksheet_data` does this for `null`/`NaN`.
- **`newsheet`/`impCSV` can rename the workbook** and open sparkline windows (2018). Use `import_data`, or read the names again with `list_worksheets`.
- **`set %C -b/-e` limits the rows of the DATASET, not of one curve** (2018): every other graph of that dataset loses the same points.
- **Short range names such as `T`, `M`, or `F` can fail** (2018). Use longer names (`rngTemp`).
- **`%($(i))` returns the column's COMMENT if it has one** (2018), so `get %($(i)) -c c1;` fails. Use a range on the plot index:

```text
range p=1;          // 1st plot in the active layer (p=2 for the 2nd, ...)
get p -c c1;        // color of that plot into c1
```

## Reading values back

- `layer.x/y.*` (from/to/inc/thickness/ticks/majorLen) read back real values. `layer.x2/y2.*` often return Origin's "missing" value, a tiny number (e.g. `-1.23456789e-300`) that is not a real zero; `run_labtalk`'s `capture` returns it as `"missing"`.
- Read fit statistics before `nlend`; they can reset after it.

## Commands behind the typed tools

| Task | Working form | Tool |
| --- | --- | --- |
| Export | `expGraph` needs a directory in `path:=`, plus `filename:=` and `overwrite:=replace`; a full file path or a missing argument opens a dialog. Pixel width: `tr1.unit:=2 tr1.width:=<px>` | `export_graph` |
| Save a template | `save -t <window> <fullpath.otpu>` (`-tj` for `.otp`); without both window and full path a dialog opens | `save_graph_template` |
| Arrowheads | `arrowEndShape`/`arrowBeginShape` (1=filled, 2=chevron), `arrowEndLength`, `arrowEndWidth`; not `arrowEnd`/`arrowEndType` | `annotate` |
| Load a palette | `layer.cmap.load(<name>.pal); layer.cmap.updateScale()`, with the `()` | `colormap` |
| More color levels | `layer.cmap.numMajorLevels=<n>; layer.cmap.setLevels(1); layer.cmap.updateScale();`. `rp.colormap.*` and `numColors=<n>; setLevels();` do nothing | `colormap` |

## Autosave

Autosave is off unless the user turned it on (`ORIGIN_PRO_MCP_AUTOSAVE=on`), so destructive tools normally run without a save first. Before a risky step, call `save_project`: with a path if the project was never saved. If the user may not want their file overwritten, save to a new path.

## Hard limitations (no scriptable route in Origin 2020)

Every route below reports success and changes nothing, so do not look for another:

- **Bar/column fill PATTERN (hatch)**: `set <ds> -pfp/-pfw/-pfc`, `-pfpd/-pfpi`, `rp.pattern.*`, `layer.plotN.pattern.*`. Add hatching in PPT/Illustrator, or tell series apart by color.
- **Plot TRANSPARENCY**: `set <ds> -paap/-paal/-paas`, `rr.transparency`, `layer.transparency`, `page.transparency`. Use opaque colors, or add it in PPT. (Untested: `Plot.transparency()` of the `originpro` Python package.)
