"""Numerical display transforms for Plotted Data."""

from math import frexp, isfinite, ldexp

import numpy as np


DEFAULT_ADJUSTMENT = (1.0, 0.0, 0.0)


def baseline_anchor(values):
    finite = np.asarray(values[np.isfinite(values)], dtype=float)
    if not finite.size:
        return 0.0
    with np.errstate(over="ignore", invalid="ignore"):
        anchor = np.percentile(finite, 5)
    if np.isfinite(anchor):
        return float(anchor)
    position = (len(finite) - 1) * 0.05
    lower = int(position)
    upper = min(lower + 1, len(finite) - 1)
    ordered = np.partition(finite, [lower, upper])
    fraction = position - lower
    return float((1 - fraction) * ordered[lower] + fraction * ordered[upper])


def intensity_match_factor(source, target, limits, target_scale):
    """Match native peak-to-peak ranges inside the visible energy interval."""
    low, high = sorted(limits)

    def peak_to_peak(curve, name):
        energy, intensity = curve
        inside = (energy >= low) & (energy <= high) & np.isfinite(energy) & np.isfinite(intensity)
        samples = intensity[inside]
        if samples.size < 2:
            raise ValueError(f"The {name} needs at least two finite points in the visible energy range.")
        span = float(samples.max()) - float(samples.min())
        if span <= 0 or not isfinite(span):
            raise ValueError(f"The {name} needs a positive, finite intensity range.")
        return span

    source_range = peak_to_peak(source, "source")
    target_range = peak_to_peak(target, "target")
    source_fraction, source_power = frexp(source_range)
    target_fraction, target_power = frexp(target_range)
    scale_fraction, scale_power = frexp(target_scale)
    # Combine the powers separately so a large intermediate ratio cannot overflow.
    try:
        scale = ldexp(target_fraction * scale_fraction / source_fraction,
                      target_power + scale_power - source_power)
    except OverflowError as exc:
        raise ValueError("The matching scale is too large to display.") from exc
    if scale <= 0 or not isfinite(scale):
        raise ValueError("The matching scale must be positive and finite.")
    return scale


def displayed_energy(original, shift):
    """Shift the displayed energy samples without resampling the curve."""
    if not isfinite(shift):
        return None
    if shift == 0:
        return original
    finite = np.isfinite(original)
    result = np.full(original.shape, np.nan, dtype=float)
    with np.errstate(over="ignore", invalid="ignore"):
        result[finite] = np.asarray(original[finite], dtype=float) + shift
    return result if np.isfinite(result[finite]).all() else None


def displayed_intensity(original, anchor, adjustment=DEFAULT_ADJUSTMENT[:2], waterfall=0.0):
    """Return display values, or reject an adjustment that overflows finite samples."""
    scale, displacement = adjustment
    if scale <= 0 or not all(map(isfinite, (scale, displacement, waterfall))):
        return None
    if adjustment == DEFAULT_ADJUSTMENT[:2] and waterfall == 0:
        return original
    finite = np.isfinite(original)
    result = np.full(original.shape, np.nan, dtype=float)
    y = np.asarray(original[finite], dtype=float)
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        transformed = (y if scale == 1 else scale * (y - anchor) + anchor)
        transformed = transformed + displacement + waterfall
    if not np.isfinite(transformed).all():
        return None
    result[finite] = transformed
    return result
