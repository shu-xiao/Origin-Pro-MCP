# Colormap and 3D Figures

Heatmaps, contours, images, 3D surfaces, and 3D scatter in Origin. The general rules of `publication-figure` apply too: units everywhere, bold Arial text, same fonts and export width across a figure set.

## When To Use

Use this before making a heatmap, contour, image, 3D surface, or 3D scatter plot, or when a color scale looks wrong.

## Recipe

Colormapped figures are built from a **matrix**. `"Matrix"` and `"Graph1"` are examples: use the `"name"` that `worksheet_to_matrix` and `create_matrix_plot` return.

```text
worksheet_to_matrix(data_book="D", data_sheet="Sheet1", x_col=1, y_col=2, z_col=3)
create_matrix_plot(matrix_book="Matrix", plot_type="surface", z_label="Intensity (a.u.)")
colormap(graph_name="Graph1", palette="Viridis", z_min=0, z_max=1)
axis(graph_name="Graph1", op="labels", axis="x", label="X (mm)")
axis(graph_name="Graph1", op="labels", axis="y", label="Y (mm)")
export_graph(graph_name="Graph1", file_path="C:\\fig\\surface.png", width=1600)
```

`plot_type` can also be contour, heatmap, or image. For a quick 2D contour or 3D scatter straight from XYZ columns: `create_graph(..., plot_type="contour", z_col=N)` or `"3d_scatter"`.

Export once, inspect, then adjust the colormap, Z range, and label sizes.

## Choosing The Plot And The Colors

- **Exact values matter: 2D contour or heatmap.** Use a 3D surface for shape and intuition; a contour-projected surface gives both.
- **Palette: perceptually uniform, colorblind- and grayscale-safe.** Bundled: `Viridis` (best general sequential), `Cividis` (optimized for red-green color blindness), `Plasma`/`Inferno`/`Magma` (high contrast), and `PastelViridis`/`PastelCividis` (soft, to match the muted 2D series colors). Origin built-ins that are safe: `Heatmap4ColorBlind`, `GrayScale` (print), `RedWhiteBlue` (diverging).
- **Avoid `Rainbow`, `Jet`, and `BlueGreenYellow`** for quantitative data: they invent false boundaries and fail in grayscale. A good map reads as a smooth light-to-dark ramp without banding.
- **Sequential** map for one-directional magnitude; **diverging** map with its midpoint at 0 for signed data (deviation, difference, charge).
- **Honest Z range**: set `z_min`/`z_max` to the real data range and state it. Do not saturate features to boost contrast.
- **Surfaces**: a light mesh or smooth surface, not a dense wireframe; one clear viewing angle for the whole figure set.

## Color Scale

- **Never ship a heatmap, contour, or surface without its color scale.** These three get one automatically, linked to the real palette and Z range.
- **`image` has no color scale and none can be scripted onto it.** For a smooth map, use `heatmap` with `colormap(levels=64)`: a default heatmap shows about 8 bands, more levels look continuous and keep the color scale.
- `levels` also sets the number of labels on the color scale, so lower it if the labels crowd.
- The matrix long name (`z_label=`) sets both the Z title and the color-scale title.
- Style it through `Spectrum1` with `run_labtalk`. `bold` and `font` work only after auto-display is off:

```text
Spectrum1.labels.autodisp=0; Spectrum1.labels.bold=1; Spectrum1.labels.fsize=14;
Spectrum1.labels.font=font(Arial); Spectrum1.barthick=130;
Spectrum1.labels.numdisp=1; Spectrum1.labels.decplaces=1;       // 0.0, 0.5, 1.0 instead of 0.5000
Spectrum1.title$="\b(Intensity (a.u.))";                        // bold needs \b()
```

- White speck on top or black block at the bottom: pin the out-of-range colors to the ends of the map, e.g. `layer.cmap.colorAbove=color(254,243,146); layer.cmap.colorBelow=color(162,128,170);`.
- Only 3 labels, for a small 3D cube: `Spectrum1.levels.major=3; Spectrum1.levels.from=0; Spectrum1.levels.to=1; Spectrum1.levels.inc=1; Spectrum1.levels.inc$=0.5;`.
- **Scale runs off the page's right edge**: it is anchored to the plot layer and cannot be moved itself (`ColorScale.left`/`.width` read 0). Shrink the layer so that `layer.left + layer.width` is at most about 72% of the page: `layer.left=15; layer.width=56; layer.top=13; layer.height=64; doc -uw;`.
- Heatmap tick spacing (`layer.y.inc=<n>`) needs the graph active first (`win -a <graph>; page.active=<n>;`) and `doc -uw;` after.

## 3D Axes

- Title objects are `xb` (X), `yl` (Y), and **`zf`** (Z); `zl` and `zt` silently do nothing. Bold the Z title with `zf.text$="\b(Intensity (a.u.))";`.
- Bold tick labels: `layer.x.label.bold=1; layer.y.label.bold=1; layer.z.label.bold=1;`.
- Give X and Y the **same** range and origin so the floor is a square. A matrix defaults to 1→N; set its coordinates before plotting: `range mm=[Book]MSheet1; mm.x1=0; mm.x2=10; mm.y1=0; mm.y2=10;`.
- Few short ticks (3 per axis on a small cube): `layer.x.from=0; layer.x.to=10; layer.x.inc=5; layer.x.minor=0; layer.x.majorLen=3;`.
- **Origin (0,0) at the front corner**: reverse X with `layer.x.from=10; layer.x.to=0; layer.x.inc=5;` and keep Y normal (`layer.y.from=0; layer.y.to=10;`). Lay out the data so that a tall feature in front does not hide the rest.
- **Origin 2020 OpenGL limits**: rotation/tilt (`xrotate`/`zrotate`/`psi`), moving tick labels, and hiding single ticks do nothing from LabTalk. Only from/to/inc, tick length, bold, font, and label color respond. The lowest Z tick label therefore collides with the far X label: hide the Z tick numbers (`layer.z.label.color=color(white)`), keep the bold Z title, and read Z from the color scale.

## 3D Scatter

- The default is tiny red dots with red droplines. Restyle with `set %C -c color(93,143,179); set %C -z 12; set %C -kf 1;` (steel blue, size 12, solid); the droplines take the same color and fade into a guide.
- Let color or height carry the third dimension.
- Axis titles come from the source column long names, so name the columns with units first: `column_names="X (mm),Y (mm),Signal (a.u.)"`.
