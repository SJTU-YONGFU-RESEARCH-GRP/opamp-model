"""Input and output impedance helpers."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

from opamp_model.config import OpampConfig
from opamp_model.io import log_frequency_sweep
from opamp_model.plot_style import (
    FIGSIZE,
    LINE_COLORS,
    LINEWIDTH_MAIN,
    LINEWIDTH_SECONDARY,
    apply_rcparams,
    apply_style,
)


def zin_diff(cfg: OpampConfig, frequency_hz: NDArray[np.float64]) -> NDArray[np.complex128]:
    """Return differential input impedance vs frequency (Rin || Cin)."""
    omega = 2.0 * np.pi * frequency_hz.astype(np.float64)
    y = np.zeros_like(omega, dtype=np.complex128)
    if cfg.rin_ohm > 0.0:
        y = y + (1.0 / cfg.rin_ohm)
    if cfg.cin_f > 0.0:
        y = y + (1j * omega * cfg.cin_f)
    if np.all(y == 0.0):
        return np.full_like(omega, np.inf + 0.0j, dtype=np.complex128)
    return (1.0 / y).astype(np.complex128)


def zic(cfg: OpampConfig, frequency_hz: NDArray[np.float64]) -> NDArray[np.complex128]:
    """Return per-pin common-mode input impedance vs frequency (Rcm || Ccm).

    Matches ``configurable_opamp.va`` where each input pin (``inp``, ``inn``)
    has shunt ``RCM_OHM || CCM_F`` to ground. When both pins are tied together,
    total common-mode admittance is ``2 / zic(cfg, f)``.
    """
    omega = 2.0 * np.pi * frequency_hz.astype(np.float64)
    y = np.zeros_like(omega, dtype=np.complex128)
    if cfg.rcm_ohm > 0.0:
        y = y + (1.0 / cfg.rcm_ohm)
    if cfg.ccm_f > 0.0:
        y = y + (1j * omega * cfg.ccm_f)
    if np.all(y == 0.0):
        return np.full_like(omega, np.inf + 0.0j, dtype=np.complex128)
    return (1.0 / y).astype(np.complex128)


def zout(cfg: OpampConfig, frequency_hz: NDArray[np.float64]) -> NDArray[np.complex128]:
    """Return output impedance vs frequency (Rout || Cout)."""
    omega = 2.0 * np.pi * frequency_hz.astype(np.float64)
    cap = 1.0 / (1j * omega * cfg.cout_f) if cfg.cout_f > 0.0 else np.inf
    return 1.0 / (1.0 / cfg.rout_ohm + 1.0 / cap)


def impedance_frequency_grid(cfg: OpampConfig) -> NDArray[np.float64]:
    """Return the log-spaced frequency grid used for impedance plots."""
    sweep = cfg.sweep
    return log_frequency_sweep(sweep.f_start_hz, sweep.f_stop_hz, sweep.points_per_decade)


def plot_impedance(
    cfg: OpampConfig,
    output_path: Path,
    *,
    title: str = "Input / output impedance",
) -> Path:
    """Plot |Zin| and |Zout| vs frequency as separate standalone SVGs."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frequency_hz = impedance_frequency_grid(cfg)
    zin_abs = np.abs(zin_diff(cfg, frequency_hz))
    zout_abs = np.abs(zout(cfg, frequency_hz))

    fig, ax_in = plt.subplots(figsize=FIGSIZE)
    ax_in.semilogx(frequency_hz, zin_abs, color=LINE_COLORS["gain"], linewidth=LINEWIDTH_MAIN, label="|Zin|")
    ax_in.set_xlabel("Frequency (Hz)", fontsize=13)
    ax_in.set_ylabel("|Zin| (Ω)", fontsize=13)
    ax_in.set_title(f"{title} — |Zin|", fontsize=14)
    apply_style(ax_in)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)

    zout_path = output_path.with_name(f"{output_path.stem}_zout{output_path.suffix}")
    fig, ax_out = plt.subplots(figsize=FIGSIZE)
    ax_out.semilogx(frequency_hz, zout_abs, color=LINE_COLORS["gain"], linewidth=LINEWIDTH_MAIN, label="|Zout|")
    ax_out.set_ylabel("|Zout| (Ω)", fontsize=13)
    ax_out.set_xlabel("Frequency (Hz)", fontsize=13)
    ax_out.set_title(f"{title} — |Zout|", fontsize=14)
    apply_style(ax_out)
    fig.tight_layout()
    fig.savefig(zout_path, format="svg")
    plt.close(fig)
    return output_path
