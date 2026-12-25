"""Regression tests for v0.5.0 R1 GPT review P1 fixes (items 1-7)."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from opamp_model.cli_helpers import add_inamp_args, add_noise_args, build_inamp_config
from opamp_model.cm_ps import simulate_psrr
from opamp_model.compare import compare_engines
from opamp_model.config import InAmpConfig, OpampConfig, OpampNoiseConfig, RefBufConfig
from opamp_model.inamp import simulate_inamp_noise
from opamp_model.io import package_root
from opamp_model.metrics import build_metrics_report
from opamp_model.model import simulate_ac, simulate_noise
from opamp_model.ngspice_engine import (
    render_ngspice_inamp_noise_netlist,
    render_ngspice_refbuf_zout_netlist,
    simulate_inamp_noise_ngspice,
    simulate_refbuf_kickback_ngspice,
    simulate_refbuf_zout_ngspice,
)
from opamp_model.refbuf import (
    extract_refbuf_kickback_metrics,
    refbuf_dc_equilibrium,
    refbuf_peak_refinement_window,
    simulate_refbuf_kickback,
    simulate_refbuf_zout,
)
from opamp_model.spectre_engine import (
    simulate_refbuf_zout_spectre,
    spectre_is_runnable,
)

_NGSPICE_AVAILABLE = (
    shutil.which("ngspice") is not None or shutil.which("ngspice-shared") is not None
)


def _write_metrics(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def _full_minimal_report(engine: str) -> dict:
    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    ac = simulate_ac(cfg)
    stb = simulate_ac(cfg)
    noise_res = simulate_noise(cfg, noise)
    psrr_res = simulate_psrr(cfg)
    return build_metrics_report(
        cfg,
        noise,
        engine=engine,
        ac_result=ac,
        stb_result=stb,
        noise_result=noise_res,
        psrr_result=psrr_res,
        slew_pos_measured=10.0e6,
        slew_neg_measured=-10.0e6,
    )


# --- P1-1: RefBuf Zout resonant peak local grid refinement across all 3 engines ---


def test_p1_1_refbuf_zout_peak_refinement_python_and_no_load() -> None:
    """Python refines the inductive Zout peak (~7.246 ohm @ ~561 kHz) and skips flat loads."""
    cfg = RefBufConfig()
    res = simulate_refbuf_zout(cfg)
    m = res["metrics"]
    assert m["zout_peak_ohm"] == pytest.approx(7.2457, rel=2.0e-3)
    assert m["zout_peak_freq_hz"] == pytest.approx(561.3e3, rel=5.0e-3)
    assert len(res["frequency_hz"]) > 150
    assert np.all(np.diff(res["frequency_hz"]) > 0.0)

    # Monotonic unloaded buffer has no interior peak -> no refinement window.
    unloaded = simulate_refbuf_zout(RefBufConfig(cload_f=0.0))
    assert refbuf_peak_refinement_window(unloaded["frequency_hz"], unloaded["zout_ohm"]) is None


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_1_refbuf_zout_peak_refinement_ngspice(tmp_path: Path) -> None:
    """ngspice refines natively around the resonant peak (~7.246 ohm @ 561 kHz)."""
    cfg = RefBufConfig()
    py = simulate_refbuf_zout(cfg)["metrics"]
    ng = simulate_refbuf_zout_ngspice(cfg, tmp_path / "ng")["metrics"]
    assert ng["zout_peak_ohm"] == pytest.approx(7.2457, rel=2.0e-3)
    assert ng["zout_peak_freq_hz"] == pytest.approx(561.3e3, rel=5.0e-3)
    assert ng["zout_peak_ohm"] == pytest.approx(py["zout_peak_ohm"], rel=2.0e-3)
    assert ng["zout_peak_freq_hz"] == pytest.approx(py["zout_peak_freq_hz"], rel=5.0e-3)


@pytest.mark.skipif(not spectre_is_runnable(), reason="Spectre binary or license unavailable")
def test_p1_1_refbuf_zout_peak_refinement_spectre(tmp_path: Path) -> None:
    """Spectre refines natively around the resonant peak with zero leftover ahdlSimDB."""
    cfg = RefBufConfig()
    py = simulate_refbuf_zout(cfg)["metrics"]
    sp = simulate_refbuf_zout_spectre(cfg, tmp_path / "sp")["metrics"]
    assert sp["zout_peak_ohm"] == pytest.approx(7.2457, rel=2.0e-3)
    assert sp["zout_peak_freq_hz"] == pytest.approx(561.3e3, rel=5.0e-3)
    assert sp["zout_peak_ohm"] == pytest.approx(py["zout_peak_ohm"], rel=2.0e-3)
    assert sp["zout_peak_freq_hz"] == pytest.approx(py["zout_peak_freq_hz"], rel=5.0e-3)
    assert list(tmp_path.rglob("*.ahdlSimDB")) == []


# --- P1-2: compare_engines requires all requested engines present and finite ---


def test_p1_2_compare_fails_when_requested_engine_missing(tmp_path: Path) -> None:
    """Dropping Spectre fails 3-engine comparison instead of silently passing."""
    for engine in ("python", "ngspice"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _full_minimal_report(engine),
        )
    result = compare_engines(tmp_path, engines=("python", "ngspice", "spectre"))
    assert not result.passed
    assert any("spectre" in msg for msg in result.failures)
    a0_row = next(r for r in result.rows if r.spec.key == "a0_db")
    assert a0_row.within_tolerance is False


def test_p1_2_compare_fails_when_engine_metric_missing_or_nonfinite(tmp_path: Path) -> None:
    """A null, NaN, or infinite value in any requested engine fails parity."""
    for bad_val in (None, float("nan"), float("inf")):
        sub = tmp_path / f"case_{bad_val}"
        for engine in ("python", "ngspice", "spectre"):
            rep = _full_minimal_report(engine)
            if engine == "spectre":
                rep["ac"]["gbw_hz"]["value"] = bad_val
            _write_metrics(sub / engine / "opamp_metrics.json", rep)
        result = compare_engines(sub, engines=("python", "ngspice", "spectre"))
        assert not result.passed
        gbw_row = next(r for r in result.rows if r.spec.key == "gbw_hz")
        assert gbw_row.within_tolerance is False
        assert any("GBW" in msg and "spectre" in msg for msg in result.failures)


def test_p1_2_compare_fails_when_reports_empty_or_all_missing(tmp_path: Path) -> None:
    """Empty engine metric files never vacuously pass."""
    for engine in ("python", "ngspice"):
        _write_metrics(tmp_path / engine / "opamp_metrics.json", {})
    result = compare_engines(tmp_path, engines=("python", "ngspice"))
    assert not result.passed
    assert result.failures


# --- P1-3: run_all_simulations.sh fails loudly and propagates exit codes ---


def test_p1_3_run_all_simulations_fails_loudly_and_clears_stale_outputs(tmp_path: Path) -> None:
    """run_all_simulations.sh propagates non-zero exit codes and does not reuse stale JSON."""
    script_path = package_root() / "scripts" / "run_all_simulations.sh"
    script_text = script_path.read_text(encoding="utf-8")
    assert "continuing batch" not in script_text
    assert "|| true" not in script_text

    # Seed stale ngspice metrics and shadow ngspice with a failing binary on PATH.
    out_root = tmp_path / "outputs"
    stale_ng = out_root / "ngspice" / "opamp_metrics.json"
    _write_metrics(stale_ng, _full_minimal_report("ngspice"))

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_ng = fake_bin / "ngspice"
    fake_ng.write_text("#!/usr/bin/env bash\necho 'simulated ngspice failure' >&2\nexit 42\n")
    fake_ng.chmod(fake_ng.stat().st_mode | stat.S_IEXEC)

    env = os.environ.copy()
    env["PATH"] = f"{fake_bin}:{env.get('PATH', '')}"
    completed = subprocess.run(
        ["bash", str(script_path), "--output-root", str(out_root), "--skip-missing", "--ideal"],
        cwd=package_root(),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode != 0
    assert "ERROR: ngspice:" in completed.stderr
    assert not stale_ng.exists()


# --- P1-4: ngspice RefBuf secondary pole unity-gain buffer isolation ---


def test_p1_4_ngspice_refbuf_fp2_inserts_unity_buffer() -> None:
    """_ngspice_refbuf_common_blocks buffers n_dom before R_fp2/C_fp2."""
    cfg = RefBufConfig(fp2_hz=15.0e6)
    text = render_ngspice_refbuf_zout_netlist(
        package_root() / "testbench" / "ngspice" / "refbuf_zout.cir",
        cfg,
    )
    assert "E_fp2buf n_p2_in 0 n_dom 0 1" in text
    assert "R_fp2 n_p2_in n_p2" in text
    assert "R_fp2 n_dom n_p2" not in text


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_4_ngspice_refbuf_fp2_matches_python_without_loading(tmp_path: Path) -> None:
    """With fp2=15 MHz, ngspice Zout peak matches Python (no 2x loading blow-up to 12.91 ohm)."""
    cfg = RefBufConfig(fp2_hz=15.0e6)
    py = simulate_refbuf_zout(cfg)["metrics"]
    ng = simulate_refbuf_zout_ngspice(cfg, tmp_path / "ng_fp2")["metrics"]
    assert ng["zout_peak_ohm"] == pytest.approx(py["zout_peak_ohm"], rel=5.0e-3)
    assert ng["zout_peak_freq_hz"] == pytest.approx(py["zout_peak_freq_hz"], rel=5.0e-3)
    assert ng["zout_peak_ohm"] < 9.0


# --- P1-5: RefBuf nonlinear DC equilibrium under current-limited load step ---


def test_p1_5_refbuf_nonlinear_dc_equilibrium_step_and_overload() -> None:
    """Current-limited 4.9/5 mA step uses exact nonlinear DC equilibrium (+32.94 uV vs linear)."""
    cfg = RefBufConfig(
        kick_mode="step",
        kick_step_a=4.9e-3,
        isc_a=5.0e-3,
        cload_f=1.0e-9,
        duration_s=50.0e-6,
        dt_s=50.0e-9,
    )
    v_eq_0 = refbuf_dc_equilibrium(cfg, i_load_a=0.0)
    v_eq_step = refbuf_dc_equilibrium(cfg, i_load_a=4.9e-3)
    assert v_eq_0 is not None and v_eq_step is not None

    linear_drop = cfg.kick_step_a * cfg.rout_ol_ohm / (1.0 + cfg.a0_linear)
    nonlinear_drop = v_eq_0 - v_eq_step
    assert (nonlinear_drop - linear_drop) * 1.0e6 == pytest.approx(32.936, abs=0.05)

    res = simulate_refbuf_kickback(cfg)
    km = res["metrics"]
    assert km["settled"] is True
    assert km["vout_target_v"] == pytest.approx(v_eq_step, abs=1.0e-9)
    assert abs(float(res["vout_v"][-1]) - km["vout_target_v"]) < 1.0e-6

    # Slew + ISC combined equilibrium satisfies exact nonlinear residual.
    sr_cfg = RefBufConfig(
        kick_mode="step",
        kick_step_a=4.0e-3,
        isc_a=5.0e-3,
        slew_vps=1.0e6,
    )
    v_sr = refbuf_dc_equilibrium(sr_cfg, i_load_a=4.0e-3)
    assert v_sr is not None
    gm = 2.0 * math.pi * sr_cfg.gbw_hz
    wp = gm / sr_cfg.a0_linear
    vsat = max(sr_cfg.slew_vps / gm, 1.0e-6)
    dv_out = sr_cfg.rout_ol_ohm * sr_cfg.isc_a * math.atanh(4.0e-3 / 5.0e-3)
    residual = (sr_cfg.slew_vps / wp) * math.tanh((sr_cfg.vref_v - v_sr) / vsat) - v_sr - dv_out
    assert abs(residual) < 1.0e-10

    # Overload (|I_step| >= I_sc) has no finite equilibrium and reports settled=False.
    over_cfg = RefBufConfig(kick_mode="step", kick_step_a=5.1e-3, isc_a=5.0e-3)
    assert refbuf_dc_equilibrium(over_cfg, i_load_a=5.1e-3) is None
    t = np.linspace(0.0, 1.0e-6, 100)
    v = np.full_like(t, 2.5)
    over_m = extract_refbuf_kickback_metrics(over_cfg, t, v)
    assert over_m["settled"] is False
    assert math.isnan(over_m["vout_target_v"])
    assert math.isnan(over_m["settling_time_s"])


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_5_refbuf_nonlinear_step_equilibrium_ngspice(tmp_path: Path) -> None:
    """ngspice current-limited load step settles to the exact nonlinear DC target."""
    cfg = RefBufConfig(
        kick_mode="step",
        kick_step_a=4.9e-3,
        isc_a=5.0e-3,
        cload_f=1.0e-9,
        duration_s=50.0e-6,
        dt_s=50.0e-9,
    )
    ng = simulate_refbuf_kickback_ngspice(cfg, tmp_path / "ng_isc")
    km = ng["metrics"]
    assert km["settled"] is True
    assert abs(float(ng["vout_v"][-1]) - km["vout_target_v"]) < 1.0e-6


# --- P1-6: ngspice inamp_noise.cir includes common-mode noise path ---


def test_p1_6_ngspice_inamp_noise_renders_noiseless_cm_path() -> None:
    """inamp_noise.cir wires common-mode averaging and noiseless CMRR filter into Stages 1 & 2."""
    cfg = InAmpConfig(rsource_ohm=200.0e3, cmrr_g1_db=60.0, cmrr_pole_hz=100.0)
    text = render_ngspice_inamp_noise_netlist(
        package_root() / "testbench" / "ngspice" / "inamp_noise.cir",
        cfg,
    )
    assert "E_cm1 n_cm_mid 0 inp 0 0.5" in text
    assert "E_cm2 n_cm_in n_cm_mid inn 0 0.5" in text
    assert "E_a1_cm n_inp_cm inp n_cmfilt 0 {cmrr_max_inv}" in text
    assert "E_s2_cm n_s2_c n_s2_d n_cmfilt 0 {cmrr_g1_inv}" in text
    assert "R_cmhf n_cm_in n_cmhf" in text and "noisy=0" in text


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_6_ngspice_inamp_noise_matches_python_with_cm_path(tmp_path: Path) -> None:
    """With Rs=200k, CMRR_G1=60 dB, pole=100 Hz, ngspice matches Python (~292 uV, not 251 uV)."""
    cfg = InAmpConfig(rsource_ohm=200.0e3, cmrr_g1_db=60.0, cmrr_pole_hz=100.0)
    py = simulate_inamp_noise(cfg)["metrics"]
    ng = simulate_inamp_noise_ngspice(cfg, tmp_path / "ng_cm_noise")["metrics"]
    assert py["integrated_noise_rms_v"] * 1.0e6 == pytest.approx(292.38, abs=1.0)
    assert ng["integrated_noise_rms_v"] == pytest.approx(
        py["integrated_noise_rms_v"], rel=5.0e-3
    )


# --- P1-7: InAmp CLI noise arguments wired cleanly ---


def test_p1_7_inamp_cli_wires_noise_parameters_and_ideal() -> None:
    """build_inamp_config wires CLI noise flags instead of hardcoding 9 nV/rtHz."""
    parser = argparse.ArgumentParser()
    add_inamp_args(parser)
    add_noise_args(
        parser,
        default_en_white_nv=9.0,
        default_en_flicker_1hz_nv=None,
        default_in_white_pa=0.1,
        default_in_flicker_1hz_pa=0.5,
    )

    # Defaults match InAmpConfig.
    default_cfg = build_inamp_config(parser.parse_args([]))
    assert default_cfg.en_in_white_v_per_sqrt_hz == pytest.approx(9.0e-9)
    assert default_cfg.en_in_flicker_1hz_v_per_sqrt_hz == pytest.approx(30.0e-9)
    assert default_cfg.en_out_white_v_per_sqrt_hz == pytest.approx(70.0e-9)
    assert default_cfg.en_out_flicker_1hz_v_per_sqrt_hz == pytest.approx(200.0e-9)
    assert default_cfg.in_white_a_per_sqrt_hz == pytest.approx(0.1e-12)
    assert default_cfg.in_flicker_1hz_a_per_sqrt_hz == pytest.approx(0.5e-12)

    # Custom CLI overrides take effect.
    custom = build_inamp_config(
        parser.parse_args(
            [
                "--en-white-nv-per-sqrt-hz",
                "25.0",
                "--en-flicker-1hz-nv-per-sqrt-hz",
                "120.0",
                "--en-flicker-ef",
                "1.2",
                "--en-out-white-nv-per-sqrt-hz",
                "40.0",
                "--en-out-flicker-1hz-nv-per-sqrt-hz",
                "90.0",
                "--en-out-flicker-ef",
                "1.1",
                "--in-white-pa-per-sqrt-hz",
                "1.5",
                "--in-flicker-1hz-pa-per-sqrt-hz",
                "3.0",
                "--in-flicker-ef",
                "1.3",
            ]
        )
    )
    assert custom.en_in_white_v_per_sqrt_hz == pytest.approx(25.0e-9)
    assert custom.en_in_flicker_1hz_v_per_sqrt_hz == pytest.approx(120.0e-9)
    assert custom.en_in_flicker_ef == pytest.approx(1.2)
    assert custom.en_out_white_v_per_sqrt_hz == pytest.approx(40.0e-9)
    assert custom.en_out_flicker_1hz_v_per_sqrt_hz == pytest.approx(90.0e-9)
    assert custom.en_out_flicker_ef == pytest.approx(1.1)
    assert custom.in_white_a_per_sqrt_hz == pytest.approx(1.5e-12)
    assert custom.in_flicker_1hz_a_per_sqrt_hz == pytest.approx(3.0e-12)
    assert custom.in_flicker_ef == pytest.approx(1.3)

    # Legacy --en-flicker-corner-hz derives 1 Hz flicker density from overridden white noise.
    corner_cfg = build_inamp_config(
        parser.parse_args(["--en-white-nv-per-sqrt-hz", "20.0", "--en-flicker-corner-hz", "100.0"])
    )
    assert corner_cfg.en_in_white_v_per_sqrt_hz == pytest.approx(20.0e-9)
    assert corner_cfg.en_in_flicker_1hz_v_per_sqrt_hz == pytest.approx(200.0e-9)

    # --ideal zeroes all noise sources.
    ideal_cfg = build_inamp_config(
        parser.parse_args(["--en-white-nv-per-sqrt-hz", "25.0", "--ideal"])
    )
    assert not ideal_cfg.noise_enabled


def test_p1_7_run_inamp_cli_end_to_end_honors_noise_flag(tmp_path: Path) -> None:
    """Running scripts/run_inamp.py with --en-white-nv-per-sqrt-hz 25 changes reported RTI noise."""
    out_def = tmp_path / "default"
    out_hi = tmp_path / "hi_noise"
    script = package_root() / "scripts" / "run_inamp.py"
    for out_dir, extra in ((out_def, []), (out_hi, ["--en-white-nv-per-sqrt-hz", "25.0"])):
        res = subprocess.run(
            [
                sys.executable,
                str(script),
                "--simulator",
                "python",
                "--gain-code",
                "7",
                "--output-dir",
                str(out_dir),
                *extra,
            ],
            cwd=package_root(),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, res.stderr

    m_def = json.loads((out_def / "opamp_metrics.json").read_text(encoding="utf-8"))
    m_hi = json.loads((out_hi / "opamp_metrics.json").read_text(encoding="utf-8"))
    rti_def = m_def["inamp"]["en_rti_1khz_v_per_sqrt_hz"]["value"]
    rti_hi = m_hi["inamp"]["en_rti_1khz_v_per_sqrt_hz"]["value"]
    assert 8.5e-9 < rti_def < 10.5e-9
    assert 24.0e-9 < rti_hi < 26.5e-9
