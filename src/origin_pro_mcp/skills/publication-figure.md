# Publication Figure

Paper-grade 2D figures in Origin with the `origin-pro` tools. Checked on Origin 2020 unless a line says otherwise.

## When To Use

Use this when the user asks for a manuscript figure, publication-quality graph, journal-ready plot, reference-paper style, or polished Origin export.

Read one more skill with `get_skill` when it applies:

- `colormap-3d-figures`: before any heatmap, contour, image, 3D surface, or 3D scatter.
- `labtalk-gotchas`: before writing raw LabTalk, or when a call reports success but the export shows no change.

## First Pass

Prefer the typed tools over raw LabTalk. Ask only for missing choices that materially change the figure:

- Data source: arrays, worksheet, CSV, or existing Origin workbook
- Figure type, and series mapping: X, Y, error bars, groups, panels
- Target: general manuscript, specific journal, conference slide, or thesis
- Export path and format

If unspecified, use a manuscript default: line+symbol for ordered data, scatter for independent observations, white background, colorblind-safe colors, readable labels with units, no grid, inward ticks, closed frame, PNG export.

## Design Rules

- Restrained scientific style, not decoration. No grid lines unless the plot type needs them.
- Units in axis labels: `Temperature (K)`, `Current density (mA cm^-2)`. Labels support only the `\b \i \u \+ \- \g \f` escapes; for ×, Å, μ, ° type the character itself.
- Colors: the muted pastel palette (`apply_publication_style` default): steel blue, muted rose, muted teal, soft amber, soft purple, gray cyan. Avoid pure primary colors, and red + green as the only two series colors. Use distinct symbols when color alone may not survive grayscale printing.
- Print sizes (`apply_publication_style` defaults): 3.0 pt data lines, size-14 symbols, 2.5 pt error-bar lines with caps matched to the symbol size.
- **Axis range is tight to the data**: lines touch the frame, and if the data starts at 0, the axis starts at 0. With symbols or error bars, leave a margin of 4% at each end and include the error bars, so nothing is cut off. Do not crop important outliers.
- **4–6 major ticks per axis**, sparse minor ticks. `apply_publication_style` enforces both axis rules; keep to them when you set ranges by hand.
- **The legend must never overlap the data.** `apply_publication_style`, `set_legend`, and the fit-curve path place it in the emptiest corner; `legend_position` is only a preference. If every corner covers data, the legend moves outside the frame on the right and the plot shrinks (reported as `outside-right`), or above the plot if it is too wide for that (`outside-top`); nothing more is needed.
- Legends: borderless, bold entries (the style tools do this), and only when direct labels do not fit or the series count requires one.
- **Delete rejected graphs** with `delete_graph`; discarded graphs make the project heavy and slow.
- Not scriptable in Origin 2020: hatch fill patterns and transparency. Use solid opaque colors, or add them in PPT/Illustrator.

## Workflow

### 1. Prepare data

Look at what is open first; it avoids duplicate workbooks and gives the exact names:

```text
list_worksheets()
get_worksheet_data(book_name="Data", sheet_name="Sheet1")
```

New data from arrays, or from a file:

```text
create_worksheet(book_name="Data")
set_worksheet_data(book_name="Data", sheet_name="Sheet1",
    columns="[[x1,x2,...],[y1,y2,...],[err1,err2,...]]", column_names="X,Y,Error")
import_data(file_path="C:\\Users\\name\\data.csv")
```

> `create_worksheet`, `create_matrix`, `create_graph`, `create_matrix_plot`, `import_data`, and `worksheet_to_matrix` return JSON with the actual name. Origin may rename on collision, so use the returned `"name"` in later calls.

### 2. Build the plot

```text
create_graph(graph_name="Fig1", data_book="Data", data_sheet="Sheet1",
    x_col=1, y_col=2, plot_type="line+symbol", y_error_col=3)
add_plot_to_graph(graph_name="Fig1", data_book="Data", data_sheet="Sheet1",
    x_col=1, y_col=4, plot_type="line+symbol", y_error_col=5)      # each further series
```

Plot types: scatter, line, line+symbol, column, bar, area, pie, histogram and box (single Y), contour and 3d_scatter (need `z_col`).

### 3. Style

One call first:

```text
apply_publication_style(graph_name="Fig1",
    x_label="Temperature (K)", y_label="Absorbance (a.u.)",
    x_min=280, x_max=620, y_min=0, y_max=2.2,
    legend_entries="Pristine,Annealed", legend_position="top-right")
```

Then fine-tune only what the exported image shows needs work:

```text
set_plot_style(graph_name="Fig1", plot_index=1, color="blue", line_width=2.0, symbol_size=10)
axis(graph_name="Fig1", op="range", axis="x", range_min=280, range_max=620)
set_legend(graph_name="Fig1", visible=True, position="top-right", entries="Pristine,Annealed")
```

- `plot_index` is 1-based in the order series were added; error-bar plots are not counted.
- `set_plot_style` changes only the arguments you pass.
- `error_bar_width` / `error_cap_width` are for error bars; never style them with raw `set -w`/`-ew`.
- `legend_position`: top-left, top-right, bottom-left, or bottom-right only.

### 4. Fit when it answers the scientific question

```text
curve_fit(data_book="Data", data_sheet="Sheet1", x_col=1, y_col=2, function="gauss",
    plot_on_graph="Fig1")
```

With `plot_on_graph` the fit is drawn as a red 2 pt line with a short legend entry ("Gauss fit"); without it only the numbers are returned. Call `apply_publication_style` BEFORE this, because afterwards it would restyle the fit curve like a data series.

Report parameters and statistics in plain language. Do not hide weak fits behind styling.

### 5. Export and inspect

```text
export_graph(graph_name="Fig1", file_path="C:\\Users\\name\\figures\\fig1.png")
```

Open the image and check:

- Labels have units; labels and ticks are readable and not crowded
- Legend or direct labels do not cover data; axis ranges are appropriate
- Error bars are included when available, and visible
- Lines and symbols survive downscaling; colors work for colorblind readers and in grayscale
- Grid, background, and frame match the target venue
- The file is large enough to be a real image

Then adjust text size, legend, and ranges, and export again.

## Extended Toolkit

### Error bars and cleanup

- Mean±SD: put the SD/SE in its own column and pass `y_error_col=N` to `create_graph`, or attach it later with `set_error_bars(graph, book, sheet, y_col, err_col)`. To only designate a column: `manage_columns(book, sheet, op="properties", col=col, designation="yerr")` (or `"xerr"`).
- Hollow markers (publication standard): `set_plot_style(graph, plot_index, symbol_shape=2, open_symbol=True)`.
- `remove_plot(graph, plot_index)` removes only that plot, even when the same dataset is plotted more than once.

### Statistics

`stats(op="column")` (descriptive), `stats(op="compare_means")` (two-sample t-test), and `stats(op="frequency")` (binned counts) return JSON. Put the numbers in the caption, don't just draw bars.

### Signal and spectra

`transform(method="smooth"/"differentiate"/"integrate"/"interpolate"/"fft"/"find_peaks")`. Typical Raman/XRD flow: smooth → find_peaks → `curve_fit(plot_on_graph=..., x_min=, x_max=)` for one isolated peak, or `curve_fit(peaks=N)` (gauss/lorentz/voigt, optional `peak_centers="x1,x2,..."`) for N overlapping peaks → annotate the peaks.

### Axes and panels

- `axis(graph, op="scale", axis="y", scale="log10")` for data spanning decades. It rescales to the data; range bounds are actual values, not exponents. Log ticks render as 10^n by default.
- `axis(graph, op="frame", frame="closed")` draws the top and right border.
- `set_tick_labels(graph, axis, format="scientific"|"decimal", bold=, decimal_places=)` sets the number format. `offset_pct=` sets the gap to the axis: positive pulls labels closer. Start at 20-30; 80 made labels collide with the axis on a typical layout.
- `set_layer_geometry(graph, left=, top=, width=, height=)` (percent of page) when an axis title is clipped or panels must line up.
- `set_graph_font(graph, target="axes", bold=True)` bolds the axis titles.
- `add_second_y_axis` / `add_layer` for dual-axis or stacked panels. `color="r,g,b"` colors the right axis line and tick labels; set its title with `axis(op="labels", axis="right")`, and color the title with the recipe in `labtalk-gotchas`.
- `annotate(graph, kind="reference_line", orientation=, value=)` for a threshold or baseline; `kind="line"`/`"arrow"` for callouts; `kind="text"` for labels at data coordinates.

### Worksheets and files

- `manage_columns` (op formula/add/delete/properties), `sort_worksheet`, `transpose_worksheet`, `export_worksheet`.
- `import_data(file_path=<directory or glob>)` imports every match (first 20), one book per file; use the returned name of each file.

### Reuse and export formats

- `save_graph_template(graph, path)` saves a finished layout as `.otpu`; `create_graph(..., template=<path>)` builds a new graph from it (2D XY types only).
- `export_graph(graph, path, width=1600)` gives an exact pixel width (default about 1200 px; height follows the aspect ratio). Use the same width for all panels of a figure set. For a vector file name it `.pdf`, `.eps`, or `.emf`; SVG is not available.

### Projects opened from a file

If a graph loaded from a `.opju` still reports zero plots, the tools raise an error: recreate the graph with `create_graph` instead of editing the loaded one.
