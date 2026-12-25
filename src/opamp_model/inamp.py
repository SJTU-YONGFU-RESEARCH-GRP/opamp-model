"""3-Opamp Instrumentation Amplifier / PGA macromodel (AD620-compatible)."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from typing import TypedDict

import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

from opamp_model.ac import _interp_crossing_frequency
from opamp_model.config import InAmpConfig
from opamp_model.io import log_frequency_sweep
from opamp_model.noise_analysis import integrate_noise_rms
from opamp_model.plot_style import (
    FIGSIZE,
    LINE_COLORS,
    LINEWIDTH_MAIN,
    LINEWIDTH_SECONDARY,
    apply_rcparams,
    apply_style,
)

INAMP_CMRR_HF_CLAMP_HZ = 1.0e9


class InAmpAcMetrics(TypedDict):
    """Scalar InAmp differential AC metrics."""

    ideal_gain: float
    gain_dc_v_per_v: float
    gain_dc_db: float
    gain_error_pct: float
    bandwidth_hz: float


class InAmpCmrrMetrics(TypedDict):
    """Scalar InAmp CMRR metrics."""

    cmrr_dc_db: float
    cmrr_hf_db: float
    acm_dc_db: float


class InAmpNoiseMetrics(TypedDict):
    """Scalar InAmp dual-stage noise metrics."""

    en_rti_1khz_v_per_sqrt_hz: float
    en_rto_1khz_v_per_sqrt_hz: float
    integrated_noise_rms_v: float


class InAmpSwitchMetrics(TypedDict):
    """Scalar PGA gain-switch transient settling metrics."""

    vout_init_v: float
    vout_final_v: float
    settling_time_s: float
    settle_tol_pct: float
    overshoot_pct: float
    settled: bool


class InAmpAcResult(TypedDict):
    """InAmp closed-loop differential AC result."""

    frequency_hz: NDArray[np.float64]
    gain_db: NDArray[np.float64]
    phase_deg: NDArray[np.float64]
    metrics: InAmpAcMetrics


class InAmpCmrrResult(TypedDict):
    """InAmp CMRR vs frequency result."""

    frequency_hz: NDArray[np.float64]
    acm_db: NDArray[np.float64]
    cmrr_db: NDArray[np.float64]
    metrics: InAmpCmrrMetrics


class InAmpNoiseResult(TypedDict):
    """InAmp dual-stage noise spectrum result."""

    frequency_hz: NDArray[np.float64]
    en_in_v_per_sqrt_hz: NDArray[np.float64]
    en_out_stage_v_per_sqrt_hz: NDArray[np.float64]
    en_rto_v_per_sqrt_hz: NDArray[np.float64]
    en_rti_v_per_sqrt_hz: NDArray[np.float64]
    metrics: InAmpNoiseMetrics
    source: str


class InAmpSwitchResult(TypedDict):
    """InAmp/PGA gain-switch transient result."""

    time_s: NDArray[np.float64]
    vout_v: NDArray[np.float64]
    gain_ideal_t: NDArray[np.float64]
    metrics: InAmpSwitchMetrics


class InAmpSimulationResult(TypedDict):
    """Full InAmp characterization bundle (AC, CMRR, dual-stage noise, gain switch)."""

    ac: InAmpAcResult
    cmrr: InAmpCmrrResult
    noise: InAmpNoiseResult
    gain_switch: InAmpSwitchResult


def _input_pin_voltages(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
    *,
    vs_p: complex,
    vs_n: complex,
) -> tuple[NDArray[np.complex128], NDArray[np.complex128]]:
    """Solve exact 2-node input admittance divider with source resistance & mismatch."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    if cfg.rsource_ohm <= 0.0:
        vp = np.full(f.shape, vs_p, dtype=np.complex128)
        vn = np.full(f.shape, vs_n, dtype=np.complex128)
        return vp, vn

    s = 1j * 2.0 * math.pi * f
    gs = 1.0 / cfg.rsource_ohm
    y_id = (1.0 / cfg.rin_diff_ohm if cfg.rin_diff_ohm > 0.0 else 0.0) + s * cfg.cin_diff_f
    y_cmp = (1.0 / cfg.rcm_p_ohm if cfg.rcm_ohm > 0.0 else 0.0) + s * cfg.ccm_p_f
    y_cmn = (1.0 / cfg.rcm_n_ohm if cfg.rcm_ohm > 0.0 else 0.0) + s * cfg.ccm_n_f

    a11 = gs + y_cmp + y_id
    a22 = gs + y_cmn + y_id
    a12 = -y_id
    det = a11 * a22 - a12 * a12
    rhs1 = gs * vs_p
    rhs2 = gs * vs_n
    vp = (a22 * rhs1 - a12 * rhs2) / det
    vn = (-a12 * rhs1 + a11 * rhs2) / det
    return vp.astype(np.complex128), vn.astype(np.complex128)


def inamp_stage1_transfer(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return Stage-1 differential transfer ``G1(s) = A1(s) / (1 + A1(s)/G_ideal)``."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    a0 = max(cfg.a0_linear, 1.0)
    wp1 = 2.0 * math.pi * cfg.gbw_hz / a0
    s = 1j * 2.0 * math.pi * f
    a1 = a0 / (1.0 + s / wp1)
    beta1 = 1.0 / max(cfg.ideal_gain, 1.0)
    return (a1 / (1.0 + beta1 * a1)).astype(np.complex128)


def inamp_stage2_transfer(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return Stage-2 single-pole low-pass factor ``1 / (1 + s/wp_s2)``."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    if cfg.stage2_bw_hz <= 0.0:
        return np.ones(f.shape, dtype=np.complex128)
    s = 1j * 2.0 * math.pi * f
    wp_s2 = 2.0 * math.pi * cfg.stage2_bw_hz
    return (1.0 / (1.0 + s / wp_s2)).astype(np.complex128)


def _cmrr_lead_lag_factor(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return ``(1 + s/wp_cmrr) / (1 + s/wp_hf)`` matching Verilog-A & ngspice."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    s = 1j * 2.0 * math.pi * f
    wp_hf = 2.0 * math.pi * INAMP_CMRR_HF_CLAMP_HZ
    denom = 1.0 + s / wp_hf
    if cfg.cmrr_pole_hz > 0.0:
        wp_cmrr = 2.0 * math.pi * cfg.cmrr_pole_hz
        return ((1.0 + s / wp_cmrr) / denom).astype(np.complex128)
    return (1.0 / denom).astype(np.complex128)


def _inamp_output_from_pins(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
    vp: NDArray[np.complex128],
    vn: NDArray[np.complex128],
) -> NDArray[np.complex128]:
    """Compute small-signal ``Vout(s)`` given pin voltages ``vp`` and ``vn``."""
    v_diff = vp - vn
    v_cm = 0.5 * (vp + vn)
    g1 = inamp_stage1_transfer(cfg, frequency_hz)
    h_s2 = inamp_stage2_transfer(cfg, frequency_hz)
    g_err = 1.0 + cfg.gain_error_fraction
    cm_filt = _cmrr_lead_lag_factor(cfg, frequency_hz)

    v_cm_in_err = (
        cm_filt * v_cm / cfg.cmrr_max_linear
        if math.isfinite(cfg.cmrr_max_linear)
        else np.zeros_like(v_cm)
    )
    v_cm_s2 = (
        cm_filt * v_cm / max(cfg.cmrr_g1_linear, 1.0)
        if cfg.cmrr_g1_db > 0.0
        else np.zeros_like(v_cm)
    )
    return (h_s2 * (g_err * g1 * (v_diff + v_cm_in_err) + v_cm_s2)).astype(np.complex128)


def inamp_diff_transfer(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return closed-loop differential transfer ``Vout / Vdiff`` (V/V)."""
    vp, vn = _input_pin_voltages(cfg, frequency_hz, vs_p=0.5, vs_n=-0.5)
    return _inamp_output_from_pins(cfg, frequency_hz, vp, vn)


def inamp_cm_transfer(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return closed-loop common-mode transfer ``Vout / Vcm`` (V/V)."""
    vp, vn = _input_pin_voltages(cfg, frequency_hz, vs_p=1.0, vs_n=1.0)
    return _inamp_output_from_pins(cfg, frequency_hz, vp, vn)


def extract_inamp_ac_metrics(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
) -> InAmpAcMetrics:
    """Extract DC gain, gain error vs ideal ``1 + 2*RF/RG``, and −3 dB bandwidth."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    g_db = np.asarray(gain_db, dtype=np.float64)
    gain_dc_db = float(g_db[0]) if len(g_db) else float("nan")
    gain_dc_v = float(10.0 ** (gain_dc_db / 20.0)) if np.isfinite(gain_dc_db) else float("nan")
    ideal_g = cfg.ideal_gain
    gain_err_pct = (
        float(100.0 * (gain_dc_v - ideal_g) / ideal_g)
        if np.isfinite(gain_dc_v) and ideal_g > 0.0
        else float("nan")
    )
    bw_hz = _interp_crossing_frequency(f, g_db, gain_dc_db - 3.0) if len(f) else float("nan")
    return InAmpAcMetrics(
        ideal_gain=ideal_g,
        gain_dc_v_per_v=gain_dc_v,
        gain_dc_db=gain_dc_db,
        gain_error_pct=gain_err_pct,
        bandwidth_hz=bw_hz,
    )


def inamp_ac_from_bode(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
    phase_deg: NDArray[np.float64],
) -> InAmpAcResult:
    """Build ``InAmpAcResult`` from differential AC Bode columns."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    g_db = np.asarray(gain_db, dtype=np.float64)
    ph = np.asarray(phase_deg, dtype=np.float64)
    return InAmpAcResult(
        frequency_hz=f,
        gain_db=g_db,
        phase_deg=ph,
        metrics=extract_inamp_ac_metrics(cfg, f, g_db),
    )


def simulate_inamp_ac(cfg: InAmpConfig) -> InAmpAcResult:
    """Run closed-loop differential AC simulation (Python macromodel)."""
    f = log_frequency_sweep(
        cfg.sweep.f_start_hz,
        cfg.sweep.f_stop_hz,
        cfg.sweep.points_per_decade,
    )
    h = inamp_diff_transfer(cfg, f)
    gain_db = (20.0 * np.log10(np.maximum(np.abs(h), 1.0e-30))).astype(np.float64)
    phase_deg = np.degrees(np.angle(h)).astype(np.float64)
    return inamp_ac_from_bode(cfg, f, gain_db, phase_deg)


def _interp_log_f(
    frequency_hz: NDArray[np.float64],
    values: NDArray[np.float64],
    target_hz: float,
) -> float:
    """Interpolate ``values`` at ``target_hz`` in log10(f) space."""
    if len(frequency_hz) == 0:
        return float("nan")
    if len(frequency_hz) == 1:
        return float(values[0])
    f = np.asarray(frequency_hz, dtype=np.float64)
    y = np.asarray(values, dtype=np.float64)
    t = float(np.clip(target_hz, f[0], f[-1]))
    return float(np.interp(math.log10(max(t, 1.0e-30)), np.log10(np.maximum(f, 1.0e-30)), y))


def inamp_cmrr_from_bode(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
    adiff_db: NDArray[np.float64],
    acm_db: NDArray[np.float64],
) -> InAmpCmrrResult:
    """Derive ``CMRR(f) = Adiff(f) - Acm(f)`` and DC/HF checkpoints."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    ad = np.asarray(adiff_db, dtype=np.float64)
    ac = np.asarray(acm_db, dtype=np.float64)
    cmrr_db = (ad - ac).astype(np.float64)
    cmrr_dc = float(cmrr_db[0]) if len(cmrr_db) else float("nan")
    acm_dc = float(ac[0]) if len(ac) else float("nan")
    f_hf = 100.0 * cfg.cmrr_pole_hz if cfg.cmrr_pole_hz > 0.0 else 100.0e3
    cmrr_hf = _interp_log_f(f, cmrr_db, f_hf)
    return InAmpCmrrResult(
        frequency_hz=f,
        acm_db=ac,
        cmrr_db=cmrr_db,
        metrics=InAmpCmrrMetrics(
            cmrr_dc_db=cmrr_dc,
            cmrr_hf_db=cmrr_hf,
            acm_dc_db=acm_dc,
        ),
    )


def simulate_inamp_cmrr(cfg: InAmpConfig) -> InAmpCmrrResult:
    """Run InAmp CMRR vs frequency simulation (Python macromodel)."""
    f = log_frequency_sweep(
        cfg.sweep.f_start_hz,
        cfg.sweep.f_stop_hz,
        cfg.sweep.points_per_decade,
    )
    h_diff = inamp_diff_transfer(cfg, f)
    h_cm = inamp_cm_transfer(cfg, f)
    adiff_db = (20.0 * np.log10(np.maximum(np.abs(h_diff), 1.0e-30))).astype(np.float64)
    acm_db = (20.0 * np.log10(np.maximum(np.abs(h_cm), 1.0e-30))).astype(np.float64)
    return inamp_cmrr_from_bode(cfg, f, adiff_db, acm_db)


def simulate_inamp_cmrr_vs_gain(
    cfg: InAmpConfig,
    gains: tuple[float, ...] = (1.0, 10.0, 100.0),
) -> dict[float, InAmpCmrrResult]:
    """Sweep CMRR(f) across multiple nominal gains using ``RG = 2*RF/(G-1)``."""
    out: dict[float, InAmpCmrrResult] = {}
    for g in gains:
        rg = math.inf if g <= 1.0 else (2.0 * cfg.rf_ohm / (g - 1.0))
        sub = replace(cfg, gain_code=0, rg_ohm=rg)
        out[float(g)] = simulate_inamp_cmrr(sub)
    return out


def inamp_stage_noise_densities(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Return ``(en_in, en_out_stage, i_n)`` spectral densities vs frequency."""
    f = np.maximum(np.asarray(frequency_hz, dtype=np.float64), 1.0e-30)
    en_in_f = cfg.en_in_flicker_1hz_v_per_sqrt_hz / np.power(f, 0.5 * cfg.en_in_flicker_ef)
    en_in = np.hypot(cfg.en_in_white_v_per_sqrt_hz, en_in_f).astype(np.float64)

    en_out_f = cfg.en_out_flicker_1hz_v_per_sqrt_hz / np.power(f, 0.5 * cfg.en_out_flicker_ef)
    en_out = np.hypot(cfg.en_out_white_v_per_sqrt_hz, en_out_f).astype(np.float64)

    in_f = cfg.in_flicker_1hz_a_per_sqrt_hz / np.power(f, 0.5 * cfg.in_flicker_ef)
    in_curr = np.hypot(cfg.in_white_a_per_sqrt_hz, in_f).astype(np.float64)
    return en_in, en_out, in_curr


def build_inamp_noise_result(
    cfg: InAmpConfig,
    frequency_hz: NDArray[np.float64],
    en_rto_v_per_sqrt_hz: NDArray[np.float64],
    *,
    source: str = "python_macromodel",
) -> InAmpNoiseResult:
    """Assemble ``InAmpNoiseResult`` from an output-referred noise spectrum."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    rto = np.asarray(en_rto_v_per_sqrt_hz, dtype=np.float64)
    en_in, en_out_stage, _ = inamp_stage_noise_densities(cfg, f)
    h_diff = np.maximum(np.abs(inamp_diff_transfer(cfg, f)), 1.0e-30)
    rti = (rto / h_diff).astype(np.float64)
    en_rti_1k = _interp_log_f(f, rti, 1.0e3)
    en_rto_1k = _interp_log_f(f, rto, 1.0e3)
    rms_v = float(integrate_noise_rms(f, rto))
    return InAmpNoiseResult(
        frequency_hz=f,
        en_in_v_per_sqrt_hz=en_in,
        en_out_stage_v_per_sqrt_hz=en_out_stage,
        en_rto_v_per_sqrt_hz=rto,
        en_rti_v_per_sqrt_hz=rti,
        metrics=InAmpNoiseMetrics(
            en_rti_1khz_v_per_sqrt_hz=en_rti_1k,
            en_rto_1khz_v_per_sqrt_hz=en_rto_1k,
            integrated_noise_rms_v=rms_v,
        ),
        source=source,
    )


def simulate_inamp_noise(cfg: InAmpConfig) -> InAmpNoiseResult:
    """Run dual-stage input + output voltage and current noise analysis (Python)."""
    f = log_frequency_sweep(
        cfg.sweep.f_start_hz,
        cfg.sweep.f_stop_hz,
        cfg.sweep.points_per_decade,
    )
    en_in, en_out_stage, in_curr = inamp_stage_noise_densities(cfg, f)
    g1 = inamp_stage1_transfer(cfg, f)
    h_s2 = inamp_stage2_transfer(cfg, f)
    g_err = 1.0 + cfg.gain_error_fraction
    gain_total = np.abs(g_err * g1 * h_s2)
    s2_mag = np.abs(h_s2)

    # Current noise contribution through source impedance (two uncorrelated pin sources).
    if cfg.rsource_ohm > 0.0:
        vp1, vn1 = _input_pin_voltages(cfg, f, vs_p=1.0, vs_n=0.0)
        vp2, vn2 = _input_pin_voltages(cfg, f, vs_p=0.0, vs_n=1.0)
        z_tr_p = np.abs(_inamp_output_from_pins(cfg, f, vp1, vn1)) * cfg.rsource_ohm
        z_tr_n = np.abs(_inamp_output_from_pins(cfg, f, vp2, vn2)) * cfg.rsource_ohm
        rto_curr_sq = (in_curr * z_tr_p) ** 2 + (in_curr * z_tr_n) ** 2
    else:
        rto_curr_sq = np.zeros_like(f, dtype=np.float64)

    rto = np.sqrt(
        (gain_total * en_in) ** 2 + (s2_mag * en_out_stage) ** 2 + rto_curr_sq
    ).astype(np.float64)
    return build_inamp_noise_result(cfg, f, rto, source="python_macromodel")


def gain_switch_profile(
    cfg: InAmpConfig,
    time_s: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Return smooth piecewise-linear switch control ``s(t) in [0, 1]``."""
    t = np.asarray(time_s, dtype=np.float64)
    t0 = cfg.switch_time_s
    te = max(cfg.switch_edge_s, 1.0e-15)
    s_ctrl = np.zeros_like(t, dtype=np.float64)
    ramp = (t >= t0) & (t < t0 + te)
    s_ctrl[ramp] = (t[ramp] - t0) / te
    s_ctrl[t >= t0 + te] = 1.0
    return s_ctrl


def extract_inamp_switch_metrics(
    cfg: InAmpConfig,
    time_s: NDArray[np.float64],
    vout_v: NDArray[np.float64],
) -> InAmpSwitchMetrics:
    """Extract PGA gain-switch settling time to ``settle_tol_pct`` accuracy."""
    t = np.asarray(time_s, dtype=np.float64)
    v = np.asarray(vout_v, dtype=np.float64)
    if len(t) < 2:
        return InAmpSwitchMetrics(
            vout_init_v=float("nan"),
            vout_final_v=float("nan"),
            settling_time_s=float("nan"),
            settle_tol_pct=cfg.settle_tol_pct,
            overshoot_pct=float("nan"),
            settled=False,
        )

    pre_mask = t <= cfg.switch_time_s
    v_init = float(v[pre_mask][-1]) if np.any(pre_mask) else float(v[0])

    # Analytical DC steady-state final voltage for exact cross-engine target consistency.
    a0 = max(cfg.a0_linear, 1.0)
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    vos_in_eff = cfg.vos_in_v + cfg.vos_in_tc_v_per_c * dt_c
    vos_out_eff = cfg.vos_out_v + cfg.vos_out_tc_v_per_c * dt_c
    g1_final = cfg.g_switch_final / (1.0 + cfg.g_switch_final / a0)
    v_final = (
        cfg.vref_v
        + (1.0 + cfg.gain_error_fraction) * g1_final * (cfg.vdiff_switch_v + vos_in_eff)
        + vos_out_eff
    )

    step = v_final - v_init
    step_abs = abs(step)
    tol_v = max(step_abs * cfg.settle_tol_pct * 1.0e-2, 1.0e-12)

    post_idx = np.flatnonzero(t >= cfg.switch_time_s)
    if len(post_idx) == 0:
        post_idx = np.arange(len(t))
    t_post = t[post_idx]
    v_post = v[post_idx]
    err_post = v_post - v_final

    if step_abs > 0.0:
        direction = 1.0 if step >= 0.0 else -1.0
        overshoot_v = float(max(0.0, float(np.max(direction * (v_post - v_final)))))
        overshoot_pct = float(100.0 * overshoot_v / step_abs)
    else:
        overshoot_pct = 0.0

    outside = np.flatnonzero(np.abs(err_post) > tol_v)
    if len(outside) == 0:
        return InAmpSwitchMetrics(
            vout_init_v=v_init,
            vout_final_v=v_final,
            settling_time_s=0.0,
            settle_tol_pct=cfg.settle_tol_pct,
            overshoot_pct=overshoot_pct,
            settled=True,
        )

    last_out = int(outside[-1])
    if last_out >= len(t_post) - 1:
        return InAmpSwitchMetrics(
            vout_init_v=v_init,
            vout_final_v=v_final,
            settling_time_s=float("nan"),
            settle_tol_pct=cfg.settle_tol_pct,
            overshoot_pct=overshoot_pct,
            settled=False,
        )

    e0 = abs(float(err_post[last_out]))
    e1 = abs(float(err_post[last_out + 1]))
    t0 = float(t_post[last_out])
    t1 = float(t_post[last_out + 1])
    frac = float(np.clip((e0 - tol_v) / (e0 - e1), 0.0, 1.0)) if e0 != e1 else 0.0
    t_settle = max(0.0, (t0 + frac * (t1 - t0)) - cfg.switch_time_s)
    return InAmpSwitchMetrics(
        vout_init_v=v_init,
        vout_final_v=v_final,
        settling_time_s=float(t_settle),
        settle_tol_pct=cfg.settle_tol_pct,
        overshoot_pct=overshoot_pct,
        settled=True,
    )


def inamp_switch_from_tran(
    cfg: InAmpConfig,
    time_s: NDArray[np.float64],
    vout_v: NDArray[np.float64],
) -> InAmpSwitchResult:
    """Build ``InAmpSwitchResult`` from SPICE/Spectre gain-switch transient samples."""
    t = np.asarray(time_s, dtype=np.float64)
    v = np.asarray(vout_v, dtype=np.float64)
    s_ctrl = gain_switch_profile(cfg, t)
    g_t = cfg.g_switch_init + (cfg.g_switch_final - cfg.g_switch_init) * s_ctrl
    metrics = extract_inamp_switch_metrics(cfg, t, v)
    return InAmpSwitchResult(
        time_s=t,
        vout_v=v,
        gain_ideal_t=g_t.astype(np.float64),
        metrics=metrics,
    )


def simulate_inamp_gain_switch(cfg: InAmpConfig) -> InAmpSwitchResult:
    """Run PGA gain-switch transient using exact 3-opamp trapezoidal ODE integration."""
    n_steps = max(int(round(cfg.switch_duration_s / cfg.switch_dt_s)), 10)
    time_s = np.linspace(0.0, n_steps * cfg.switch_dt_s, n_steps + 1, dtype=np.float64)
    s_ctrl = gain_switch_profile(cfg, time_s)
    g_t = (cfg.g_switch_init + (cfg.g_switch_final - cfg.g_switch_init) * s_ctrl).astype(np.float64)

    a0 = max(cfg.a0_linear, 1.0)
    wp1 = 2.0 * math.pi * cfg.gbw_hz / a0
    gm1 = 2.0 * math.pi * cfg.gbw_hz
    wp_s2 = 2.0 * math.pi * cfg.stage2_bw_hz if cfg.stage2_bw_hz > 0.0 else 0.0
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    vos_in_eff = cfg.vos_in_v + cfg.vos_in_tc_v_per_c * dt_c
    vos_out_eff = cfg.vos_out_v + cfg.vos_out_tc_v_per_c * dt_c
    g_err = 1.0 + cfg.gain_error_fraction
    v_in_eff = cfg.vdiff_switch_v + vos_in_eff

    # Initial DC equilibrium at g_switch_init
    vd1 = (a0 / (1.0 + a0 / cfg.g_switch_init)) * v_in_eff
    vout = np.empty(len(time_s), dtype=np.float64)
    vo = cfg.vref_v + g_err * vd1 + vos_out_eff
    vout[0] = vo

    for k in range(len(time_s) - 1):
        h = float(time_s[k + 1] - time_s[k])
        lam0 = wp1 + gm1 / float(g_t[k])
        lam1 = wp1 + gm1 / float(g_t[k + 1])
        # Exact linear time-varying trapezoidal step for Stage 1:
        # vd1' = gm1 * v_in_eff - lam(t) * vd1
        vd1_next = (
            (1.0 - 0.5 * h * lam0) * vd1 + h * gm1 * v_in_eff
        ) / (1.0 + 0.5 * h * lam1)

        t0 = cfg.vref_v + g_err * vd1 + vos_out_eff
        t1 = cfg.vref_v + g_err * vd1_next + vos_out_eff
        if wp_s2 > 0.0:
            vo_next = (
                (1.0 - 0.5 * h * wp_s2) * vo + 0.5 * h * wp_s2 * (t0 + t1)
            ) / (1.0 + 0.5 * h * wp_s2)
        else:
            vo_next = t1
        vd1 = vd1_next
        vo = vo_next
        vout[k + 1] = vo

    metrics = extract_inamp_switch_metrics(cfg, time_s, vout)
    return InAmpSwitchResult(
        time_s=time_s,
        vout_v=vout,
        gain_ideal_t=g_t,
        metrics=metrics,
    )


def simulate_inamp(cfg: InAmpConfig) -> InAmpSimulationResult:
    """Run all four InAmp characterizations (AC, CMRR, dual-stage noise, gain switch)."""
    return InAmpSimulationResult(
        ac=simulate_inamp_ac(cfg),
        cmrr=simulate_inamp_cmrr(cfg),
        noise=simulate_inamp_noise(cfg),
        gain_switch=simulate_inamp_gain_switch(cfg),
    )


def write_inamp_ac_csv(path: Path, result: InAmpAcResult) -> None:
    """Write InAmp differential AC CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.column_stack([result["frequency_hz"], result["gain_db"], result["phase_deg"]])
    np.savetxt(path, data, delimiter=",", header="frequency_hz,gain_db,phase_deg", comments="")


def write_inamp_cmrr_csv(path: Path, result: InAmpCmrrResult) -> None:
    """Write InAmp CMRR CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.column_stack([result["frequency_hz"], result["acm_db"], result["cmrr_db"]])
    np.savetxt(path, data, delimiter=",", header="frequency_hz,acm_db,cmrr_db", comments="")


def write_inamp_noise_csv(path: Path, result: InAmpNoiseResult) -> None:
    """Write InAmp dual-stage noise CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.column_stack(
        [
            result["frequency_hz"],
            result["en_in_v_per_sqrt_hz"],
            result["en_out_stage_v_per_sqrt_hz"],
            result["en_rto_v_per_sqrt_hz"],
            result["en_rti_v_per_sqrt_hz"],
        ]
    )
    np.savetxt(
        path,
        data,
        delimiter=",",
        header="frequency_hz,en_in_v_per_sqrt_hz,en_out_stage_v_per_sqrt_hz,en_rto_v_per_sqrt_hz,en_rti_v_per_sqrt_hz",
        comments="",
    )


def write_inamp_switch_csv(path: Path, result: InAmpSwitchResult) -> None:
    """Write InAmp/PGA gain-switch transient CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.column_stack([result["time_s"], result["vout_v"], result["gain_ideal_t"]])
    np.savetxt(path, data, delimiter=",", header="time_s,vout_v,gain_ideal", comments="")


def plot_inamp_bode(
    result: InAmpAcResult,
    output_path: Path,
    *,
    title: str = "InAmp Closed-Loop Differential Bode",
) -> Path:
    """Plot InAmp gain and phase as standalone SVGs."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    m = result["metrics"]
    f = result["frequency_hz"]
    subtitle = (
        f"G={m['gain_dc_v_per_v']:.4g} V/V ({m['gain_dc_db']:.2f} dB)  "
        f"BW−3dB={m['bandwidth_hz'] / 1e3:.4g} kHz"
    )

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.semilogx(f, result["gain_db"], color=LINE_COLORS["gain"], linewidth=LINEWIDTH_MAIN)
    if np.isfinite(m["bandwidth_hz"]):
        ax.axvline(m["bandwidth_hz"], color="#888888", linewidth=1.0, linestyle=":")
        ax.axhline(m["gain_dc_db"] - 3.0, color="#888888", linewidth=1.0, linestyle="--")
    ax.set_xlabel("Frequency (Hz)", fontsize=13)
    ax.set_ylabel("Gain (dB)", fontsize=13)
    ax.set_title(f"{title}\n{subtitle}", fontsize=14)
    apply_style(ax)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)

    phase_path = output_path.with_name(f"{output_path.stem}_phase{output_path.suffix}")
    fig, ax_p = plt.subplots(figsize=FIGSIZE)
    ax_p.semilogx(f, result["phase_deg"], color=LINE_COLORS["gain"], linewidth=LINEWIDTH_MAIN)
    ax_p.set_xlabel("Frequency (Hz)", fontsize=13)
    ax_p.set_ylabel("Phase (deg)", fontsize=13)
    ax_p.set_title(f"{title} — Phase", fontsize=14)
    apply_style(ax_p)
    fig.tight_layout()
    fig.savefig(phase_path, format="svg")
    plt.close(fig)
    return output_path


def plot_inamp_cmrr(
    cfg: InAmpConfig,
    result: InAmpCmrrResult,
    output_path: Path,
    *,
    title: str = "InAmp CMRR vs Frequency & Gain",
) -> Path:
    """Plot measured CMRR(f) plus reference multi-gain curves (G=1, 10, 100)."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    m = result["metrics"]
    f = result["frequency_hz"]
    subtitle = (
        f"G={cfg.ideal_gain:g}: CMRR(DC)={m['cmrr_dc_db']:.2f} dB  "
        f"CMRR(HF)={m['cmrr_hf_db']:.2f} dB"
    )

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.semilogx(
        f,
        result["cmrr_db"],
        color=LINE_COLORS["gain"],
        linewidth=LINEWIDTH_MAIN,
        label=f"Simulated (G={cfg.ideal_gain:g})",
    )
    multi = simulate_inamp_cmrr_vs_gain(cfg, gains=(1.0, 10.0, 100.0))
    colors = {1.0: "#7f7f7f", 10.0: "#2ca02c", 100.0: "#ff7f0e"}
    for g_val, res_g in multi.items():
        if math.isclose(g_val, cfg.ideal_gain, rel_tol=1.0e-3):
            continue
        ax.semilogx(
            res_g["frequency_hz"],
            res_g["cmrr_db"],
            color=colors.get(g_val, "#888888"),
            linewidth=LINEWIDTH_SECONDARY,
            linestyle="--",
            label=f"Reference G={g_val:g}",
        )
    ax.set_xlabel("Frequency (Hz)", fontsize=13)
    ax.set_ylabel("CMRR (dB)", fontsize=13)
    ax.set_title(f"{title}\n{subtitle}", fontsize=14)
    ax.legend(fontsize=10, loc="best")
    apply_style(ax)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)
    return output_path


def plot_inamp_noise(
    cfg: InAmpConfig,
    result: InAmpNoiseResult,
    output_path: Path,
    *,
    title: str = "InAmp Dual-Stage Noise Spectrum",
) -> Path:
    """Plot input-referred (RTI) total noise and input/output stage contributions."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    m = result["metrics"]
    f = result["frequency_hz"]
    g_nom = max(cfg.nominal_gain, 1.0)
    subtitle = (
        f"e_n,RTI(1 kHz)={m['en_rti_1khz_v_per_sqrt_hz'] * 1e9:.3g} nV/√Hz  "
        f"RMS(RTO)={m['integrated_noise_rms_v'] * 1e6:.3g} µV"
    )

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.loglog(
        f,
        result["en_rti_v_per_sqrt_hz"] * 1.0e9,
        color=LINE_COLORS["gain"],
        linewidth=LINEWIDTH_MAIN,
        label="Total RTI noise",
    )
    ax.loglog(
        f,
        result["en_in_v_per_sqrt_hz"] * 1.0e9,
        color="#ff7f0e",
        linewidth=LINEWIDTH_SECONDARY,
        linestyle="--",
        label="Input stage (e_n,in)",
    )
    ax.loglog(
        f,
        (result["en_out_stage_v_per_sqrt_hz"] / g_nom) * 1.0e9,
        color="#2ca02c",
        linewidth=LINEWIDTH_SECONDARY,
        linestyle=":",
        label=f"Output stage / G (e_n,out / {g_nom:g})",
    )
    ax.set_xlabel("Frequency (Hz)", fontsize=13)
    ax.set_ylabel("RTI Noise Density (nV/√Hz)", fontsize=13)
    ax.set_title(f"{title}\n{subtitle}", fontsize=14)
    ax.legend(fontsize=10, loc="best")
    apply_style(ax)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)
    return output_path


def plot_inamp_switch(
    cfg: InAmpConfig,
    result: InAmpSwitchResult,
    output_path: Path,
    *,
    title: str = "InAmp / PGA Gain-Switch Settling Transient",
) -> Path:
    """Plot PGA gain-switch step response with settling tolerance marker."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    m = result["metrics"]
    t_us = result["time_s"] * 1.0e6
    settle_str = (
        f"{m['settling_time_s'] * 1e6:.3g} µs"
        if np.isfinite(m["settling_time_s"])
        else "not settled"
    )
    subtitle = (
        f"G: {cfg.g_switch_init:g} → {cfg.g_switch_final:g}  "
        f"Vout: {m['vout_init_v']:.3g} → {m['vout_final_v']:.3g} V  "
        f"t_settle({cfg.settle_tol_pct:g}%)={settle_str}"
    )

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.plot(
        t_us,
        result["vout_v"],
        color=LINE_COLORS["gain"],
        linewidth=LINEWIDTH_MAIN,
        label="Vout(t)",
    )
    ax.axhline(
        m["vout_final_v"],
        color="#666666",
        linewidth=0.9,
        linestyle="--",
        label="Vout final",
    )
    if np.isfinite(m["settling_time_s"]):
        t_abs_us = (cfg.switch_time_s + m["settling_time_s"]) * 1.0e6
        ax.axvline(
            t_abs_us,
            color="#d62728",
            linewidth=1.2,
            linestyle=":",
            label=f"t_settle = {settle_str}",
        )
    ax.set_xlabel("Time (µs)", fontsize=13)
    ax.set_ylabel("Output Voltage (V)", fontsize=13)
    ax.set_title(f"{title}\n{subtitle}", fontsize=14)
    ax.legend(fontsize=10, loc="best")
    apply_style(ax)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)
    return output_path


def write_inamp_report(
    output_dir: Path,
    *,
    engine: str,
    cfg: InAmpConfig,
    result: InAmpSimulationResult,
    bode_svg: Path,
    cmrr_svg: Path,
    noise_svg: Path,
    switch_svg: Path,
) -> Path:
    """Write ``INAMP_REPORT.md`` summarizing AC, CMRR, noise, and gain-switch benches."""
    from opamp_model.cli_helpers import resolve_engine_label

    am = result["ac"]["metrics"]
    cm = result["cmrr"]["metrics"]
    nm = result["noise"]["metrics"]
    sm = result["gain_switch"]["metrics"]
    path = output_dir / "INAMP_REPORT.md"
    settle_str = (
        f"{sm['settling_time_s']:.6g}" if np.isfinite(sm["settling_time_s"]) else "—"
    )
    rg_str = "∞ (open)" if math.isinf(cfg.effective_rg_ohm) else f"{cfg.effective_rg_ohm:.6g}"
    lines = [
        "# Instrumentation Amplifier / PGA bench",
        "",
        f"- **Engine:** {resolve_engine_label(engine)} (`{engine}`)",
        "",
        "## Macromodel parameters",
        "",
        "| Parameter | Value | Unit |",
        "| --- | --- | --- |",
        f"| RF | {cfg.rf_ohm:.6g} | Ω |",
        f"| RG (effective) | {rg_str} | Ω |",
        f"| GAIN_CODE | {cfg.gain_code} | — |",
        f"| Ideal Gain (`1 + 2*RF/RG`) | {cfg.ideal_gain:.6g} | V/V |",
        f"| Gain error | {cfg.gain_err_pct:.4g} | % |",
        f"| Gain tempco | {cfg.gain_tc_ppm_per_c:.4g} | ppm/°C |",
        f"| Stage-1 GBW | {cfg.gbw_hz:.6g} | Hz |",
        f"| Stage-2 BW | {cfg.stage2_bw_hz:.6g} | Hz |",
        f"| CMRR (G=1) / Pole | {cfg.cmrr_g1_db:.4g} dB / {cfg.cmrr_pole_hz:.6g} Hz | — |",
        f"| Input noise (`en_in` / `en_out`) | "
        f"{cfg.en_in_white_v_per_sqrt_hz * 1e9:.3g} / "
        f"{cfg.en_out_white_v_per_sqrt_hz * 1e9:.3g} | nV/√Hz |",
        f"| PGA switch | {cfg.g_switch_init:g} → {cfg.g_switch_final:g} | V/V |",
        "",
        "## Metrics",
        "",
        "| Metric | Value | Unit |",
        "| --- | --- | --- |",
        f"| `gain_dc_v_per_v` | {am['gain_dc_v_per_v']:.6g} | V/V |",
        f"| `gain_dc_db` | {am['gain_dc_db']:.4g} | dB |",
        f"| `bandwidth_hz` | {am['bandwidth_hz']:.6g} | Hz |",
        f"| `cmrr_dc_db` | {cm['cmrr_dc_db']:.4g} | dB |",
        f"| `cmrr_hf_db` | {cm['cmrr_hf_db']:.4g} | dB |",
        f"| `en_rti_1khz_v_per_sqrt_hz` | {nm['en_rti_1khz_v_per_sqrt_hz']:.6g} | V/√Hz |",
        f"| `integrated_noise_rms_v` | {nm['integrated_noise_rms_v']:.6g} | V |",
        f"| `switch_settling_time_s` | {settle_str} | s |",
        "",
        "## Figures",
        "",
        f"![InAmp Differential Bode]({bode_svg.name})",
        "",
        f"![InAmp CMRR]({cmrr_svg.name})",
        "",
        f"![InAmp Dual-Stage Noise]({noise_svg.name})",
        "",
        f"![InAmp Gain-Switch Transient]({switch_svg.name})",
        "",
        "## Artifacts",
        "",
        "| File | Description |",
        "| --- | --- |",
        "| `inamp_ac_bode.csv` | Frequency, gain_db, phase_deg |",
        "| `inamp_cmrr.csv` | Frequency, acm_db, cmrr_db |",
        "| `inamp_noise.csv` | Frequency, en_in, en_out_stage, en_rto, en_rti |",
        "| `inamp_gain_switch.csv` | Time, Vout, ideal gain |",
        f"| `{bode_svg.name}` | Differential gain Bode |",
        f"| `{cmrr_svg.name}` | CMRR vs frequency and gain |",
        f"| `{noise_svg.name}` | Dual-stage RTI noise breakdown |",
        f"| `{switch_svg.name}` | PGA gain-switch settling transient |",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
