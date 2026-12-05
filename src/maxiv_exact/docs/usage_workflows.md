# Load and inspect data

## Quickstart
You’ve just opened EXACT and want to get from “a file on disk” to “a curve I can trust”.

Start simple:

1) Choose **File → Open HDF5 file** and select your file(s). The file(s) appear in the **HDF5 Structure** tree.
2) Go to **Raw Data** and make your first broad choice: *which kind of signal do I want to look at?*  
   - If you’re after an electron-yield view, try **All TEY data** or **All PEY data**.  
   - If you’re working with fluorescence, try **All TFY data** or **All PFY data**.  
   - If you already know the exact channel name you need across many entries, enable **All in channel** and pick it in the dropdown.  
3) Switch to **Processed Data** and decide what “clean” means for your case:
   - Do you need normalization by the incident-beam monitor (**Normalize by I₀?** + **Choose I₀**)?
   - Do you need a baseline/background correction (**Choose BG**, **Pre-edge (%)**, **Poly degree**)?
   - Do you want to *see* the BG‑subtracted result (**Subtract BG?**)?
   - Do you want a defined scaling for comparisons (**Normalize**, often **Area**)?
4) When the processed curve looks right, either:
   - click **Export** (best when you are exporting one curve), or
   - click **Pass** to move curves into **Plotted Data**, where you can style, reorder, annotate, and export multiple curves together.

**Controls used (What is what?):** *Raw Data tab*, *Processed Data tab*, *Export*, *Pass*

### Abbreviations used below (quick reference)
- **TEY**: Total Electron Yield
- **PEY**: Partial Electron Yield
- **TFY**: Total Fluorescence Yield
- **PFY**: Partial Fluorescence Yield
- **I₀ (I0)**: incident-beam monitor; in practice you select the **I₀ signal/curve** to normalize your spectra
- **BG**: background (baseline) model/subtraction
- **PCA**: Principal Component Analysis
- **NMF**: Non-negative Matrix Factorization
- **MCR-ALS**: Multivariate Curve Resolution – Alternating Least Squares

## Load an HDF5 file and orient yourself
1. Choose **File → Open HDF5 file** or drag an `.h5` / `.hdf5` file onto the **HDF5 Structure** tree or any main plotting area.
2. Expand the file only as far as you need. The tree is lazy-loaded, so opening a large file does not require expanding every group.
3. Start in **Raw Data**. For a standard measurement, try one detector-family selector (TEY/PEY/TFY/PFY) before manually checking individual datasets.
4. If you want to inspect a scalar or text metadata item, click it in the HDF5 tree; its value is shown below the Raw plot when supported.
5. If a detector-family selector picks the wrong channel, do not compensate manually for every scan—fix the **Setup channels** profile first.

You can open several files together and compare curves across them. Use the file-level right-click **Close** action when you want to remove only one file without clearing the whole session.

**Controls used (What is what?):** *File → Open HDF5 file*, *HDF5 Structure*, *Raw Data*, *Setup channels*

## Adjust the interface for your screen
Use the **⚙ Settings** button when you want a different application theme or larger interface text. Theme and UI font size are remembered between sessions. Enlarging the UI font also enlarges the relevant control geometry; Matplotlib plot fonts are unchanged.

If you want to restart the workflow, **Clear all** keeps the opened HDF5 files but resets the working state, while **Close all** also closes the files. Both return you to **Raw Data**.

**Controls used (What is what?):** *Settings (⚙)*, *Clear all*, *Close all*

---

## Fix wrong TEY/PEY selection (Setup channels)
If **All TEY data** (or another detector-family selector) selects nothing or clearly selects the wrong signal, the file’s channel naming may not match the current channel profile.


**How to fix it:**
1) Click **Setup channels**. Think of this dialog as the app’s “dictionary” for your file naming conventions.  
2) Pick the profile that is closest to your data (for example, a FlexPES profile).  
3) If needed, adjust the substrings/candidates so that the app can correctly recognize TEY/PEY/TFY/PFY and suitable I₀ candidates.  
4) Save/apply, confirm the label **Active beamline:** shows what you expect, then go back and try **All TEY data** again.

If the selector now lights up the right curves, you’re done.

**Controls used (What is what?):** *Setup channels (beamline profiles)*, *Channel family selectors*

---

## Inspect many curves quickly (Raw Data selection)
For datasets with many entries—such as repeated scans, a temperature series, or a map—the Raw Data tab lets you select related curves without checking each dataset individually in the HDF5 tree.

### Option A: “show me all curves of a detector family”
If you want the “standard” signals:
- Click **All TEY data** (or PEY/TFY/PFY).

You’ll immediately see the family of curves, which makes it easy to spot outliers, drift, bad scans, or obvious trends before you process anything.

### Option B: “follow one channel across many entries”
If you know you always want the same channel name:
- Enable **All in channel**, then choose the channel in the dropdown.

This is great for non-standard channels, monitor signals, or anything that isn’t reliably captured by the TEY/PEY/TFY/PFY grouping.

For a quick global visibility change, use **Check all / Uncheck all** below the right-hand curve tree. The same pair is available in Processed Data and Plotted Data.

**If nothing sensible shows up:** go back to **Setup channels** and fix the mapping first.

**Controls used (What is what?):** *Raw Data tab*, *Channel family selectors*, *All in channel*

---

## Inspect other 1D HDF5 datasets (metadata and diagnostics)

1. Open an HDF5 file and expand its hierarchy in **HDF5 Structure** only as far as necessary.
2. Check an individual **numeric or Boolean 1D** dataset, even when it is not under `measurement`. For example, `Scan_5270/Metadata/I0 instant current/READ/value` may contain two measured values.
3. In **Raw Data**, standalone curves are plotted against their **data index**. For a compatible X–Y pair, check `y` to plot it against the stored `x` dataset.
4. Generic arrays are for inspection. A compatible X–Y pair with a recognized photon-energy axis in eV can also be used in Processed Data. For normal measurement channels, use the standard family and channel selectors.


---

# Process spectra

## Understand the processing order
The controls in **Processed Data** are easier to use if you think of them in their numerical order:

1. Start from the selected raw detector signal.
2. Optionally divide by **I₀**.
3. Optionally create a summed curve from repeated scans.
4. Estimate a background (**None / Auto / Manual**).
5. Optionally subtract that background.
6. Optionally apply post-normalization (**Max / Jump / Area**).
7. Export one result directly or **Pass** comparable curves to **Plotted Data**.

There is no requirement to enable every step. For example, a quick quality check may need no background treatment at all, whereas a multi-spectrum comparison may benefit from background subtraction and a common normalization.

## Choose I₀ normalization sensibly
I₀ normalization is useful when the monitor really represents variations in incident photon flux for the spectrum being analyzed.

1. Enable **Normalize by I₀?**.
2. Inspect the candidates in **Choose I₀** and select the monitor appropriate for your beamline/profile.
3. Compare the result with normalization off. The expected effect is usually removal of incident-flux variation, not creation of new spectral structure.
4. If the normalized spectrum becomes unexpectedly noisy, strongly distorted, or discontinuous, check the chosen I₀ channel and the channel profile before changing background parameters.

I₀ normalization and post-normalization are different operations: **I₀** corrects the spectrum using a measured incident-beam signal, while **Max / Jump / Area** rescales the already processed spectrum for comparison.

**Controls used (What is what?):** *Normalize by I₀?*, *Choose I₀*, *Setup channels*, *Normalize*

---

## Make a single clean processed curve
This workflow is for the common situation: you’re not trying to compare 50 curves yet—you just want *one* spectrum that is corrected, readable, and exportable.

1) In **Processed Data**, decide whether you need incident-beam normalization.  
   If yes: enable **Normalize by I₀?** and pick the correct **I₀ signal/curve** in **Choose I₀**.  
2) Choose how to deal with baseline/background:
   - **Auto** is the normal starting point.
   - Adjust **Pre-edge (%)** and **Poly degree** if the baseline fit is clearly wrong.
   - Use **Manual** only if you really need anchor-style correction.  
3) Decide what you want to look at:
   - Enable **Subtract BG?** if you want the BG-subtracted spectrum.
   - Disable it if you want to keep the baseline in the displayed curve.  
4) If your next step is comparison (or PCA later), choose a stable scaling via post **Normalize** (often **Area**).  
5) When the curve looks right:
   - **Export** if you’re exporting one curve, or
   - **Pass** if you want to assemble a figure or export multiple curves from Plotted Data.

**A practical note:** Processed‑tab **Export** is intentionally strict—if multiple curves are visible, export from **Plotted Data** instead, or create a summed curve first.

**Controls used (What is what?):** *Processed Data tab*, *Choose BG*, *Subtract BG?*, *Normalize*, *Export*, *Pass*

---

## Sum curves
Summation is what you reach for when you have repeats: several scans that are “the same measurement”, just noisy or slightly shifted, and you want one cleaner curve.

Use **Spectra → Sum spectra…** to combine repeated scans into a representative curve.

**How it works in practice:**
1) In **Processed Data**, make sure the curves you want are visible.  
2) Choose **Spectra → Sum spectra…** and build one or more groups (each group becomes one summed curve).
3) Name each group—those names become the new curve names.  
4) Confirm.

Behind the scenes, the app uses the overlapping energy range, interpolates onto a common grid, and then sums. If **Normalize by I₀?** is enabled, that normalization happens before the summation.

If you don’t get a summed curve, it usually means the curves don’t overlap in energy enough to build a shared grid.

**Controls used (What is what?):** *Spectra*, *Normalize by I₀?*, *Export*

## Calibrate photon energy and subtract a reference

1. In **Processed Data**, check the spectra you want to use. With **Group BG** off, choose **Spectra → Calibrate E…**. Enter the correction for each spectrum and check the preview. Choose **Apply** to keep the corrections.
2. For a sample and substrate comparison, choose the monitor channel and enable **Normalize by I₀?**. For a Group BG series, enable **Group BG** and leave **Subtract BG** on. Check the plotted curves before subtracting.
3. Choose **Spectra → Subtract spectra…**. Select **Single** for one sample or **Series** for all other visible spectra. Choose the reference, adjust its multiplier if needed, and check the dashed previews. Choose **Create** to add the differences.
4. Use **Origin / processing information…** on a difference to inspect the inputs and settings. The saved curve is a snapshot of those inputs. Select it alone and use **Export** to save a CSV before restarting EXACT.

After summation, you can manage the new group directly in the **Processed Data** tree: right-click the group name for **Group info**, **Rename**, or **Delete**.

---

## Compare multiple curves consistently (Group BG)
Once you move from “one nice curve” to “a set of curves I want to compare”, the risk changes: tiny differences in baseline handling can dominate your interpretation.

That’s what **Group BG** is for: it puts the app into a consistent group mode so the set behaves like a set.

**A good mental model:** “I want these curves to be processed the same way, so I can focus on real spectral differences.”

1) In **Processed Data**, make two or more curves visible—the ones you want to compare.  
2) Enable **Group BG**. The app locks into a consistent mode:
   - **Choose BG = Auto**
   - **Subtract BG? = ON**
   - **Normalize = Area**  
3) If the pre-edge region still looks uneven and distracts from the comparison, enable **Match pre-edge** to align pre-edge baseline/slope more consistently.  
4) Click **Pass** to move the group into **Plotted Data** for styling, ordering, annotation, and export.

**Controls used (What is what?):** *Group BG mode*, *Match pre-edge*, *Pass*

---

# Fit a NEXAFS series and inspect trends

## Prepare the spectral group

1. In **Processed Data**, select at least three spectra with comparable energy ranges. Enable **Group BG** and leave **Subtract BG** on. Group BG applies area normalization. Check that the processed curves are suitable for comparison.
2. Open **NEXAFS Fit / Trends…** when the button becomes available. If it stays disabled, use its tooltip to identify the processing or selection issue.

## Set up the model and fit the group

1. In **Fit**, select a representative scan or **Group average** as the reference. The average uses the shared energy interval. Set **Fit interval (eV)** to cover the resonances and edge region you want to model.
2. Build the model with **Add Gaussian** and **Add IP**, then adjust component values in the table or with the colored plot handles. A Gaussian area is its integrated contribution. An IP height is the step amplitude, and its FWHM is the width of the step derivative at half maximum.
3. Choose which parameters to fix, share, or vary independently. Use **Fit reference** to check the model and residual on the reference spectrum. A converged reference updates the starting model. Inspect the component values and **Diagnostics…** before proceeding.
4. Use **Run Pass 1** to compare independent fits. Use **Run Pass 2** to fit the group simultaneously with the configured constraints. Both passes use each spectrum’s native energy points, and Pass 2 gives each spectrum equal aggregate weight. Use **Display** and the **Spectrum** arrows to review the fits and residuals across the group. Editing a displayed parameter updates the common starting model and switches to **Model preview**. Rerun the affected passes before using results marked **outdated**.

Group BG puts the spectra on a common area scale, so the fitted areas describe **relative intensity redistribution**. Fitting uses the captured intensities directly, with no additional normalization or free baseline. Overlapping resonances, broad Gaussians, and IP steps can trade intensity with little change in the total fit. Inspect residuals, parameter bounds, and conditioning before interpreting an area or ratio. Gaussian contributions are empirical and can represent overlapping spectral features.

## Inspect trends and save the analysis

1. In **Trends**, choose a fitted quantity or a Gaussian area ratio and compare **Pass 1**, **Pass 2**, or both. Start with **Spectrum index**, or enter a name, unit, and per-spectrum values in **Experimental parameters…** and choose **Experimental parameter** under **X axis**.
2. Use **Results…** to check fit status. Enable **Show provisional fits** when investigating finite results that did not converge. **Line style** changes only how the points are shown. Export numeric trend values or fitted parameters as CSV from **Trends → Export**.
3. Under **Analysis files**, save a **configuration** to reuse the model and experimental values. Values match by source file and dataset identifier when loading the configuration. Save a **complete analysis** to retain the captured spectra, model, metadata, and fit results in one HDF5 file. Reopen it from **File → Open NEXAFS analysis session**.
4. To share fit curves, select **Pass 1** or **Pass 2** under **Display**, then click **Export Pass 1…** or **Export Pass 2…**. The ZIP contains a CSV and parameter JSON for each spectrum. The CSV includes processed intensity on the native energy grid, every component, the total fit, and the residual. Fit columns are blank at points excluded from fitting. The JSON records full-precision parameters, constraints, and diagnostics. The manifest identifies the pass and maps files to spectra. Failed spectra retain their processed data and status.

---

# Compose, compare, and export

## Prepare a publication-style plot (Plotted Data)
Use **Plotted Data** to compare measured and reference spectra, examine features, and prepare figures. Use **Processed Data** to calibrate, subtract backgrounds, or normalize spectra for analysis.

In Plotted Data you can treat curves like figure elements:
- choose naming via **Legend**,
- reorder curves for a sensible narrative,
- add annotation,
- choose grid and waterfall display,
- export the final dataset as CSV.

A typical “figure-making” rhythm:
1) Send curves in using **Pass** (from Processed Data).  
2) Pick a **Legend** mode:
   - **User-defined** if you want meaningful labels (“Sample A”, “Annealed 450°C”…),
   - **Entry number** if you want raw bookkeeping labels.  
3) Use the plotted curve list (tree on the right) to show/hide and reorder curves—this also controls legend order.  
4) Add **Annotation** when you want the figure to explain itself.  
5) Add a **Grid** if it helps reading values; use **Waterfall** when curves overlap too much.  
6) Export:
   - **Export/Import → Export CSV** for data,
   - Matplotlib toolbar Save for an image/PDF if you want a figure file.

**Controls used (What is what?):** *Plotted Data tab*, *Legend*, *Annotation*, *Grid*, *Waterfall*, *Export/Import*

---

## Adjust and match curves visually

Choose one of the two blue manipulation buttons on the **Plotted Data** toolbar and click a visible curve. Drag it on the plot or enter a value in the floating dialog and click **Apply**. See **What is what? → Curve manipulation** for mouse shortcuts and reset controls.

### Match intensity to…

An area-normalized reference may look almost flat next to a measured spectrum on a different intensity scale. To compare shapes near a resonance:

1. Zoom to the energy interval of interest, then activate curve manipulation and click the curve to adjust.
2. Click **Match intensity to…**, then click a different visible curve as the target.
3. Fine-tune the result with the mouse or numerical controls. Use **Esc** or **Cancel matching** before choosing a target, or **Undo** after a match.

The target stays as displayed. EXACT adjusts the source scale by comparing peak-to-peak ranges in the visible energy interval, including the target's current scale. Each curve needs at least two finite points and a positive intensity range there. Vertical displacements and Waterfall offsets do not enter the calculation. This is a visual comparison. Use scientific normalization in **Processed Data** when preparing data for analysis.

## Export plotted curves to CSV (Export/Import → Export CSV)

Show the curves you want to export and set **Legend** to **User-defined** or **Entry number**. Then choose the intensity mode:

| Visual adjustment | Displayed intensities | Original intensities |
|---|---|---|
| Individual intensity scaling | Included | Excluded |
| Individual vertical displacement | Included | Excluded |
| Waterfall offsets | Included | Excluded |
| Visual energy shift | Excluded | Excluded |

**Original intensities** retains scientific processing done before transfer to Plotted Data. Both modes start from the original photon-energy coordinates and leave the plot unchanged. Literature references are excluded from both modes. EXACT reports their exclusion and creates no CSV if only literature references are visible.

If the eligible curves have different grids, **Align to a common energy grid** asks for confirmation. EXACT uses the first eligible visible curve's points in the shared energy range and linearly interpolates the other curves there without extrapolation. Cancel and export one visible curve at a time to keep each native grid. A combined export needs at least two usable points.

## Import CSV into Plotted Data
Import is the mirror of export: it lets you bring curves back in, or overlay external curves for comparison.

1) Click **Export/Import → Import CSV**.
2) Select one or more CSV files.

The curves appear in the plotted list and on the plot, ready for styling and export.

**Controls used (What is what?):** *Export/Import*

---

## Use reference spectra (Load reference)

Compare your measurement with known compounds to identify characteristic features and explore possible chemical states. Literature overlays can help you choose papers or decide which standards to measure while you still have beamtime. Check provenance and the source publication before drawing conclusions. Calibration, resolution, normalization, geometry, and sample conditions can change the comparison. Confirm assignments with independent measurements or other evidence.

1. Choose **Plotted Data → Load reference**. **Experimental** opens first. Switch to **Literature** for the independently maintained collection. EXACT looks for a configured library automatically. If none is available, choose **Locate library…**. EXACT remembers a successful manual selection.
2. Accept the literature library's conditions of use before browsing it in the current session. **Disclaimer** reopens the terms. The README describes shared installations and deployment paths.
3. Expand an element and absorption edge, then a compound if shown. Click a spectrum to preview it in the center. Use **Ctrl** to select individual entries or **Shift** to select a range and overlay them in the preview.
4. Select one spectrum to see essential metadata and any available publication link on the right. Expand **Full metadata** for the stored properties, spectrum ID, and HDF5 path. With multiple spectra selected, the right panel shows the selection count.
5. Click **Load selected** to add the spectra to Plotted Data with their stored labels.

<img src="../../assets/help-reference-browser.png" width="780" style="max-width:100%;height:auto" alt="Experimental reference browser with the element and edge tree on the left, spectrum preview in the center, and essential metadata on the right.">

### Save, delete, or back up an experimental reference

Use the bookmark button in the plotted curve list to save an eligible measurement with its metadata. To remove an entry, select it in **Experimental**, click **Delete reference**, and confirm.

The bundled library seeds a writable personal `library.h5` in EXACT's application data folder on first use. Your personal copy takes precedence and persists across upgrades. Back it up before exchanging files. If you customized an older package-local copy, back it up before upgrading. EXACT can use compatible flat libraries directly. See the README's **Experimental reference library** section for restoration and verified copy-based migration.

### Inspect a recognized literature HDF5 file directly

Open it through the HDF5 file dialog. The same session acceptance and usage restrictions apply. In **HDF5 Structure**, check a spectrum's `y` dataset for Raw Data inspection, or right-click its group or `y` dataset and choose **Load spectrum into Plotted Data**. Use **Attributes** and the stored IDs and paths to trace the source. Literature spectra support exploratory comparison. For quantitative reuse, seek independently validated data and follow the source terms.

---

# Inspect built-in X-ray reference data

Use the separate **Reference** tab when you want atomic scattering-factor or attenuation data without loading an experimental spectrum.

1. Select an **element** from the periodic table.
2. Choose **Henke / CXRO**, **Chantler / XrayDB**, or **Henke + Chantler**.
3. Choose the desired quantity. Comparison mode is available for `f₁` and `f₂`, which are present in both source families.
4. Set **Photon energy** numerically or drag the dashed vertical cursor. The circle markers and value table show the interpolated values of the visible curves at that energy.
5. Enable **Full source range** only when you need to inspect energies outside the default soft-X-ray display range.

For `f₁`, remember that Chantler/XrayDB stores the anomalous correction `f′`; EXACT displays the directly comparable full value `Z + f′`. The frozen source table itself is not modified. For a single Chantler element, choose **μ compare** to overlay `μ photo`, `μ incoh` and `μ total` on one logarithmic plot.

### Plot one or several compound mass attenuation coefficients

1. In the **Compound(s)** field, type one formula such as `Co2O3`, or several formulas separated by commas such as `CoO, Co2O3, Co3O4`, and press **Enter**.
2. For a single compound, check the parsed molar mass and mass fractions shown below the field. For several compounds, hover over the summary to inspect the detailed parsed compositions.
3. EXACT switches to **Chantler / XrayDB** and offers only the three compound mass attenuation quantities.
4. Choose **μ photo**, **μ incoh (Compton)** or **μ total**. One curve is plotted for each active compound. With exactly one compound, **μ compare** is also available and overlays all three attenuation quantities for that material.
5. Use the Photon energy control or drag the dashed line; the live-value table reports the corresponding mass-attenuation value for every visible curve at the same energy.

The calculation uses elemental **mass fractions** and the mixture rule `Σ wᵢ(μ/ρ)ᵢ`. No material density is needed for the displayed mass attenuation coefficient in cm²/g. Up to eight compounds can be compared at once. Duplicate formula entries are removed. Click any periodic-table element to return to elemental mode.

**Controls used (What is what?):** *X-ray Reference*

# Multivariate analysis

## Send curves to PCA / decomposition window
This workflow is for *series thinking*: you have many spectra and you suspect the set is a mixture of a few underlying components.

The decomposition window helps you answer questions like:
- “How many independent spectral shapes are present?”
- “Do these spectra move together (one dominant trend) or in several independent ways?”
- “Can I explain the series as mixtures of a few endmembers?”

**How to get there smoothly:**
1) In **Processed Data**, make curves comparable and set post **Normalize = Area** for transfer.
2) Click **Pass** to move them into **Plotted Data**.  
3) Make sure **Waterfall** is OFF (waterfall is for visualization, not analysis).  
4) Make sure **Legend** is not **None** so the spectra have names.  
5) Make sure all eligible visible spectra share identical original photon-energy points in the same order, then click **PCA**. EXACT excludes literature curves and uses the original intensities sent to Plotted Data. Visual adjustments do not change grid compatibility.

If requirements are met, curves are sent into the decomposition window where you can run PCA/NMF/MCR‑ALS. Use **Help inside the decomposition window** for method-specific guidance, parameters, diagnostics, and interpretation.

**Controls used (What is what?):** *PCA (decomposition window)*, *Pass*, *Plotted Data tab*


---

# Analyze fluorescence-detector maps (FL Map Analysis)

Use this workflow to examine an energy-dispersive fluorescence detector map, compare excitation spectra from different fluorescence ROIs, and optionally fit emission peaks across the incident-energy scan. This is **different from SA Correction**, which is still experimental.

## First map: measured ROI spectra (no fitting needed)

1. In the main EXACT window, open the **master scan HDF5** as usual if you have it; the file may contain many entries. Choose **Processed Data → FY Analysis → FL Map Analysis…**. You do **not** need a PFY curve selected to open the map window.
2. In the FL Map window select **File → Open HDF5…** (or drop the detector HDF5 into the window). For a detector file named, for example, `XAS_SH1_spectrum_for_entry5270.h5`, EXACT can match `entry5270` in the already loaded master file if the identifier and scan-point counts agree. It prefers the measured `pcap_energy_av` incident-energy array, with `mono_traj_energy` as a fallback.
3. **Verify the incident axis** before interpreting the spectrum as XAS. If no trustworthy association was found, the horizontal axis uses **scan indices**. Use **File → Associate master scan…** and choose the appropriate entry, or open **Axes → Calibration…**. If measured and nominal energy arrays are present, select the appropriate one. Manual first/last energy endpoints are a fallback when a corresponding master scan is unavailable; they impose a linear scale and cannot reproduce nonuniform steps.
4. In **Map display**, choose **Original**. Select a fluorescence feature using the horizontal guide on the 2D map or **Excitation spectrum → FL E**; adjust **ROI ± ch**. The curve *under* the map is the sum of measured detector counts within that ROI at each incident point. The **Vertical/Horizontal** guide checkboxes affect guide visibility, not the underlying selection.
5. To compare different ROIs, choose **File → Send ROI spectrum to Processed Data** after the incident axis is calibrated. Move/change the ROI, then send another. Each sent curve is an **independent snapshot**, labeled with its fluorescence ROI and the verified master entry if one exists. The command is disabled for **Fitted**, **Residual**, and **Component** map views to avoid ambiguity about which data are transferred.
6. Return to the main **Processed Data** tab to compare or further process the curves. The transferred intensities are **not I₀-normalized** automatically; choose any normalization/background treatment deliberately. Do not interpret differences between ROI-derived XAS shapes as chemical differences without checking the spectral contributions and measurement conditions.

**Tip:** **Detector spectrum → Incident E / Avg ±** selects and averages neighboring incident positions for the *emission spectrum shown on the right*; **Excitation spectrum → FL E / ROI ± ch** defines the fluorescence-channel integral for the *excitation spectrum below the map*. These are independent selections.

## Fit fluorescence peaks across the map

1. Choose a representative incident position and inspect the detector spectrum on the right. EXACT can offer initial peak guesses; these are starting values, **not element identifications**. Add/remove peaks, adjust centers, areas, and FWHM in the table, and choose which center/width parameters are free.
2. Press **Fit spectrum** and examine the agreement of the Gaussian model (and constant/linear background) with the measured emission spectrum. Use **Undo fit** when appropriate. **Fit settings…** lets you choose background behavior, optional incident-bin grouping, and a soft preferred FWHM interval.
3. Press **Fit map** to fit spectra across incident-energy bins using the reference configuration. Wait for the progress indicator; **Abort** discards an incomplete operation. **Map display → Fitted / Residual / Component** becomes useful after fitting. Choose a **Pass** and component to inspect the reconstructed maps.
4. Use **Trends…** to inspect how fitted areas, centers, and widths evolve with incident energy. If suitable, configure polynomial trends and run optional trend-constrained **Pass 2**; compare results with independent **Pass 1**. Trend constraints are not evidence that the underlying components are physically unique.
5. Use **File → Send fitted spectra to Processed Data…** to select fitted component curves. Unlike measured ROI transfer, this command requires map-fitting results. It does not apply I₀ normalization. For files or colleagues needing the fit results, use **Export fitted spectra (CSV)…** or **Save fitted analysis (HDF5)…**. Peak configurations can be loaded/saved separately.

**Beware of binning:** fitting may combine neighboring incident spectra. The fitted curves therefore follow the analysis bin coordinates and the exported/integrated fitted signals may not be directly identical to an unbinned measured ROI trace.

**Controls used (What is what?):** *FY Analysis*, *FL Map Analysis*, *Map display*, *Fit display*, *Axes/Calibration*, *ROI ± ch*, *Fit spectrum*, *Fit map*, *Trends*, *Send ROI spectrum*, *Send fitted spectra*.

---

# SA Correction (experimental)

**SA Correction…** is a **work in progress**, not a released or validated correction method. The button is enabled only for eligible PFY/I₀-normalized Processed Data conditions and asks for confirmation before opening the experimental window. Its numerical results should be treated as exploratory, and it does not automatically replace data in the main analysis.

---

# Troubleshooting and a safe first workflow

## If the result looks wrong
Work backwards through the workflow rather than changing several parameters at once.

- **Wrong or missing TEY/PEY/TFY/PFY curves:** check **Setup channels** and the active beamline profile.
- **Wrong x-axis or no sensible energy axis:** check the Energy mapping in the channel profile and inspect the HDF5 tree.
- **I₀-normalized curve becomes noisy or distorted:** verify **Choose I₀** and compare with I₀ normalization disabled.
- **Background looks unphysical:** start with **Auto**, inspect the pre-edge interval, and change **Pre-edge (%)** or **Poly degree** cautiously. Use **Manual** only when the automatic estimate needs deliberate guidance.
- **Several spectra become difficult to compare after separate processing:** try **Group BG** and inspect the result with **Match pre-edge** both off and on.
- **Summation gives no result:** the selected scans may not have enough overlapping energy range for a common grid.
- **CSV export is blocked in Plotted Data:** choose a usable **Legend** mode and make sure every exported curve has a valid name.
- **PCA/decomposition transfer is blocked:** turn **Waterfall** off, use **Area** post-normalization for all transferred curves, and choose a non-None legend.

If a processing choice creates a feature you did not see in the raw data, compare before/after carefully before interpreting it physically.

## A safe complete workflow for a first-time user
1. Open one representative HDF5 file.
2. In **Raw Data**, choose the detector family you actually measured and inspect all scans for outliers.
3. Confirm that the active channel profile identifies the expected Energy and I₀ signals.
4. Move to **Processed Data** and enable only the corrections you understand and need. Start with I₀ normalization if appropriate, then background handling, then post-normalization.
5. For repeated scans of the same sample, inspect them first and then use **Spectra → Sum spectra…** if combining them is scientifically justified.
6. For a series that should be compared consistently, consider **Group BG** rather than tuning every spectrum independently.
7. Use **Pass** to collect final processed curves in **Plotted Data**. Choose meaningful names before exporting.
8. Add reference spectra only when they help answer a specific comparison question.
9. Use the decomposition window only for a genuinely comparable spectral series; read the method-specific Help there before interpreting PCA/NMF/MCR-ALS results.
10. Export the processed numerical data as well as any figure you make, so the analysis remains reproducible outside EXACT.

This is a starting workflow, not a compulsory recipe. XAS processing choices depend on the experiment and the scientific question; EXACT deliberately keeps the raw and processed views accessible so you can judge those choices rather than hide them.


---
