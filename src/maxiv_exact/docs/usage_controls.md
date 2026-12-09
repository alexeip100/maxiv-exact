# Application overview
MAX IV EXACT is a GUI tool for inspecting, processing, comparing, and decomposing **1D X-ray absorption spectra** stored in HDF5 files. It also supports **fluorescence-detector map analysis** and viewing individual numeric 1D datasets elsewhere in HDF5 files. It is developed around FlexPES/MAX IV data, with configurable channel profiles for other compatible HDF5 naming conventions.

You can use it to:

- browse HDF5 content safely (tree items are **lazy-loaded** as you expand them),
- quickly visualize groups of spectra corresponding to a specific detection mode (TEY/PEY/TFY/PFY), or groups of other recorded 1d data,
- apply common processing steps (optional **I₀ normalization**, **background subtraction**, and **post-normalization**),
- create **summed** spectra from multiple scans,
- prepare publication-style plots (with legend, annotation, grid, waterfall representation, curve style selection, etc),
- export/import curves as CSV, load reference spectra, and send curves to decomposition tools (PCA/NMF/MCR).

## Mental model (how parts of the GUI relate)
Think in three layers:

1) **Select** what you want to see (HDF5 Structure + Raw Data tab)  
2) **Process** selected spectra (Processed Data tab)  
3) **Present/export** selected curves (Plotted Data tab)

### First-time orientation
If this is your first session, you do not need to understand every control before starting. A normal path is:

1. Choose **File → Open HDF5 file** and select one file.
2. In **Raw Data**, select one detector family such as TEY, PEY, TFY, or PFY and inspect the spectra.
3. In **Processed Data**, first decide whether to normalize by **I₀**, then choose background subtraction and post-normalization only if they are needed for the comparison you want to make.
4. Use **Pass** when you are ready to collect processed curves in **Plotted Data** for comparison, styling, references, or multi-curve export.
5. Use **PCA** only after the spectra have been made comparable; the decomposition window has its own method-specific Help.

> A useful rule is to change one processing choice at a time and look at its effect. EXACT is designed to let you inspect the raw spectrum and processed result side by side rather than forcing a fixed recipe.

### Processing controls versus display controls
Some controls change the numerical curve sent onward; others only change how it is shown.

- **Changes the processed data:** I₀ normalization, background subtraction, post-normalization, summation, Group BG / Match pre-edge.
- **Changes the display:** curve manipulation, Waterfall, legend style, curve order, line and marker style, annotation, and grid.
- Turn **Waterfall** off before PCA transfer. PCA uses the original arrays received by Plotted Data.

When in doubt, use **How to?** for a workflow explanation and **What is what?** for the meaning of an individual control.

## Key terms used in the UI
- **Curve**: one 1D dataset shown as a line.
- **Entry number**: IDs like `entry6567`. Used by the “Entry number” legend mode.
- **Region**: a grouping used in the Raw/Processed trees to organize curves on the photon E scale.
- **I₀**: a monitor channel used for normalization when enabled.

## Abbreviations used in the UI
- **TEY**: Total Electron Yield (usually sample drain current)
- **PEY**: Partial Electron Yield (electron current with a low-E cutoff, usually from a channeltron multiplier or a multichannel plate (MCP) detector)
- **TFY**: Total Fluorescence Yield (either a photodiode, or an MCP counting detector, or sum of all channels in an energy-dispersive detector)
- **PFY**: Partial Fluorescence Yield (photon-counting signal with energy filtering, typically a region of interest in an energy-dispersive detector)
- **I₀ (I0)**: the incident-beam monitor; in the app this usually means the **I₀ signal/curve** used for normalization.
- **BG**: background (baseline) model used for subtraction from the raw XAS spectra.
- **PCA**: Principal Component Analysis (variance-based decomposition of the multiple spectra arrays)
- **NMF**: Non-negative Matrix Factorization (non-negative components)
- **MCR-ALS**: Multivariate Curve Resolution – Alternating Least Squares (mixture model with constraints)

---

# Global controls
These buttons control file loading and global reset actions.

## **File → Open HDF5 file**
Opens one or more HDF5 files. Loaded files appear in the **HDF5 Structure** tree.

You can also drag and drop one or more `.h5`/`.hdf5` files directly onto the **HDF5 Structure** tree or onto any of the three main plotting areas (**Raw Data**, **Processed Data**, or **Plotted Data**). All drop targets use the same loader. Invalid files are skipped with a warning.

If a file with the same file name is already loaded, the program asks whether to refresh it from disk. Refreshing is non-destructive: existing processed/plotted work is kept where possible, and newly appended curves are added to the tree.

**Tip:** you can open multiple files at once; curves from all files can be selected and plotted together.

## **Close all**
Closes *all* opened files and clears all loaded data, trees, and plots. After the reset, EXACT returns to the **Raw Data** tab so the next session starts at the beginning of the normal workflow.

**Also available:** close a *single* file:
- In **HDF5 Structure**, right-click the top-level file item → **Close** (confirmation shown).

## **Clear all**
Resets the UI state without exiting the application. Typical effects:
- clears plotted curves (Plotted Data),
- clears current raw/processed selections and curves shown in plots,
- resets processing controls.

Opened files remain visible in the HDF5 tree, so you can reselect curves quickly. EXACT returns to the **Raw Data** tab after the reset.

## **Help**
Opens:
- **What is what?** (this document, describes all UI elements)
- **How to?** (describes typical workflows/recipes)
- **About**

## **Setup channels** and **Active beamline**
Opens the channel mapping dialog and shows which profile (beamline or branch line) is currently active.

**See also (How to):** *Fix wrong TEY/PEY selection (Setup channels)*

---

# Data loading and selection

## Setup channels (beamline profiles)
This dialog defines how the application recognizes roles such as **TEY / PEY / TFY / PFY**, **Energy**, and **I₀** based on dataset names/paths in the HDF5 file. It is used normally to define and use profiles specific for non-default beamlines (default is “FlexPES-A”)

### When to use it
- “All TEY data / All PEY data / …” selects the wrong curves (or nothing).
- The x-axis energy is not detected as expected.
- The default I₀ selection is not suitable for your files.

### Where mappings are stored
- A default mapping ships with the package: `docs/channel_mappings.json`
- Edits are saved to a per-user config file:
  `AppDataLocation/channel_mappings.json` (fallback: `~/.maxiv_exact/channel_mappings.json`)

### What it affects in the GUI
- Raw tab bulk selection:
  **All TEY data / All PEY data / All TFY data / All PFY data**
- Candidates shown in **Choose I₀**
- Energy lookup for plotting (x-axis)

### Practical guidance
- Treat the channel mapping as “how the software finds things” rather than “how the HDF5 is structured”.
- If your data uses different naming conventions, add the relevant substrings/candidates here.

---

## Settings (⚙)
The cog button next to **File** opens the global appearance settings.

- **Theme:** System, Light, or Dark.
- **UI font size:** Default, +1 pt, or +2 pt. This changes Qt interface text, not Matplotlib plot/figure fonts.

The choices are stored and restored the next time EXACT starts. When the UI font is enlarged, control heights, spacing, tab geometry, and important tree/list minimum widths are adjusted with it so labels remain readable.

---

## HDF5 Structure (tree in left panel)
This tree is for browsing the file contents and selecting specific datasets.

### Lazy loading
Tree nodes are populated only when expanded. This keeps large files responsive.

### Browsing metadata
Clicking scalar data shows its value or a text preview below the Raw Data plot. Double-click a text dataset to read or copy it in a read-only dialog.

Expand **Attributes** beneath a file, group, or dataset to see the attribute names. Select an attribute to preview its value below the Raw Data plot, or double-click it to read the full value. Large arrays show a summary in the preview. For the literature library, double-click `documentation/disclaimer` to read the full disclaimer.

### Checking items
Checking a supported 1D measurement dataset makes it available for the usual Raw Data and XAS processing workflows. Individually checked numeric or Boolean 1D datasets outside `measurement` are available for inspection in **Raw Data**.

### Closing a single file
Right-click a top-level file item → **Close** (with confirmation). Alternatively, select the HDF5 file to close and press “Delete”. 

---

# Data tabs and plot area
The right panel contains three main data tabs:
- **Raw Data**
- **Processed Data**
- **Plotted Data**

Each tab answers a different question:
- *Raw:* “What do I want to look at?”
- *Processed:* “How do I transform it (normalization/background/sum)?”
- *Plotted:* “How do I present/export it?”

All three tabs use the same basic plot/sidebar layout. The vertical divider is draggable, but the curve sidebar keeps a minimum width large enough for its controls. Beneath each curve list/tree, **Check all** and **Uncheck all** provide a fast way to show or hide every curve in that tab.

---

## Raw Data tab

Raw Data shows measured spectra at their original photon energies. Applied energy corrections, sums, and differences are shown in **Processed Data**.

To inspect a stored reference spectrum, open its HDF5 file and check the `y` dataset in **HDF5 Structure**. If its group contains a compatible one-dimensional `x` dataset, Raw Data uses those stored X values automatically. The right-hand Raw Data curve list shows the stored label, with the file and group as a suffix when labels match. For reference spectra, either tree can control visibility. **Clear all** resets both trees and the plot. Open files remain available for reselection. The axis shows **Photon energy (eV)** for EXACT reference-library records or when the X units are marked as eV. A standalone dataset or an incompatible pair uses **Data index**.
Purpose: select and inspect raw curves.

### Channel family selectors
Checkboxes:
- **All TEY data**
- **All PEY data**
- **All TFY data**
- **All PFY data**

These toggle visibility of all datasets matching the role substrings from the **active beamline profile**.

**Tip:** If these select nothing or the wrong curves, use **Setup channels** to adjust mappings.

### “All in channel”
- **All in channel:** checkbox + dropdown

The dropdown lists unique channel names (last component of dataset paths).  
When enabled, changing the dropdown switches the active channel selection across entries.

**When to use:** you want something else (I₀, energy, an encoder value, etc) across many entries.

### Raw curve tree (right side)

Double-click a curve name to choose its color. The color follows the spectrum between Raw Data and Processed Data for the current session, even if you hide it or clear the selection.
The right-hand tree groups loaded raw curves by energy region. Use the individual or region checkboxes for selective visibility, or use **Check all / Uncheck all** below the tree to toggle the complete Raw selection in one action.

### Raw plot
- Matplotlib toolbar is shown above the raw plot (zoom, pan, save, etc).

### Raw info line (below the plot)
A small text line under the plot displays a scalar value or short information for the currently displayed/selected 0d dataset (typically when browsing through HDF5 file metadata).

**See also (How to):** *Inspect many curves quickly (Raw Data selection)*

---

## Processed Data tab
Purpose: process visible curves (I₀ normalization, background handling, post-normalization), optionally create summed curves, then export or pass results to Plotted Data.

### Top row controls

#### **Normalize by I₀?**
When checked, each curve is divided by the corresponding **I₀ signal/curve** from the same entry.

**When to use:** Usually when a suitable I₀ monitor is available: it compensates for variations in incident photon flux, including temporary intensity changes such as storage-ring injection events. Background subtraction is handled separately.  
**Tips:** If you choose an unsuitable I₀ signal (candidate), the result can be noisy or distorted.

#### **Choose I₀**
Dropdown enabled only when **Normalize by I₀?** is checked.

Candidates come from the channel mapping profile.

#### **Spectra**
Choose **Sum spectra…**, **Calibrate E…**, or **Subtract spectra…**. Each action uses only the spectra currently drawn in **Processed Data**.

- **Sum spectra…** groups repeat scans and creates summed curves.
- **Calibrate E…** previews independent photon-energy shifts in eV. Apply corrections before enabling **Group BG**. Reopening the dialog shows the corrections already applied.
- **Subtract spectra…** previews one sample or a series minus a common reference, using the entered reference multiplier. The created curves retain the processing of the inputs at creation.


#### Summed groups: right-click menu (Processed Data tree)
When you create a summed curve using **Spectra → Sum spectra…**, it appears as a *group curve* in the **Processed Data** tree.
Right-click the group name to access:
- **Group info**: shows which curves were used to build the group.
- **Rename**: changes the group name (and updates the label in **Plotted Data** if that curve is present there).
- **Delete**: removes the summed group after an OK/Cancel warning. (Curves already passed to **Plotted Data** are not removed automatically.)

Difference curves have **Origin / processing information…**, **Rename…**, and **Delete** in the same tree. Select a single difference and use **Export** to save its photon-energy and difference columns. Export series members individually so each keeps its own energy grid. Export results you need after restarting EXACT.


#### **Group BG**
Enabled when you have two or more curves that you want to process *as a comparable group*.

**What it is for**  
Use **Group BG** when you want to compare a series of spectra (e.g. repeated scans, a time/temperature series, or multiple samples) and you don’t want the background handling and scaling to drift independently for each curve.

**What happens when you enable it**  
Group BG switches the app into a constrained group-processing mode and locks the relevant settings to keep the result comparable across the whole group:

- **Choose BG** is forced to **Auto**  
- **Subtract BG?** is forced **ON**  
- post **Normalize** is forced to **Area**

So the Processed Data plot shows a set of **background-subtracted, area-normalized** spectra processed in a consistent way.

**How the background is determined (conceptually)**  
Instead of fitting each curve completely independently, Group BG adjusts the automatic polynomial backgrounds with the goal that, across the group:

- the **post-subtraction scaling is comparable** (area-normalized output), and  
- the **pre-edge baseline behavior is consistent** enough to make curves directly comparable.

**When to use / when not to use**
- Use it for comparative plots and trend analysis across many similar spectra.
- Avoid it if each curve truly requires a different background model (very different baseline shapes or strong artefacts), because forcing consistency can hide genuine differences or introduce bias.

---

#### **Match pre-edge**
Enabled only when **Group BG** is active.

**What it does**  
Adds an extra group constraint that makes the **pre-edge region line up more consistently** across the selected curves (in practice: the pre-edge slope/offset after subtraction is aligned across the group).

**Why you might want it**  
Sometimes Auto polynomial backgrounds are “good enough” curve-by-curve, but the group comparison still looks messy in the pre-edge (small slope differences dominate the visual comparison). Match pre-edge is meant to reduce that distraction and make the group comparison clearer.

**Important caution**  
Match pre-edge can improve consistency, but it does so by allowing a more flexible adjustment of the background specifically to make the pre-edge align. Sanity-check that you are not introducing artificial structures or distorting real low-energy features. A good practice is to toggle it on/off and confirm that the edge-region features you care about remain stable.

**See also (How to):** *Compare multiple curves consistently (Group BG)*

#### **NEXAFS Fit / Trends…**

Opens a standalone analysis window for the current **Processed Data** selection. The button requires at least three spectra that completed **Group BG** with background subtraction and area normalization over comparable energy ranges. If the button is disabled, its tooltip gives the reason. The window works with the captured spectra and processing settings. To analyze a different selection or processing setup, open a new analysis from **Processed Data**.

##### Fit tab

- **Spectrum** selects an individual scan or the **Group average**. The arrows step through the list. **Display** switches between **Model preview**, **Reference**, **Pass 1**, and **Pass 2** as results become available.
- **Components** shows or hides individual curves in the plot. The table swatches match the curve colors. The lower plot shows the residual (processed data minus total fit) and rescales vertically to the visible energy range.
- **Name** and **Pos. (eV)** sort the table by component number and by the displayed energy, respectively. Click again to reverse the order. The **All** row stays at the top.
- **Add Gaussian**, **Add IP**, and **Remove selected** change the component list. The model requires at least one IP step. **Type** selects the error-function or arctangent shape for each IP step. Edit positions, FWHMs, and areas or heights in the table. You can also drag a colored handle at a Gaussian peak or IP-step midpoint horizontally for energy or vertically for area or height. Release on the plot to apply the edit. If handles overlap, select the desired row first.
- **Mode** sets a parameter to **F** (fixed at its model value), **S** (one value shared across the group in Pass 2), or **I** (independent). Shared and independent parameters both vary in the reference fit and Pass 1. Gaussian areas are always independent. IP heights can be shared or independent. The **All** row sets a mode for the applicable entries in a column. **Advanced constraints…** sets optional position and FWHM bounds.
- **Fit interval (eV)** sets the energy limits for fitting. **Fit reference** fits the selected spectrum or group average. **Run Pass 1** fits each spectrum independently. **Run Pass 2** fits the group simultaneously. **Cancel fit** stops a running fit and preserves earlier results.
- **Diagnostics…** reports convergence, residual RMS, solver stop details, parameters at or near bounds, and warnings about poor conditioning when available. A fit can converge at a bound. A finite, feasible result that stopped before convergence is provisional. Model or constraint edits mark affected earlier fits as outdated.

##### Trends tab

- **Plot** selects a Gaussian area, center, or FWHM, an IP height, position, or derivative FWHM, or a Gaussian area ratio. Use Ctrl or Shift to select multiple components. For a ratio, select two distinct Gaussians under **Numerator** and **Denominator**. Ratios are undefined when the denominator area is at or below the larger of 10⁻¹⁵ area units and 10⁻¹⁰ of the largest absolute denominator area for that pass and convergence status.
- **Results** selects either pass or both for plotting. **Results…** opens the read-only fit values and diagnostics. **X axis** switches between **Spectrum index** and values entered in **Experimental parameters…**. A spectrum without an experimental value is omitted from the experimental-axis plot.
- **Line style** offers **Points**, **Lines**, and **Smooth**. Lines and Smooth retain the original fitted points and break at unavailable results or ambiguous X values. The style affects only the plot. **Show provisional fits** includes usable, nonconverged values as crosses. Failed fits are excluded from the plot.

##### Save and export

- **Analysis files** loads or saves a JSON configuration and saves a complete HDF5 analysis. Use **File → Open NEXAFS analysis session** in the main window to reopen a complete analysis independently of the source scans.
- **Export Pass 1…** or **Export Pass 2…** on the **Fit** tab saves one ZIP for the whole group and identifies the selected pass before saving. It includes all components, even if they are hidden on the plot. Outdated or provisional fit values require confirmation.
- In **Trends → Export**, **Export fitted parameters…** writes the available pass results and **Export selected trends…** writes the selected trend data. These CSV files include status and units.

**See also (How to?)** *Fit a NEXAFS series and inspect trends*.

#### **FY Analysis**

**FY Analysis** opens a menu with **FL Map Analysis…** and **SA Correction…**. **FL Map Analysis…** opens an independent fluorescence-detector-map window: inspect the 2D map and emission spectra, select fluorescence ROIs to obtain excitation spectra, and optionally fit emission peaks across the scan. You can send measured ROI spectra or fitted peak-area spectra to Processed Data. A fit is not required to explore ROIs. See **FY Analysis: fluorescence maps and experimental correction** below for the controls, and **How to? → Analyze fluorescence-detector maps (FL Map Analysis)** for the guided workflow. **SA Correction…** is experimental and still work in progress; it displays a confirmation warning before opening.

#### **Pass**
Colors chosen in Raw Data or Processed Data stay in those tabs. **Pass** assigns colors from the Plotted Data palette.

Sends the visible processed spectra to **Plotted Data**. Each spectrum keeps its displayed intensity values and its own energy grid. Curves already passed are skipped.

**When to use:** you want to style/export from Plotted Data and keep multiple curves together.

#### **Export**
Exports processed data to CSV. Works for individual curves, not a group. Group CSV export is possible from the Plotted Data tab.

**See also (How to):** *Make a single clean processed curve* and *Sum curves*

### Processed curve tree (right side)

Double-click a curve name to choose its shared Raw Data and Processed Data color.
The right-hand tree controls which processed curves are visible. **Check all / Uncheck all** below the tree toggles the whole processed set. The button row is aligned with the bottom processing controls.

### Background and post-normalization controls (bottom row)

#### **Choose BG** — None / Auto / Manual
- **None**: no background model
- **Auto**: polynomial pre-edge background
- **Manual**: anchor-based adjustment (built on top of an automatic estimate)

#### **Poly degree**
Polynomial degree for Auto/Manual background.

#### **Pre-edge (%)**
Pre-edge region length (percent of energy span) used for baseline fitting.

#### **Subtract BG?**
Shows BG-subtracted curves when enabled.

#### **Normalize** — None / Max / Jump / Area
Post-normalization scaling (enabled/disabled depending on mode).


---

## Plotted Data tab
Compare measured and reference spectra, explore spectral features and possible assignments, and prepare figures and data exports. Scientific processing takes place in **Processed Data**.

### Plotted curve list (tree on the right)
Here you can manage which curves are shown and how they look. Each row corresponds to one curve currently loaded into Plotted Data.

#### What you can do there

- Show / hide curves (visibility toggle per curve).
- Reorder curves by drag-and-drop (this affects plot order and legend order).
- Change appearance per curve:
-- color,
-- line style (solid / dashed / markers, depending on the control),
-- line width / marker size (depending on the control).
- Remove a curve from the plotted set (delete/remove control on the row).
- Bookmark an eligible measured curve in the [personal experimental library](#xas-reference-libraries-load-reference). Loaded references cannot be bookmarked again.

#### Selection behavior

Selecting an item in the list makes that curve the “active” curve for certain actions (e.g. operations that act on one curve at a time, like naming in user-defined legend mode).

**Tip:** If you want a consistent export order and legend order, set it here by reordering the curves before exporting.

Use **Check all / Uncheck all** below the list to show or hide the complete plotted set without changing the curve order.

### Top row controls

#### Legend
Dropdown: **Legend**
- **None**
- **User-defined**
- **Entry number**

Behavior:
- **User-defined**: rename labels by clicking legend entries.
- **Entry number** shows scan numbers for experimental curves and stored titles for reference spectra.

**Tips:** If Legend is **None**, CSV export from Plotted Data is blocked (there is no naming scheme).

#### Annotation
Checkbox: **Annotation**
- shows/hides one annotation box,
- right-click to edit text/style,
- drag to reposition.

### Curve manipulation

Use the blue toolbar buttons to adjust individual curves for visual comparison. Hovering highlights a nearby curve temporarily. Click it to keep it active for mouse and numerical adjustments, or click empty plot space to clear the selection.

| Toolbar mode | Mouse action | Result |
|---|---|---|
| <img src="../../assets/help-curve-vertical.png" width="18" height="18" alt=""> **Vertical curve manipulation** | Left drag | Shift up or down |
| **Vertical curve manipulation** | Right drag up or down | Expand or compress intensity |
| <img src="../../assets/help-curve-horizontal.png" width="18" height="18" alt=""> **Horizontal curve manipulation** | Left drag | Shift along the photon-energy axis |

The floating **Curve manipulation** dialog shows the active curve's **Scaling factor**, **Vertical displacement**, and **Visual energy shift (eV)**. Dragging updates these fields. Enter values and click **Apply** for a precise adjustment. Vertical scaling doubles for every 100 pixels dragged upward and halves for every 100 pixels downward. It pivots around the fifth percentile of the original finite intensities, a graphical anchor that carries no scientific background estimate.

| Control | Effect |
|---|---|
| **Undo** or **Ctrl+Z** | Reverse the latest adjustment or reset. A numerical field keeps its own text undo. |
| **Reset curve** | Restore the active curve's scale, displacement, and visual energy shift. |
| **Reset all** | Restore individual adjustments for all curves. |

These controls preserve the underlying arrays, curve styles, and Waterfall settings. Closing the dialog preserves adjustments and undo history for curves still in the plot. **Home** fits the displayed curves, including curves moved outside the current view.

The signed visual energy shift appears on the affected curve's legend entry to **0.01 eV** and disappears when it rounds to zero. Graphical exports show it when the legend is visible. CSV export and PCA use the original photon energies. Use **Processed Data → Spectra → Calibrate E…** to change the energy scale used for scientific processing. For **Match intensity to…**, see **How to? → Adjust and match curves visually**.

### Waterfall and grid
Checkbox + slider/spinbox (enabled only when Waterfall is enabled).  
Applies a uniform vertical offset to separate visible curves in list order. Turning it off removes the Waterfall offsets. Individual curve adjustments remain active.
Changing the offset or toggling Waterfall keeps the current energy range and rescales the intensity axis. Use **Home** to see the full energy range with the current offsets.

**Grid** dropdown: `None / Coarse / Fine / Finest`

### XAS reference libraries (Load reference)

**Plotted Data → Load reference** opens the spectrum libraries. The separate [X-ray Reference](#x-ray-reference) tab provides atomic scattering and attenuation data.

| | Experimental | Literature |
|---|---|---|
| Source and access | Bundled seed plus your saved measurements in a writable personal copy. | Optional, independently maintained HDF5 library opened read-only. Distributed separately from EXACT. |
| Typical use | Reuse measured standards and compare experiments. Eligible spectra can be exported numerically or sent to PCA. | Explore spectral features and possible chemical states. Overlay and export figures. EXACT excludes these spectra from CSV and PCA and blocks bookmarking them in the personal library. |

Loaded references use their stored labels by default. See **How to? → Use reference spectra (Load reference)** for selection, previews, metadata, session acceptance, and personal library management.

### Export/Import

**Export CSV** saves eligible visible curves using **Displayed intensities** or **Original intensities**. **Import CSV** adds curves from an existing CSV. The legend supplies column names. **Entry number** requires resolvable identifiers, **User-defined** requires assigned names, and **None** blocks export. See **How to? → Export plotted curves to CSV** for exactly which adjustments are included and how to align different energy grids.

### PCA (decomposition window)
Button: **PCA**

This opens the **decomposition window** and (optionally) sends curves from Plotted Data to it. Although the button is labelled **PCA**, the window contains the broader PCA/NMF/MCR-ALS and anchor-based decomposition workflow.

##### Role in the workflow
Use these tools when you have a series of comparable spectra and want to examine dominant variations, estimate the number of significant components, or model the series using non-negative or constrained components. Detailed guidance on PCA, NMF, MCR-ALS, anchors, constraints, diagnostics, and interpretation is available from **Help inside the decomposition window**.

All transferred spectra must share identical original photon-energy values in the same order. Transfer uses the original intensities received by Plotted Data, so visual shifts, displacement, and scaling cannot change the analysis inputs.

##### What happens when you click PCA
- Eligible visible curves are transferred to the decomposition window. Literature reference curves are excluded.
- If no curves are visible, you can still open the decomposition window and load its own data.

##### Requirements enforced by the app (transfer from Plotted Data)
The transfer is blocked unless:
- **Waterfall** is OFF (individual visual adjustments may still be active),
- post **Normalize** is **Area** for all selected curves (ensures comparability),
- **Legend** is not **None** and curve names are resolvable (needed to label spectra in the decomposition window).

**See also (How to):** *Send curves to PCA / decomposition window*

### Clear Plotted
Removes all curves from Plotted Data without changing Raw/Processed selections.



# X-ray Reference

The separate **Reference** tab at the far right provides built-in atomic X-ray reference data. It is independent of the user-maintained **Reference Spectra Library** used for measured spectra in Plotted Data.

## Main controls

- **Element:** choose an element from the periodic-table selector.
- **Compound(s):** type one chemical formula, or several formulas separated by commas (for example `CoO, Co2O3, Co3O4`), and press **Enter**. Valid formulas switch the Reference tab to compound mode and are plotted together. Up to eight compounds can be compared at once.
- **Source:** choose **Henke / CXRO**, **Chantler / XrayDB**, or **Henke + Chantler** when both sources contain the selected quantity.
- **Quantity:** choose `f₁`, `f₂`, one of the Chantler mass-attenuation coefficients, or **μ compare**. **μ compare** overlays `μ photo`, `μ incoh` and `μ total` for one Chantler element or one compound. Hover over the current Source or Quantity entry for a short definition.
- **Photon energy:** sets the dashed vertical cursor. The cursor can also be dragged directly on the plot. Circular markers show the intersections with the visible reference curves, and the value table below the plot updates continuously.
- **Full source range:** normally the plot opens in the soft-X-ray region up to 2500 eV. Enable this to expose the full tabulated source range.
- **Legend:** show or hide the legend. In comparison mode the legend is draggable.

## Reference quantities

- **Photon energy, E (eV):** X-ray photon energy on the horizontal axis. The frozen database preserves the full original source ranges; 2500 eV is only the default soft-X-ray display limit.
- **f₁ (electrons):** full real atomic scattering factor. **Henke/CXRO** tabulates full `f₁` directly. **Chantler/XrayDB** stores the anomalous real correction `f′`, so EXACT displays `f₁ = Z + f′` for direct comparison with Henke. The original Chantler `f′` remains unchanged in the frozen database.
- **f₂ (electrons):** imaginary, absorptive part of the complex atomic scattering factor. It is closely related to X-ray absorption and changes strongly at absorption edges. Available from both **Henke/CXRO** and **Chantler/XrayDB**.
- **μ photo (cm²/g):** photoelectric mass attenuation coefficient: attenuation caused by photoabsorption per unit mass density. Available from **Chantler/XrayDB**.
- **μ incoh (cm²/g):** incoherent-scattering contribution to the mass attenuation coefficient. Available from **Chantler/XrayDB**.
- **μ total (cm²/g):** total mass attenuation coefficient tabulated in the Chantler/XrayDB dataset. Available from **Chantler/XrayDB**.
- **μ compare:** overlays `μ photo`, `μ incoh` and `μ total` for the same element or a single compound, using one log-scale axis and one photon-energy cursor. It is intentionally disabled when several compounds are active, to avoid an ambiguous 3 × N curve plot.

## How total attenuation is composed

For the Chantler attenuation data used by EXACT, the total attenuation coefficient is the sum of photoelectric absorption, coherent (Rayleigh) scattering and incoherent (Compton) scattering:

$$\mu_{\mathrm{total}} = \mu_{\mathrm{photo}} + \mu_{\mathrm{coh}} + \mu_{\mathrm{incoh}}$$

The same decomposition applies to the **mass attenuation coefficients** shown in EXACT after division by density:

$$\left(\frac{\mu}{\rho}\right)_{\mathrm{total}} = \left(\frac{\mu}{\rho}\right)_{\mathrm{photo}} + \left(\frac{\mu}{\rho}\right)_{\mathrm{coh}} + \left(\frac{\mu}{\rho}\right)_{\mathrm{incoh}}$$

Here `μ coh` denotes coherent (**Rayleigh**) scattering and `μ incoh` denotes incoherent (**Compton**) scattering. This equation describes the **physical decomposition** of the total attenuation coefficient. The frozen XrayDB/Chantler tables bundled with EXACT, however, provide only three attenuation channels as independent arrays: `μ photo`, `μ incoh` and `μ total`. A separate `μ coh` channel is **not present in the downloaded Chantler table used by EXACT**, so it cannot be selected or plotted directly in the Reference tab. Its contribution is contained implicitly in `μ total` and can only be inferred as `μ total − μ photo − μ incoh`.

In the soft-X-ray range for which EXACT is primarily intended, coherent (Rayleigh) scattering is generally a very small contribution compared with photoelectric absorption, and is often also small compared with the incoherent (Compton) contribution. This is why the available `μ total` curve can lie almost exactly on top of `μ photo + μ incoh`. The **μ compare** mode therefore shows the three quantities that are actually tabulated in the bundled database; it should not be read as a plot of every physical attenuation channel separately.


## Chemical composition and compound mass attenuation

Compound mode currently calculates **only Chantler/XrayDB mass attenuation coefficients**. Henke/CXRO and compound `f₁`/`f₂` are intentionally not used for this calculation.

The formula parser accepts element symbols, positive stoichiometric numbers and nested parentheses. Examples include `Co2O3`, `LiFePO4`, `Al2(SO4)3` and fractional stoichiometry such as `La0.7Sr0.3MnO3`. To compare several materials, enter comma-separated formulas, for example `CoO, Co2O3, Co3O4`; EXACT plots one Chantler mass-attenuation curve for each formula, using the same selected quantity and photon-energy cursor. Up to eight compounds can be shown together. Duplicate formula entries are removed. Weight-percent mixtures, unknown `x` concentrations, ionic charges and hydrate-dot notation are not yet supported. The parsing scope follows the chemical-formula approach used in **XAFSmass / ParSeq-XAS**, but EXACT implements only this narrower stoichiometric subset locally.

From the formula, EXACT calculates each element's **mass fraction** `wᵢ` using the elemental molar masses in the bundled reference database. The compound mass attenuation coefficient is then constructed with the standard mixture rule:

$$\left(\frac{\mu}{\rho}\right)_{\mathrm{compound}} = \sum_i w_i \left(\frac{\mu}{\rho}\right)_i$$

This calculation is available for:

- **μ photo / ρ:** photoelectric mass attenuation coefficient.
- **μ incoh / ρ:** incoherent (**Compton**) scattering contribution to the mass attenuation coefficient.
- **μ total / ρ:** total Chantler/XrayDB mass attenuation coefficient.

All are displayed in **cm²/g**. **Density is not required** for the displayed mass attenuation coefficient. Density would only be needed later to convert mass attenuation to the linear attenuation coefficient or to an attenuation length:

$$\mu = \rho\left(\frac{\mu}{\rho}\right), \qquad \lambda = \frac{1}{\mu}$$

Each compound curve is built from the elemental Chantler tabulations over their common energy range. The existing Photon energy cursor works for all compound curves together, and the live-value table reports one value per compound. For a single compound, the parsed molar mass and elemental mass fractions are shown below the formula field; for several compounds, the active formulas are summarized there and the detailed composition information is available in the tooltip.

## Source conventions

**Henke / CXRO** and **Chantler / XrayDB** remain separate source datasets. **Henke + Chantler** overlays the two independent curves; EXACT does not average or merge them. For `f₁`, the overlay compares Henke's tabulated full `f₁` with `Z + f′` derived from Chantler/XrayDB. The bundled database is local and frozen, so normal use of the Reference tab does not require internet access.


---

# FY Analysis: fluorescence maps and experimental correction

The **FY Analysis** menu is in **Processed Data**. It contains **FL Map Analysis…** (the fluorescence-detector workflow described below) and **SA Correction…** (an experimental, work-in-progress tool). FL Map Analysis can be opened without selecting a PFY curve in Processed Data.

## FL Map Analysis: layout and controls

**FL Map Analysis** is a separate window for energy-dispersive fluorescence-detector maps. A map contains successive detector spectra recorded at different incident photon energies. On the left, the 2D map has **incident energy or scan index** horizontally and **fluorescence detector channel or calibrated emission energy** vertically. The lower trace is the excitation spectrum integrated over the selected fluorescence ROI. On the right, the averaged detector spectrum is shown together with peak-fitting controls and a peak-parameter table.

- **File → Open HDF5…** loads a fluorescence detector file; drag-and-drop is also supported. **Reload same** reloads the source and **Close HDF5** closes it. The fluorescence file need not contain incident-energy metadata.
- **Detector spectrum → Incident E / Avg ±** selects the incident position (nearest recorded spectrum) and the number of neighboring spectra on *each* side used to display the averaged fluorescence spectrum. The averaging does not change the original map.
- **Excitation spectrum → FL E / ROI ± ch** selects the fluorescence center and ROI half-width in detector channels. The excitation curve below the map sums all included detector channels at each incident point; the endpoint channels are included. Move the guides on the map or edit the numeric controls to compare ROIs.
- **Map display → Map** chooses **Original**, **Fitted**, **Residual**, or **Component** (the latter options require map-fitting results). **Component** reveals a component selector. The **Vertical** and **Horizontal** checkboxes show/hide the corresponding map guides; they do not disable ROI selection.
- **Fit display → Pass / Model** chooses the batch-fit pass and the detector-spectrum overlay (reference configuration or batch-fit result), when available. **Axes → Ranges…** controls map display limits; **Axes → Calibration…** controls the incident-energy and detector-energy coordinates.
- **Calibration:** with a matching master scan, EXACT prefers the valid measured `pcap_energy_av` array and can use `mono_traj_energy` instead. Without a valid energy association, the horizontal coordinate is the **scan index**, not an assumed energy range. **File → Associate master scan…** can link a detector map to a master file and entry. The calibration dialog displays the current source, lets you choose measured versus nominal master energy, and also offers manual incident endpoints. Editing manual endpoints replaces the current association for that map; reloading returns to the original source-derived state. Detector channel-to-eV calibration is **separate** from incident-energy calibration. Neither changes the source HDF5 data.
- **Add peak / Remove peak / Fit spectrum / Undo fit** work with the displayed detector spectrum and editable Gaussian peak table. Initial automatically estimated peaks are *guesses*, not chemical identifications. **Center**, **Area**, **FWHM**, and freedom checkboxes describe the fit components; fitting a reference spectrum establishes starting parameters for a full-map fit.
- **Fit settings…** configures the background (constant or linear), incident-spectrum bin size for map fitting, and a preferred Gaussian FWHM interval with soft penalties outside the interval. **Fit map** fits successive incident bins; the progress bar and **Abort** control the operation. **Trends…** reviews fitted peak areas/centers/widths and provides optional trend-constrained **Pass 2** after the independent **Pass 1**.
- **File → Load/Save peak configuration…** exchanges peak-model settings. **Export fitted spectra (CSV)…** and **Save/Load fitted analysis (HDF5)…** handle fitted-analysis results. These operations differ from exporting the displayed measured ROI.
- **File → Send ROI spectrum to Processed Data** sends a **snapshot of the measured ROI excitation spectrum**. It is enabled only for the **Original** map with a valid calibrated incident-energy axis; it never silently sends data from a different map representation. Change the ROI and repeat to compare several XAS shapes. Each transfer is independent and is **not automatically I₀-normalized**.
- **File → Send fitted spectra to Processed Data…** offers selected fitted fluorescence components after a map fit. This is distinct from sending the directly integrated measured ROI and also does **not** apply I₀ normalization. Transferred names include the verified master entry (e.g. `entry5270`) when available.

**Important:** A map's fluorescence-detector calibration (emission energy) and the incident photon-energy scale are different axes. Accurate incident energies are required before transferring curves to Processed Data. A transferred ROI is a measured *channel sum*; a fitted component is a model-derived peak signal. Neither is automatically corrected for detector-rate effects, I₀ variations, or fluorescence self-absorption.

## SA Correction — work in progress

**SA Correction…** is an experimental, incomplete self-absorption-correction workflow. It is available only under specific Processed Data/PFY and I₀-normalization conditions. A confirmation warning appears before opening it. It is provided for exploratory use, **not** as a validated routine correction for scientific publication. The correction does not silently replace the main-window data.

## Generic 1D datasets outside measurement

In **HDF5 Structure**, individually checking a supported numeric or Boolean 1D dataset outside `measurement` plots it in **Raw Data** against **data index** (0, 1, 2, …) by default. A compatible `y` dataset uses its sibling `x` values and becomes available in **Processed Data** when its axis is recognized as photon energy in eV. Normal measurement channels retain their existing photon-energy axes. Bulk channel-family selection remains focused on normal measurement channels, so it does not automatically select thousands of metadata items. Non-numeric, scalar, and multidimensional datasets are not treated as ordinary 1D curves.
