"""SAR ADC Reference Buffer macromodel: closed-loop Zout(f) and kickback recovery."""

from __future__ import annotations

import math
from pathlib import Path
from typing import TypedDict

import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

from opamp_model.config import RefBufConfig
from opamp_model.io import log_frequency_sweep
from opamp_model.plot_style import (
    FIGSIZE,
    LINE_COLORS,
    LINEWIDTH_MAIN,
    LINEWIDTH_SECONDARY,
    apply_rcparams,
    apply_style,
)

_ZOUT_REFINE_POINTS = 200
_ZOUT_REFINE_MIN_RATIO = 1.01
_ZOUT_MERGE_RTOL = 1.0e-6


class RefBufZoutMetrics(TypedDict):
    """Scalar closed-loop output impedance metrics for the reference buffer."""

    zout_dc_ohm: float
    zout_peak_ohm: float
    zout_peak_freq_hz: float
    peaking_db: float


class RefBufKickbackMetrics(TypedDict):
    """Scalar SAR kickback droop and N-bit settling metrics."""

    vout_pre_v: float
    vout_target_v: float
    droop_peak_v: float
    overshoot_peak_v: float
    settling_time_s: float
    lsb_error_band_v: float
    settled: bool


class RefBufZoutResult(TypedDict):
    """Closed-loop output impedance sweep result."""

    frequency_hz: NDArray[np.float64]
    zout_ohm: NDArray[np.float64]
    zout_db_ohm: NDArray[np.float64]
    zout_phase_deg: NDArray[np.float64]
    zout_unloaded_ohm: NDArray[np.float64]
    zload_ohm: NDArray[np.float64]
    metrics: RefBufZoutMetrics


class RefBufKickbackResult(TypedDict):
    """SAR capacitive-DAC kickback transient result."""

    time_s: NDArray[np.float64]
    vout_v: NDArray[np.float64]
    i_kick_a: NDArray[np.float64]
    error_v: NDArray[np.float64]
    metrics: RefBufKickbackMetrics


class RefBufSimulationResult(TypedDict):
    """Combined Reference Buffer AC Zout and TRAN kickback result."""

    zout: RefBufZoutResult
    kickback: RefBufKickbackResult


def refbuf_open_loop_transfer(
    cfg: RefBufConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return open-loop buffer gain ``A(s) = A0 / ((1 + s/wp)(1 + s/wp2))``."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    a0 = max(cfg.a0_linear, 1.0)
    wp = 2.0 * math.pi * cfg.gbw_hz / a0
    s = 1j * 2.0 * math.pi * f
    aol = a0 / (1.0 + s / wp)
    if cfg.fp2_hz > 0.0:
        wp2 = 2.0 * math.pi * cfg.fp2_hz
        aol = aol / (1.0 + s / wp2)
    return aol.astype(np.complex128)


def refbuf_unloaded_zout(
    cfg: RefBufConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return unloaded closed-loop buffer output impedance ``Rout_ol / (1 + A(s))``."""
    aol = refbuf_open_loop_transfer(cfg, frequency_hz)
    return (cfg.rout_ol_ohm / (1.0 + aol)).astype(np.complex128)


def refbuf_load_impedance(
    cfg: RefBufConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return decoupling load impedance ``ESR + 1 / (s * Cload)``."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    if cfg.cload_f <= 0.0:
        return np.full(f.shape, np.inf + 0.0j, dtype=np.complex128)
    s = 1j * 2.0 * math.pi * np.maximum(f, 1.0e-30)
    return (cfg.esr_ohm + 1.0 / (s * cfg.cload_f)).astype(np.complex128)


def refbuf_closed_loop_zout(
    cfg: RefBufConfig,
    frequency_hz: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """Return loaded closed-loop output impedance ``Zout_buf(s) || Zload(s)``."""
    z_buf = refbuf_unloaded_zout(cfg, frequency_hz)
    if cfg.cload_f <= 0.0:
        return z_buf
    z_load = refbuf_load_impedance(cfg, frequency_hz)
    return ((z_buf * z_load) / (z_buf + z_load)).astype(np.complex128)


def extract_refbuf_zout_metrics(
    frequency_hz: NDArray[np.float64],
    zout_ohm: NDArray[np.float64],
) -> RefBufZoutMetrics:
    """Extract DC output impedance, inductive peak magnitude, and peak frequency."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    z = np.asarray(zout_ohm, dtype=np.float64)
    if len(f) == 0:
        return RefBufZoutMetrics(
            zout_dc_ohm=float("nan"),
            zout_peak_ohm=float("nan"),
            zout_peak_freq_hz=float("nan"),
            peaking_db=float("nan"),
        )
    z_dc = float(z[0])
    idx_peak = int(np.argmax(z))
    z_peak = float(z[idx_peak])
    f_peak = float(f[idx_peak])
    z_hf = float(z[-1])
    ref_level = max(z_hf, z_dc, 1.0e-30)
    peaking_db = float(20.0 * math.log10(max(z_peak, 1.0e-30) / ref_level))
    return RefBufZoutMetrics(
        zout_dc_ohm=z_dc,
        zout_peak_ohm=z_peak,
        zout_peak_freq_hz=f_peak,
        peaking_db=peaking_db,
    )


def zout_from_ac_bode(
    cfg: RefBufConfig,
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
    phase_deg: NDArray[np.float64],
) -> RefBufZoutResult:
    """Build a ``RefBufZoutResult`` from AC Bode columns (Itest = 1 A -> |Vout| in ohm)."""
    f = np.asarray(frequency_hz, dtype=np.float64)
    z_db = np.asarray(gain_db, dtype=np.float64)
    z_ohm = np.power(10.0, z_db / 20.0).astype(np.float64)
    phase = np.asarray(phase_deg, dtype=np.float64)
    z_unloaded = np.abs(refbuf_unloaded_zout(cfg, f)).astype(np.float64)
    z_load = np.abs(refbuf_load_impedance(cfg, f)).astype(np.float64)
    metrics = extract_refbuf_zout_metrics(f, z_ohm)
    return RefBufZoutResult(
        frequency_hz=f,
        zout_ohm=z_ohm,
        zout_db_ohm=z_db,
        zout_phase_deg=phase,
        zout_unloaded_ohm=z_unloaded,
        zload_ohm=z_load,
        metrics=metrics,
    )


def refbuf_peak_refinement_window(
    frequency_hz: NDArray[np.float64],
    zout_ohm: NDArray[np.float64],
    *,
    fine_points: int = _ZOUT_REFINE_POINTS,
) -> tuple[float, float, int] | None:
    """Return ``(f_lo, f_hi, points_per_decade)`` bracketing an interior Zout peak.

    Returns ``None`` when the sweep has no interior resonant peak or is already
    densely sampled across the peak bracket.
    """
    f = np.asarray(frequency_hz, dtype=np.float64)
    z = np.asarray(zout_ohm, dtype=np.float64)
    if len(f) < 3 or len(f) != len(z):
        return None
    finite = np.isfinite(f) & np.isfinite(z) & (f > 0.0)
    if int(np.count_nonzero(finite)) < 3:
        return None
    f = f[finite]
    z = z[finite]
    order = np.argsort(f)
    f = f[order]
    z = z[order]

    idx_peak = int(np.argmax(z))
    if idx_peak <= 0 or idx_peak >= len(f) - 1:
        return None
    if z[idx_peak] <= min(z[idx_peak - 1], z[idx_peak + 1]):
        return None

    f_lo = float(f[idx_peak - 1])
    f_hi = float(f[idx_peak + 1])
    if f_lo <= 0.0 or f_hi <= f_lo or (f_hi / f_lo) <= _ZOUT_REFINE_MIN_RATIO:
        return None

    decades = math.log10(f_hi / f_lo)
    dec_fine = max(200, int(math.ceil(fine_points / max(decades, 1.0e-6))))
    return f_lo, f_hi, dec_fine


def merge_refbuf_zout_sweeps(
    f_coarse: NDArray[np.float64],
    z_db_coarse: NDArray[np.float64],
    phase_coarse: NDArray[np.float64],
    f_fine: NDArray[np.float64],
    z_db_fine: NDArray[np.float64],
    phase_fine: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Merge coarse and locally refined AC sweeps into a sorted unique frequency grid."""
    f_all = np.concatenate(
        [np.asarray(f_coarse, dtype=np.float64), np.asarray(f_fine, dtype=np.float64)]
    )
    db_all = np.concatenate(
        [np.asarray(z_db_coarse, dtype=np.float64), np.asarray(z_db_fine, dtype=np.float64)]
    )
    ph_all = np.concatenate(
        [np.asarray(phase_coarse, dtype=np.float64), np.asarray(phase_fine, dtype=np.float64)]
    )
    order = np.argsort(f_all, kind="mergesort")
    f_sorted = f_all[order]
    db_sorted = db_all[order]
    ph_sorted = ph_all[order]
    if len(f_sorted) == 0:
        return f_sorted, db_sorted, ph_sorted

    keep = [0]
    last_f = float(f_sorted[0])
    for idx in range(1, len(f_sorted)):
        cur_f = float(f_sorted[idx])
        if abs(cur_f - last_f) > _ZOUT_MERGE_RTOL * max(abs(cur_f), abs(last_f), 1.0e-30):
            keep.append(idx)
            last_f = cur_f
    keep_idx = np.asarray(keep, dtype=np.intp)
    return f_sorted[keep_idx], db_sorted[keep_idx], ph_sorted[keep_idx]


def simulate_refbuf_zout(cfg: RefBufConfig) -> RefBufZoutResult:
    """Run analytical closed-loop output impedance AC sweep (Python macromodel)."""
    f_coarse = log_frequency_sweep(
        cfg.sweep.f_start_hz,
        cfg.sweep.f_stop_hz,
        cfg.sweep.points_per_decade,
    )
    z_coarse = np.abs(refbuf_closed_loop_zout(cfg, f_coarse)).astype(np.float64)
    window = refbuf_peak_refinement_window(f_coarse, z_coarse)
    if window is not None:
        f_lo, f_hi, dec_fine = window
        f_fine = log_frequency_sweep(f_lo, f_hi, dec_fine)
        zeros_c = np.zeros_like(f_coarse)
        zeros_f = np.zeros_like(f_fine)
        f, _, _ = merge_refbuf_zout_sweeps(f_coarse, zeros_c, zeros_c, f_fine, zeros_f, zeros_f)
    else:
        f = f_coarse

    z_cl = refbuf_closed_loop_zout(cfg, f)
    z_ohm = np.abs(z_cl).astype(np.float64)
    z_db = (20.0 * np.log10(np.maximum(z_ohm, 1.0e-30))).astype(np.float64)
    phase_deg = np.degrees(np.angle(z_cl)).astype(np.float64)
    z_unloaded = np.abs(refbuf_unloaded_zout(cfg, f)).astype(np.float64)
    z_load = np.abs(refbuf_load_impedance(cfg, f)).astype(np.float64)
    metrics = extract_refbuf_zout_metrics(f, z_ohm)
    return RefBufZoutResult(
        frequency_hz=f,
        zout_ohm=z_ohm,
        zout_db_ohm=z_db,
        zout_phase_deg=phase_deg,
        zout_unloaded_ohm=z_unloaded,
        zload_ohm=z_load,
        metrics=metrics,
    )


def kickback_current_waveform(
    cfg: RefBufConfig,
    time_s: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Return SAR capacitive-DAC kickback sink current waveform (A) vs time.

    - ``kick_mode == "pulse"``: trapezoid pulse with delay ``t_delay_s``, rise/fall
      ``t_edge_s``, flat width ``max(t_kick_s - t_edge_s, 0)``, peak ``q_kick_c / t_kick_s``
      (exact total charge = ``q_kick_c``; matches SPICE ``PULSE``).
    - ``kick_mode == "step"``: ramp from 0 to ``kick_step_a`` over ``t_edge_s`` at ``t_delay_s``.
    """
    t = np.asarray(time_s, dtype=np.float64)
    t0 = cfg.t_delay_s
    te = max(cfg.t_edge_s, 1.0e-15)
    i_peak = cfg.i_kick_peak_a
    out = np.zeros_like(t, dtype=np.float64)

    if cfg.kick_mode == "step":
        rising = (t >= t0) & (t < t0 + te)
        out[rising] = i_peak * (t[rising] - t0) / te
        out[t >= t0 + te] = i_peak
        return out

    pw = max(cfg.t_kick_s - te, 0.0)
    t1 = t0 + te
    t2 = t1 + pw
    t3 = t2 + te

    rising = (t >= t0) & (t < t1)
    flat = (t >= t1) & (t < t2)
    falling = (t >= t2) & (t < t3)
    out[rising] = i_peak * (t[rising] - t0) / te
    out[flat] = i_peak
    out[falling] = i_peak * (1.0 - (t[falling] - t2) / te)
    return out


def refbuf_dc_equilibrium(cfg: RefBufConfig, *, i_load_a: float = 0.0) -> float | None:
    """Solve exact DC output equilibrium ``Vout`` under DC sink load ``i_load_a``.

    Accounts for open-loop DC gain ``A0``, series ``ROUT_OL_OHM``, smooth ``tanh``
    output current limit ``ISC_A``, and optional dominant-pole slew saturation
    ``SR_V_PER_S`` (matching Verilog-A and ngspice). Returns ``None`` when the
    requested load exceeds ``ISC_A`` (no finite DC equilibrium).
    """
    a0 = max(cfg.a0_linear, 1.0)
    r_ol = max(cfg.rout_ol_ohm, 1.0e-6)
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    v_in_dc = cfg.vref_v + cfg.vos_v + cfg.vos_tc_v_per_c * dt_c

    if cfg.isc_a > 0.0:
        if abs(i_load_a) >= cfg.isc_a:
            return None
        dv_out = r_ol * cfg.isc_a * math.atanh(i_load_a / cfg.isc_a)
    else:
        dv_out = r_ol * i_load_a

    if cfg.slew_vps <= 0.0:
        return (a0 * v_in_dc - dv_out) / (1.0 + a0)

    gm = 2.0 * math.pi * cfg.gbw_hz
    wp = gm / a0
    vsat = max(cfg.slew_vps / gm, 1.0e-6)
    v_int_max = cfg.slew_vps / wp

    def _residual(vo: float) -> tuple[float, float]:
        x = (v_in_dc - vo) / vsat
        th = math.tanh(x)
        sech2 = 1.0 - th * th
        f_val = v_int_max * th - vo - dv_out
        df_dvo = -(v_int_max / vsat) * sech2 - 1.0
        return f_val, df_dvo

    # F(vo) is strictly decreasing everywhere; bracket around exact range of V_int.
    lo = -v_int_max - dv_out - 1.0
    hi = v_int_max - dv_out + 1.0
    vo = min(max((a0 * v_in_dc - dv_out) / (1.0 + a0), lo), hi)

    for _ in range(64):
        f_val, df_dvo = _residual(vo)
        if abs(f_val) <= 1.0e-14 * max(1.0, abs(v_in_dc), abs(dv_out)):
            return vo
        if f_val > 0.0:
            lo = vo
        else:
            hi = vo
        step = -f_val / df_dvo
        cand = vo + step
        if not (lo < cand < hi):
            cand = 0.5 * (lo + hi)
        if abs(cand - vo) <= 1.0e-15 * max(1.0, abs(vo)):
            return cand
        vo = cand
    return vo


def extract_refbuf_kickback_metrics(
    cfg: RefBufConfig,
    time_s: NDArray[np.float64],
    vout_v: NDArray[np.float64],
) -> RefBufKickbackMetrics:
    """Extract peak droop, overshoot, and N-bit settling time from kickback transient."""
    t = np.asarray(time_s, dtype=np.float64)
    v = np.asarray(vout_v, dtype=np.float64)
    band = cfg.settling_band_v
    if len(t) < 2:
        return RefBufKickbackMetrics(
            vout_pre_v=float("nan"),
            vout_target_v=float("nan"),
            droop_peak_v=float("nan"),
            overshoot_peak_v=float("nan"),
            settling_time_s=float("nan"),
            lsb_error_band_v=band,
            settled=False,
        )

    pre_mask = t <= cfg.t_delay_s
    v_pre = float(v[pre_mask][-1]) if np.any(pre_mask) else float(v[0])
    if cfg.kick_mode == "step":
        v_eq_0 = refbuf_dc_equilibrium(cfg, i_load_a=0.0)
        v_eq_step = refbuf_dc_equilibrium(cfg, i_load_a=cfg.kick_step_a)
        if v_eq_0 is not None and v_eq_step is not None:
            v_target = v_pre + (v_eq_step - v_eq_0)
        else:
            v_target = float("nan")
    else:
        v_target = v_pre

    post_idx = np.flatnonzero(t >= cfg.t_delay_s)
    if len(post_idx) == 0:
        post_idx = np.arange(len(t))

    t_post = t[post_idx]
    v_post = v[post_idx]
    droop_peak = float(max(0.0, float(np.max(v_pre - v_post))))

    if not math.isfinite(v_target):
        return RefBufKickbackMetrics(
            vout_pre_v=v_pre,
            vout_target_v=float("nan"),
            droop_peak_v=droop_peak,
            overshoot_peak_v=float("nan"),
            settling_time_s=float("nan"),
            lsb_error_band_v=band,
            settled=False,
        )

    err_post = v_post - v_target
    overshoot_peak = float(max(0.0, float(np.max(err_post))))

    outside = np.flatnonzero(np.abs(err_post) > band)
    if len(outside) == 0:
        return RefBufKickbackMetrics(
            vout_pre_v=v_pre,
            vout_target_v=v_target,
            droop_peak_v=droop_peak,
            overshoot_peak_v=overshoot_peak,
            settling_time_s=0.0,
            lsb_error_band_v=band,
            settled=True,
        )

    last_out = int(outside[-1])
    if last_out >= len(t_post) - 1:
        return RefBufKickbackMetrics(
            vout_pre_v=v_pre,
            vout_target_v=v_target,
            droop_peak_v=droop_peak,
            overshoot_peak_v=overshoot_peak,
            settling_time_s=float("nan"),
            lsb_error_band_v=band,
            settled=False,
        )

    # Linearly interpolate exact band-entry crossing between last_out and last_out + 1.
    e0 = abs(float(err_post[last_out]))
    e1 = abs(float(err_post[last_out + 1]))
    t0 = float(t_post[last_out])
    t1 = float(t_post[last_out + 1])
    if e0 != e1:
        frac = float(np.clip((e0 - band) / (e0 - e1), 0.0, 1.0))
    else:
        frac = 0.0
    t_cross = t0 + frac * (t1 - t0)
    t_settle = max(0.0, t_cross - cfg.t_delay_s)

    return RefBufKickbackMetrics(
        vout_pre_v=v_pre,
        vout_target_v=v_target,
        droop_peak_v=droop_peak,
        overshoot_peak_v=overshoot_peak,
        settling_time_s=float(t_settle),
        lsb_error_band_v=band,
        settled=True,
    )


def kickback_from_tran(
    cfg: RefBufConfig,
    time_s: NDArray[np.float64],
    vout_v: NDArray[np.float64],
) -> RefBufKickbackResult:
    """Build a ``RefBufKickbackResult`` from SPICE/Spectre transient samples."""
    t = np.asarray(time_s, dtype=np.float64)
    v = np.asarray(vout_v, dtype=np.float64)
    i_kick = kickback_current_waveform(cfg, t)
    metrics = extract_refbuf_kickback_metrics(cfg, t, v)
    err = (v - metrics["vout_target_v"]).astype(np.float64)
    return RefBufKickbackResult(
        time_s=t,
        vout_v=v,
        i_kick_a=i_kick,
        error_v=err,
        metrics=metrics,
    )


def _solve_refbuf_linear_trap(
    cfg: RefBufConfig,
    time_s: NDArray[np.float64],
    i_kick: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Integrate the exact linear RefBuf + Cload/ESR circuit with implicit trapezoidal rule."""
    a0 = max(cfg.a0_linear, 1.0)
    wp = 2.0 * math.pi * cfg.gbw_hz / a0
    gm = 2.0 * math.pi * cfg.gbw_hz
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    v_in_dc = cfg.vref_v + cfg.vos_v + cfg.vos_tc_v_per_c * dt_c
    v_eq = v_in_dc * a0 / (1.0 + a0)

    r_ol = max(cfg.rout_ol_ohm, 1.0e-6)
    g_o = 1.0 / r_ol
    has_fp2 = cfg.fp2_hz > 0.0
    wp2 = 2.0 * math.pi * cfg.fp2_hz if has_fp2 else 0.0
    has_cap = cfg.cload_f > 0.0
    has_esr = has_cap and cfg.esr_ohm > 0.0

    # State ordering:
    # - 2-state (no fp2, has cap): [x1, vc]
    # - 3-state (fp2, has cap):    [x1, x2, vc]
    # - 1/2-state (no cap):        [x1] or [x1, x2]
    n_pts = len(time_s)
    vout = np.empty(n_pts, dtype=np.float64)
    vout[0] = v_eq

    if not has_cap:
        # Purely resistive output: vout = vint - r_ol * i_kick
        n_st = 2 if has_fp2 else 1
        m_mat = np.zeros((n_st, n_st), dtype=np.float64)
        b_dc = np.zeros(n_st, dtype=np.float64)
        b_i = np.zeros(n_st, dtype=np.float64)
        if has_fp2:
            m_mat[0, 0] = -wp
            m_mat[0, 1] = -gm
            m_mat[1, 0] = wp2
            m_mat[1, 1] = -wp2
            b_dc[0] = gm * v_in_dc
            b_i[0] = gm * r_ol
            x = np.array([v_eq, v_eq], dtype=np.float64)
        else:
            m_mat[0, 0] = -(wp + gm)
            b_dc[0] = gm * v_in_dc
            b_i[0] = gm * r_ol
            x = np.array([v_eq], dtype=np.float64)

        eye = np.eye(n_st, dtype=np.float64)
        for k in range(n_pts - 1):
            h = float(time_s[k + 1] - time_s[k])
            lhs = eye - 0.5 * h * m_mat
            rhs = (eye + 0.5 * h * m_mat) @ x + 0.5 * h * (
                2.0 * b_dc + b_i * (i_kick[k] + i_kick[k + 1])
            )
            x = np.linalg.solve(lhs, rhs)
            v_int = float(x[1] if has_fp2 else x[0])
            vout[k + 1] = v_int - r_ol * float(i_kick[k + 1])
        return vout

    if has_esr:
        g_e = 1.0 / cfg.esr_ohm
        g_sum = g_o + g_e
        # vout = (g_o * v_int + g_e * vc - i_kick) / g_sum
        c_vint = g_o / g_sum
        c_vc = g_e / g_sum
        c_ik = -1.0 / g_sum
        inv_c_esr = 1.0 / (cfg.cload_f * cfg.esr_ohm)
        if has_fp2:
            m_mat = np.array(
                [
                    [-wp, -gm * c_vint, -gm * c_vc],
                    [wp2, -wp2, 0.0],
                    [0.0, inv_c_esr * c_vint, inv_c_esr * (c_vc - 1.0)],
                ],
                dtype=np.float64,
            )
            b_dc = np.array([gm * v_in_dc, 0.0, 0.0], dtype=np.float64)
            b_i = np.array([-gm * c_ik, 0.0, inv_c_esr * c_ik], dtype=np.float64)
            x = np.array([v_eq, v_eq, v_eq], dtype=np.float64)
        else:
            m_mat = np.array(
                [
                    [-(wp + gm * c_vint), -gm * c_vc],
                    [inv_c_esr * c_vint, inv_c_esr * (c_vc - 1.0)],
                ],
                dtype=np.float64,
            )
            b_dc = np.array([gm * v_in_dc, 0.0], dtype=np.float64)
            b_i = np.array([-gm * c_ik, inv_c_esr * c_ik], dtype=np.float64)
            x = np.array([v_eq, v_eq], dtype=np.float64)

        n_st = len(x)
        eye = np.eye(n_st, dtype=np.float64)
        h_const = float(time_s[1] - time_s[0])
        lhs_inv = np.linalg.inv(eye - 0.5 * h_const * m_mat)
        rhs_mat = eye + 0.5 * h_const * m_mat
        uniform = bool(np.allclose(np.diff(time_s), h_const, rtol=1.0e-6, atol=1.0e-18))

        for k in range(n_pts - 1):
            if uniform:
                rhs = rhs_mat @ x + 0.5 * h_const * (
                    2.0 * b_dc + b_i * (i_kick[k] + i_kick[k + 1])
                )
                x = lhs_inv @ rhs
            else:
                h = float(time_s[k + 1] - time_s[k])
                lhs = eye - 0.5 * h * m_mat
                rhs = (eye + 0.5 * h * m_mat) @ x + 0.5 * h * (
                    2.0 * b_dc + b_i * (i_kick[k] + i_kick[k + 1])
                )
                x = np.linalg.solve(lhs, rhs)
            v_int = float(x[1] if has_fp2 else x[0])
            vc = float(x[-1])
            vout[k + 1] = c_vint * v_int + c_vc * vc + c_ik * float(i_kick[k + 1])
        return vout

    # Zero-ESR capacitor: vout = vc, Cload * dvc/dt = (v_int - vc)/r_ol - i_kick
    inv_cr = 1.0 / (cfg.cload_f * r_ol)
    inv_c = 1.0 / cfg.cload_f
    if has_fp2:
        m_mat = np.array(
            [
                [-wp, 0.0, -gm],
                [wp2, -wp2, 0.0],
                [0.0, inv_cr, -inv_cr],
            ],
            dtype=np.float64,
        )
        b_dc = np.array([gm * v_in_dc, 0.0, 0.0], dtype=np.float64)
        b_i = np.array([0.0, 0.0, -inv_c], dtype=np.float64)
        x = np.array([v_eq, v_eq, v_eq], dtype=np.float64)
    else:
        m_mat = np.array(
            [
                [-wp, -gm],
                [inv_cr, -inv_cr],
            ],
            dtype=np.float64,
        )
        b_dc = np.array([gm * v_in_dc, 0.0], dtype=np.float64)
        b_i = np.array([0.0, -inv_c], dtype=np.float64)
        x = np.array([v_eq, v_eq], dtype=np.float64)

    n_st = len(x)
    eye = np.eye(n_st, dtype=np.float64)
    h_const = float(time_s[1] - time_s[0])
    lhs_inv = np.linalg.inv(eye - 0.5 * h_const * m_mat)
    rhs_mat = eye + 0.5 * h_const * m_mat
    uniform = bool(np.allclose(np.diff(time_s), h_const, rtol=1.0e-6, atol=1.0e-18))

    for k in range(n_pts - 1):
        if uniform:
            rhs = rhs_mat @ x + 0.5 * h_const * (
                2.0 * b_dc + b_i * (i_kick[k] + i_kick[k + 1])
            )
            x = lhs_inv @ rhs
        else:
            h = float(time_s[k + 1] - time_s[k])
            lhs = eye - 0.5 * h * m_mat
            rhs = (eye + 0.5 * h * m_mat) @ x + 0.5 * h * (
                2.0 * b_dc + b_i * (i_kick[k] + i_kick[k + 1])
            )
            x = np.linalg.solve(lhs, rhs)
        vout[k + 1] = float(x[-1])
    return vout


def _solve_refbuf_nonlinear_rk4(
    cfg: RefBufConfig,
    time_s: NDArray[np.float64],
    i_kick: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Integrate RefBuf with slew-rate / ISC current limiting via sub-stepped RK4."""
    a0 = max(cfg.a0_linear, 1.0)
    wp = 2.0 * math.pi * cfg.gbw_hz / a0
    gm = 2.0 * math.pi * cfg.gbw_hz
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    v_in_dc = cfg.vref_v + cfg.vos_v + cfg.vos_tc_v_per_c * dt_c
    v_eq_solved = refbuf_dc_equilibrium(cfg, i_load_a=0.0)
    v_eq = v_eq_solved if v_eq_solved is not None else v_in_dc * a0 / (1.0 + a0)
    r_ol = max(cfg.rout_ol_ohm, 1.0e-6)
    esr = max(cfg.esr_ohm, 0.0)
    cload = max(cfg.cload_f, 0.0)
    wp2 = 2.0 * math.pi * cfg.fp2_hz if cfg.fp2_hz > 0.0 else 0.0
    sr = cfg.slew_vps
    isc = cfg.isc_a

    def _i_buf(v_int: float, v_out: float) -> float:
        raw = (v_int - v_out) / r_ol
        if isc > 0.0:
            return isc * math.tanh(raw / isc)
        return raw

    def _solve_vout(v_int: float, vc: float, ik: float) -> float:
        if cload <= 0.0:
            if isc > 0.0:
                if abs(ik) >= isc * 0.999:
                    return v_int - math.copysign(r_ol * isc * 4.0, ik)
                return v_int - r_ol * isc * math.atanh(ik / isc)
            return v_int - r_ol * ik
        if esr <= 0.0:
            return vc
        # Solve _i_buf(v_int, vo) + (vc - vo)/esr - ik = 0 via 4 Newton steps.
        vo = (v_int / r_ol + vc / esr - ik) / (1.0 / r_ol + 1.0 / esr)
        if isc <= 0.0:
            return vo
        for _ in range(5):
            raw = (v_int - vo) / r_ol
            th = math.tanh(raw / isc)
            f_val = isc * th + (vc - vo) / esr - ik
            sech2 = 1.0 - th * th
            df_dvo = -(sech2 / r_ol) - (1.0 / esr)
            vo -= f_val / df_dvo
        return vo

    def _deriv(x1: float, x2: float, vc: float, ik: float) -> tuple[float, float, float]:
        v_int = x2 if wp2 > 0.0 else x1
        vo = _solve_vout(v_int, vc, ik)
        v_err = v_in_dc - vo
        if sr > 0.0:
            vsat = max(sr / gm, 1.0e-6)
            dx1 = sr * math.tanh(v_err / vsat) - wp * x1
        else:
            dx1 = gm * v_err - wp * x1
        dx2 = wp2 * (x1 - x2) if wp2 > 0.0 else dx1
        if cload > 0.0:
            if esr > 0.0:
                dvc = (vo - vc) / (cload * esr)
            else:
                dvc = (_i_buf(v_int, vc) - ik) / cload
        else:
            dvc = 0.0
        return dx1, dx2, dvc

    n_pts = len(time_s)
    vout = np.empty(n_pts, dtype=np.float64)
    x1, x2, vc = v_eq, v_eq, v_eq
    vout[0] = v_eq
    n_sub = 4
    for k in range(n_pts - 1):
        h = float(time_s[k + 1] - time_s[k]) / n_sub
        ik0 = float(i_kick[k])
        ik1 = float(i_kick[k + 1])
        for j in range(n_sub):
            f0 = j / n_sub
            fm = (j + 0.5) / n_sub
            f1 = (j + 1.0) / n_sub
            i0 = ik0 + f0 * (ik1 - ik0)
            im = ik0 + fm * (ik1 - ik0)
            i1 = ik0 + f1 * (ik1 - ik0)
            k1 = _deriv(x1, x2, vc, i0)
            k2 = _deriv(x1 + 0.5 * h * k1[0], x2 + 0.5 * h * k1[1], vc + 0.5 * h * k1[2], im)
            k3 = _deriv(x1 + 0.5 * h * k2[0], x2 + 0.5 * h * k2[1], vc + 0.5 * h * k2[2], im)
            k4 = _deriv(x1 + h * k3[0], x2 + h * k3[1], vc + h * k3[2], i1)
            x1 += (h / 6.0) * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0])
            x2 += (h / 6.0) * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1])
            vc += (h / 6.0) * (k1[2] + 2.0 * k2[2] + 2.0 * k3[2] + k4[2])
        v_int = x2 if wp2 > 0.0 else x1
        vout[k + 1] = _solve_vout(v_int, vc, ik1)
    return vout


def simulate_refbuf_kickback(cfg: RefBufConfig) -> RefBufKickbackResult:
    """Run SAR ADC capacitive-DAC kickback recovery transient (Python macromodel)."""
    n_steps = max(int(round(cfg.duration_s / cfg.dt_s)), 10)
    base_t = np.linspace(0.0, n_steps * cfg.dt_s, n_steps + 1, dtype=np.float64)
    # Include exact pulse/step breakpoints so trapezoidal integration matches SPICE/Spectre.
    t0 = cfg.t_delay_s
    te = max(cfg.t_edge_s, 1.0e-15)
    extra = [t0, t0 + te]
    if cfg.kick_mode != "step":
        pw = max(cfg.t_kick_s - te, 0.0)
        extra.extend([t0 + te + pw, t0 + 2.0 * te + pw])
    bp = np.asarray([t for t in extra if 0.0 < t < base_t[-1]], dtype=np.float64)
    time_s = np.unique(np.concatenate([base_t, bp])) if len(bp) else base_t
    i_kick = kickback_current_waveform(cfg, time_s)
    if cfg.slew_vps > 0.0 or cfg.isc_a > 0.0:
        vout = _solve_refbuf_nonlinear_rk4(cfg, time_s, i_kick)
    else:
        vout = _solve_refbuf_linear_trap(cfg, time_s, i_kick)
    metrics = extract_refbuf_kickback_metrics(cfg, time_s, vout)
    err = (vout - metrics["vout_target_v"]).astype(np.float64)
    return RefBufKickbackResult(
        time_s=time_s,
        vout_v=vout,
        i_kick_a=i_kick,
        error_v=err,
        metrics=metrics,
    )


def simulate_refbuf(cfg: RefBufConfig) -> RefBufSimulationResult:
    """Run both closed-loop Zout(f) and SAR kickback recovery simulations."""
    return RefBufSimulationResult(
        zout=simulate_refbuf_zout(cfg),
        kickback=simulate_refbuf_kickback(cfg),
    )


def write_refbuf_zout_csv(path: Path, result: RefBufZoutResult) -> None:
    """Write closed-loop Zout(f) CSV (frequency, zout_ohm, zout_db_ohm, zout_phase_deg)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.column_stack(
        [
            result["frequency_hz"],
            result["zout_ohm"],
            result["zout_db_ohm"],
            result["zout_phase_deg"],
        ]
    )
    np.savetxt(
        path,
        data,
        delimiter=",",
        header="frequency_hz,zout_ohm,zout_db_ohm,zout_phase_deg",
        comments="",
    )


def write_refbuf_kickback_csv(path: Path, result: RefBufKickbackResult) -> None:
    """Write kickback transient CSV (time_s, vout_v, i_kick_a, error_v)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.column_stack(
        [
            result["time_s"],
            result["vout_v"],
            result["i_kick_a"],
            result["error_v"],
        ]
    )
    np.savetxt(
        path,
        data,
        delimiter=",",
        header="time_s,vout_v,i_kick_a,error_v",
        comments="",
    )


def plot_refbuf_zout(
    result: RefBufZoutResult,
    output_path: Path,
    *,
    title: str = "Reference Buffer Closed-Loop Zout(f)",
) -> Path:
    """Plot closed-loop |Zout(f)| with inductive peaking and standalone phase SVG."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    f = result["frequency_hz"]
    m = result["metrics"]
    subtitle = (
        f"Zout(DC)={m['zout_dc_ohm'] * 1e3:.3g} mΩ  "
        f"Peak={m['zout_peak_ohm']:.3g} Ω @ {m['zout_peak_freq_hz'] / 1e3:.3g} kHz"
    )

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.loglog(
        f,
        result["zout_ohm"],
        color=LINE_COLORS["gain"],
        linewidth=LINEWIDTH_MAIN,
        label="|Zout_cl| (loaded)",
    )
    ax.loglog(
        f,
        result["zout_unloaded_ohm"],
        color="#666666",
        linewidth=LINEWIDTH_SECONDARY,
        linestyle="--",
        label="|Zout_buf| (unloaded)",
    )
    if np.all(np.isfinite(result["zload_ohm"])):
        ax.loglog(
            f,
            result["zload_ohm"],
            color="#999999",
            linewidth=LINEWIDTH_SECONDARY,
            linestyle=":",
            label="|Zload| (Cload + ESR)",
        )
    if np.isfinite(m["zout_peak_freq_hz"]) and np.isfinite(m["zout_peak_ohm"]):
        ax.scatter(
            [m["zout_peak_freq_hz"]],
            [m["zout_peak_ohm"]],
            color="#d62728",
            zorder=5,
            s=40,
            label=f"Inductive peak ({m['zout_peak_ohm']:.2f} Ω)",
        )
    ax.set_xlabel("Frequency (Hz)", fontsize=13)
    ax.set_ylabel("|Zout| (Ω)", fontsize=13)
    ax.set_title(f"{title}\n{subtitle}", fontsize=14)
    ax.legend(fontsize=10, loc="best")
    apply_style(ax)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)

    phase_path = output_path.with_name(f"{output_path.stem}_phase{output_path.suffix}")
    fig, ax_p = plt.subplots(figsize=FIGSIZE)
    ax_p.semilogx(f, result["zout_phase_deg"], color=LINE_COLORS["gain"], linewidth=LINEWIDTH_MAIN)
    ax_p.axhline(0.0, color="#888888", linewidth=1.0, linestyle="--")
    ax_p.set_xlabel("Frequency (Hz)", fontsize=13)
    ax_p.set_ylabel("Phase (deg)", fontsize=13)
    ax_p.set_title(f"{title} — Phase", fontsize=14)
    apply_style(ax_p)
    fig.tight_layout()
    fig.savefig(phase_path, format="svg")
    plt.close(fig)
    return output_path


def plot_refbuf_kickback(
    cfg: RefBufConfig,
    result: RefBufKickbackResult,
    output_path: Path,
    *,
    title: str = "Reference Buffer SAR Kickback Recovery",
) -> Path:
    """Plot kickback droop and recovery error waveform with ±0.5 LSB settling band."""
    apply_rcparams()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    m = result["metrics"]
    t_us = result["time_s"] * 1.0e6
    err_mv = result["error_v"] * 1.0e3
    band_mv = m["lsb_error_band_v"] * 1.0e3
    settle_str = (
        f"{m['settling_time_s'] * 1e6:.3g} µs"
        if np.isfinite(m["settling_time_s"])
        else "not settled"
    )
    subtitle = (
        f"Droop={m['droop_peak_v'] * 1e3:.3g} mV  "
        f"t_settle({cfg.lsb_tol:g} LSB @ {cfg.adc_bits}b = ±{band_mv * 1e3:.3g} µV) = {settle_str}"
    )

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.plot(
        t_us,
        err_mv,
        color=LINE_COLORS["gain"],
        linewidth=LINEWIDTH_MAIN,
        label="Vout − Vtarget",
    )
    ax.axhspan(-band_mv, band_mv, color="#2ca02c", alpha=0.18, label=f"±{cfg.lsb_tol:g} LSB band")
    ax.axhline(0.0, color="#666666", linewidth=0.8, linestyle="--")
    if np.isfinite(m["settling_time_s"]):
        t_settle_abs_us = (cfg.t_delay_s + m["settling_time_s"]) * 1.0e6
        ax.axvline(
            t_settle_abs_us,
            color="#d62728",
            linewidth=1.2,
            linestyle=":",
            label=f"t_settle = {settle_str}",
        )
    ax.set_xlabel("Time (µs)", fontsize=13)
    ax.set_ylabel("Reference Error (mV)", fontsize=13)
    ax.set_title(f"{title}\n{subtitle}", fontsize=14)
    ax.legend(fontsize=10, loc="best")
    apply_style(ax)
    fig.tight_layout()
    fig.savefig(output_path, format="svg")
    plt.close(fig)
    return output_path


def write_refbuf_report(
    output_dir: Path,
    *,
    engine: str,
    cfg: RefBufConfig,
    result: RefBufSimulationResult,
    zout_svg: Path,
    kickback_svg: Path,
) -> Path:
    """Write ``REFBUF_REPORT.md`` with Zout(f) and kickback recovery figures & metrics."""
    from opamp_model.cli_helpers import resolve_engine_label

    zm = result["zout"]["metrics"]
    km = result["kickback"]["metrics"]
    path = output_dir / "REFBUF_REPORT.md"
    settle_str = (
        f"{km['settling_time_s']:.6g}" if np.isfinite(km["settling_time_s"]) else "—"
    )
    lines = [
        "# Reference Buffer bench (Zout + SAR kickback)",
        "",
        f"- **Engine:** {resolve_engine_label(engine)} (`{engine}`)",
        "",
        "## Macromodel parameters",
        "",
        "| Parameter | Value | Unit |",
        "| --- | --- | --- |",
        f"| Vref | {cfg.vref_v:.6g} | V |",
        f"| A0 | {cfg.a0_db:.6g} | dB |",
        f"| GBW | {cfg.gbw_hz:.6g} | Hz |",
        f"| Rout (open-loop) | {cfg.rout_ol_ohm:.6g} | Ω |",
        f"| Cload | {cfg.cload_f:.6g} | F |",
        f"| ESR | {cfg.esr_ohm:.6g} | Ω |",
        f"| Q_kick | {cfg.q_kick_c:.6g} | C |",
        f"| t_kick | {cfg.t_kick_s:.6g} | s |",
        f"| SAR resolution | {cfg.adc_bits} | "
        f"bit ({cfg.lsb_tol:g} LSB = {cfg.settling_band_v:.4g} V) |",
        "",
        "## Metrics",
        "",
        "| Metric | Value | Unit |",
        "| --- | --- | --- |",
        f"| `zout_dc_ohm` | {zm['zout_dc_ohm']:.6g} | Ω |",
        f"| `zout_peak_ohm` | {zm['zout_peak_ohm']:.6g} | Ω |",
        f"| `zout_peak_freq_hz` | {zm['zout_peak_freq_hz']:.6g} | Hz |",
        f"| `peaking_db` | {zm['peaking_db']:.4g} | dB |",
        f"| `droop_peak_v` | {km['droop_peak_v']:.6g} | V |",
        f"| `settling_time_s` | {settle_str} | s |",
        f"| `lsb_error_band_v` | {km['lsb_error_band_v']:.6g} | V |",
        "",
        "## Figures",
        "",
        f"![Closed-loop Zout(f)]({zout_svg.name})",
        "",
        f"![SAR Kickback Recovery]({kickback_svg.name})",
        "",
        "## Artifacts",
        "",
        "| File | Description |",
        "| --- | --- |",
        "| `refbuf_zout.csv` | Frequency, |Zout|, Zout (dBΩ), phase |",
        "| `refbuf_kickback.csv` | Time, Vout, Ikick, error |",
        f"| `{zout_svg.name}` | Closed-loop Zout(f) with inductive peak |",
        f"| `{kickback_svg.name}` | SAR kickback droop & N-bit recovery |",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
