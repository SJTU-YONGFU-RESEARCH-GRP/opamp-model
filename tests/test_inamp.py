"""Unit and 3-engine parity tests for the 3-Opamp InAmp / PGA variant (v0.5.0)."""

from __future__ import annotations

import argparse
import math
import shutil
from pathlib import Path

import pytest

from opamp_model.cli_helpers import add_inamp_args, build_inamp_config
from opamp_model.config import INAMP_GAIN_CODE_TABLE, InAmpConfig
from opamp_model.inamp import (
    plot_inamp_bode,
    plot_inamp_cmrr,
    plot_inamp_noise,
    plot_inamp_switch,
    simulate_inamp,
    simulate_inamp_ac,
    simulate_inamp_cmrr,
    simulate_inamp_cmrr_vs_gain,
    simulate_inamp_gain_switch,
    simulate_inamp_noise,
    write_inamp_ac_csv,
    write_inamp_cmrr_csv,
    write_inamp_noise_csv,
    write_inamp_report,
    write_inamp_switch_csv,
)
from opamp_model.io import package_root
from opamp_model.ngspice_engine import (
    render_ngspice_inamp_ac_netlist,
    render_ngspice_inamp_noise_netlist,
    render_ngspice_inamp_switch_netlist,
    simulate_inamp_ac_ngspice,
    simulate_inamp_cmrr_ngspice,
    simulate_inamp_ngspice,
)
from opamp_model.spectre_engine import (
    render_spectre_inamp_ac_netlist,
    render_spectre_inamp_noise_netlist,
    render_spectre_inamp_switch_netlist,
    simulate_inamp_ac_spectre,
    simulate_inamp_cmrr_spectre,
    simulate_inamp_spectre,
    spectre_is_runnable,
)

_NGSPICE_AVAILABLE = (
    shutil.which("ngspice") is not None or shutil.which("ngspice-shared") is not None
)


def test_inamp_gain_equation_gain_code_error_and_temp_drift() -> None:
    """Verify AD620 G = 1 + 2*RF/RG, PGA GAIN_CODE, gain error, temp drift, and BW scaling."""
    # External RG: G = 1, 10, 100, 1000
    for target_g in (1.0, 10.0, 100.0, 1000.0):
        rg = math.inf if target_g == 1.0 else (2.0 * 24.7e3 / (target_g - 1.0))
        cfg = InAmpConfig(rg_ohm=rg)
        assert cfg.ideal_gain == pytest.approx(target_g, rel=1.0e-9)
        ac = simulate_inamp_ac(cfg)["metrics"]
        assert ac["gain_dc_v_per_v"] == pytest.approx(target_g, rel=2.0e-2)

    # Programmable GAIN_CODE 1..8
    for code, expected_g in INAMP_GAIN_CODE_TABLE.items():
        cfg = InAmpConfig(gain_code=code)
        assert cfg.ideal_gain == pytest.approx(expected_g)

    # Gain error & temperature drift
    err_cfg = InAmpConfig(
        gain_err_pct=0.5,
        gain_tc_ppm_per_c=-100.0,
        enable_temp_drift=True,
        tnom_c=25.0,
        temp_c=75.0,  # +50 C -> -5000 ppm = -0.5% cancels +0.5%!
    )
    assert err_cfg.gain_error_fraction == pytest.approx(0.0, abs=1.0e-9)

    hot_cfg = InAmpConfig(
        gain_err_pct=1.0,
        gain_tc_ppm_per_c=200.0,
        enable_temp_drift=True,
        tnom_c=25.0,
        temp_c=125.0,  # +100 C -> +2.0% -> total +3.0%
    )
    hot_ac = simulate_inamp_ac(hot_cfg)["metrics"]
    assert hot_ac["gain_dc_v_per_v"] == pytest.approx(10.0 * 1.03, rel=2.0e-3)

    # Bandwidth inversely scales with gain (G=100 has ~10x smaller BW than G=10).
    bw_g10 = simulate_inamp_ac(InAmpConfig(gain_code=4))["metrics"]["bandwidth_hz"]
    bw_g100 = simulate_inamp_ac(InAmpConfig(gain_code=7))["metrics"]["bandwidth_hz"]
    assert bw_g10 > 5.0 * bw_g100


def test_inamp_cmrr_gain_scaling_ceiling_pole_and_impedance_mismatch() -> None:
    """CMRR scales +20 dB/dec with gain, rolls off above corner pole, and degrades on mismatch."""
    cfg = InAmpConfig(cmrr_g1_db=80.0, cmrr_pole_hz=1.0e3)
    multi = simulate_inamp_cmrr_vs_gain(cfg, gains=(1.0, 10.0, 100.0))
    assert multi[1.0]["metrics"]["cmrr_dc_db"] == pytest.approx(80.0, abs=0.1)
    assert multi[10.0]["metrics"]["cmrr_dc_db"] == pytest.approx(100.0, abs=0.1)
    assert multi[100.0]["metrics"]["cmrr_dc_db"] == pytest.approx(120.0, abs=0.1)
    # 100x above corner pole -> ~40 dB roll-off.
    assert multi[10.0]["metrics"]["cmrr_hf_db"] == pytest.approx(60.0, abs=0.5)

    # Optional input-stage CMRR ceiling caps high-gain CMRR.
    capped = simulate_inamp_cmrr(
        InAmpConfig(gain_code=8, cmrr_g1_db=80.0, cmrr_max_db=120.0)
    )["metrics"]
    assert capped["cmrr_dc_db"] == pytest.approx(119.2, abs=1.0)

    # Common-mode input impedance mismatch with source resistance degrades HF CMRR.
    matched = simulate_inamp_cmrr(
        InAmpConfig(rsource_ohm=20.0e3, rcm_mismatch_pct=0.0, ccm_mismatch_pct=0.0)
    )["metrics"]
    mismatched = simulate_inamp_cmrr(
        InAmpConfig(rsource_ohm=20.0e3, rcm_mismatch_pct=20.0, ccm_mismatch_pct=20.0)
    )["metrics"]
    assert mismatched["cmrr_hf_db"] < matched["cmrr_hf_db"] - 5.0


def test_inamp_dual_stage_voltage_and_current_noise() -> None:
    """Output-stage noise dominates at G=1; input-stage dominates at G=100; i_n rises with Rs."""
    n_g1 = simulate_inamp_noise(InAmpConfig(gain_code=1))["metrics"]
    n_g100 = simulate_inamp_noise(InAmpConfig(gain_code=7))["metrics"]
    # At G=1: sqrt(9^2 + 70^2) ~ 70.6 nV/sqrt(Hz) + slight flicker
    assert n_g1["en_rti_1khz_v_per_sqrt_hz"] > 65.0e-9
    # At G=100: ~9 nV/sqrt(Hz)
    assert 8.5e-9 < n_g100["en_rti_1khz_v_per_sqrt_hz"] < 11.0e-9

    # Non-zero source impedance activates input current noise.
    n_rs0 = simulate_inamp_noise(InAmpConfig(gain_code=7, rsource_ohm=0.0))["metrics"]
    n_rs_hi = simulate_inamp_noise(InAmpConfig(gain_code=7, rsource_ohm=200.0e3))["metrics"]
    assert n_rs_hi["en_rti_1khz_v_per_sqrt_hz"] > n_rs0["en_rti_1khz_v_per_sqrt_hz"] * 2.0


def test_inamp_gain_switch_up_and_down() -> None:
    """PGA gain-switch transient settles cleanly for both gain-up and gain-down steps."""
    up = simulate_inamp_gain_switch(InAmpConfig(g_switch_init=10.0, g_switch_final=100.0))
    assert up["metrics"]["settled"] is True
    assert up["metrics"]["vout_init_v"] == pytest.approx(0.1, rel=1.0e-3)
    assert up["metrics"]["vout_final_v"] == pytest.approx(1.0, rel=2.0e-3)
    assert 5.0e-6 < up["metrics"]["settling_time_s"] < 19.0e-6

    down = simulate_inamp_gain_switch(
        InAmpConfig(g_switch_init=100.0, g_switch_final=10.0, switch_duration_s=10.0e-6)
    )
    assert down["metrics"]["settled"] is True
    assert down["metrics"]["vout_init_v"] == pytest.approx(1.0, rel=2.0e-3)
    assert down["metrics"]["vout_final_v"] == pytest.approx(0.1, rel=1.0e-3)
    assert down["metrics"]["settling_time_s"] < up["metrics"]["settling_time_s"]


def test_inamp_cli_rendering_and_artifacts(tmp_path: Path) -> None:
    """CLI args, SPICE/Spectre rendering, SVGs, CSVs, and Markdown report work cleanly."""
    parser = argparse.ArgumentParser()
    add_inamp_args(parser)
    args = parser.parse_args(
        ["--gain-code", "7", "--gain-err-pct", "0.2", "--cmrr-g1-db", "85", "--temp-c", "75"]
    )
    cfg = build_inamp_config(args)
    assert cfg.ideal_gain == pytest.approx(100.0)
    assert cfg.gain_err_pct == pytest.approx(0.2)
    assert cfg.temp_c == pytest.approx(75.0)

    root = package_root()
    assert "RG" in render_ngspice_inamp_ac_netlist(root / "testbench/ngspice/inamp_ac.cir", cfg)
    assert "RN_IN" in render_ngspice_inamp_noise_netlist(
        root / "testbench/ngspice/inamp_noise.cir", cfg
    )
    assert "B_rg" in render_ngspice_inamp_switch_netlist(
        root / "testbench/ngspice/inamp_gain_switch.cir", cfg
    )
    sp_ac = render_spectre_inamp_ac_netlist(root / "testbench/spectre/inamp_ac.scs", cfg)
    sp_noi = render_spectre_inamp_noise_netlist(root / "testbench/spectre/inamp_noise.scs", cfg)
    sp_sw = render_spectre_inamp_switch_netlist(
        root / "testbench/spectre/inamp_gain_switch.scs", cfg
    )
    assert "GAIN_CODE" in sp_ac and "parameters gain_code=7" in sp_ac
    assert "configurable_inamp.va" in sp_noi and "B_rg" in sp_sw

    res = simulate_inamp(InAmpConfig())
    write_inamp_ac_csv(tmp_path / "inamp_ac_bode.csv", res["ac"])
    write_inamp_cmrr_csv(tmp_path / "inamp_cmrr.csv", res["cmrr"])
    write_inamp_noise_csv(tmp_path / "inamp_noise.csv", res["noise"])
    write_inamp_switch_csv(tmp_path / "inamp_gain_switch.csv", res["gain_switch"])
    b_svg = plot_inamp_bode(res["ac"], tmp_path / "inamp_ac_bode.svg")
    c_svg = plot_inamp_cmrr(InAmpConfig(), res["cmrr"], tmp_path / "inamp_cmrr.svg")
    n_svg = plot_inamp_noise(InAmpConfig(), res["noise"], tmp_path / "inamp_noise.svg")
    s_svg = plot_inamp_switch(InAmpConfig(), res["gain_switch"], tmp_path / "inamp_gain_switch.svg")
    md = write_inamp_report(
        tmp_path,
        engine="python",
        cfg=InAmpConfig(),
        result=res,
        bode_svg=b_svg,
        cmrr_svg=c_svg,
        noise_svg=n_svg,
        switch_svg=s_svg,
    )
    assert all(p.is_file() for p in (b_svg, c_svg, n_svg, s_svg, md))


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not installed")
def test_inamp_ngspice_parity_and_mismatch(tmp_path: Path) -> None:
    """Zero-replay Python vs ngspice parity across AC, CMRR, noise, gain-switch, and mismatch."""
    cfg = InAmpConfig()
    py = simulate_inamp(cfg)
    ng = simulate_inamp_ngspice(cfg, tmp_path / "ngspice")

    assert ng["ac"]["metrics"]["gain_dc_db"] == pytest.approx(
        py["ac"]["metrics"]["gain_dc_db"], abs=0.05
    )
    assert ng["ac"]["metrics"]["bandwidth_hz"] == pytest.approx(
        py["ac"]["metrics"]["bandwidth_hz"], rel=1.0e-2
    )
    assert ng["cmrr"]["metrics"]["cmrr_dc_db"] == pytest.approx(
        py["cmrr"]["metrics"]["cmrr_dc_db"], abs=0.1
    )
    assert ng["cmrr"]["metrics"]["cmrr_hf_db"] == pytest.approx(
        py["cmrr"]["metrics"]["cmrr_hf_db"], abs=0.2
    )
    assert ng["noise"]["metrics"]["en_rti_1khz_v_per_sqrt_hz"] == pytest.approx(
        py["noise"]["metrics"]["en_rti_1khz_v_per_sqrt_hz"], rel=1.0e-2
    )
    assert ng["noise"]["metrics"]["integrated_noise_rms_v"] == pytest.approx(
        py["noise"]["metrics"]["integrated_noise_rms_v"], rel=1.0e-2
    )
    assert ng["gain_switch"]["metrics"]["settling_time_s"] == pytest.approx(
        py["gain_switch"]["metrics"]["settling_time_s"], rel=2.0e-2
    )

    # Verify input impedance mismatch parity in ngspice.
    mis_cfg = InAmpConfig(rsource_ohm=10.0e3, rcm_mismatch_pct=20.0, ccm_mismatch_pct=20.0)
    py_mis = simulate_inamp_cmrr(mis_cfg)["metrics"]
    ng_mis = simulate_inamp_cmrr_ngspice(mis_cfg, tmp_path / "ng_mis")["metrics"]
    assert ng_mis["cmrr_hf_db"] == pytest.approx(py_mis["cmrr_hf_db"], abs=0.5)

    # Verify GAIN_CODE=7 (G=100) + temp drift in ngspice.
    hot_cfg = InAmpConfig(
        gain_code=7,
        gain_err_pct=0.5,
        gain_tc_ppm_per_c=100.0,
        enable_temp_drift=True,
        temp_c=85.0,
    )
    py_hot = simulate_inamp_ac(hot_cfg)["metrics"]
    ng_hot = simulate_inamp_ac_ngspice(hot_cfg, tmp_path / "ng_hot")["metrics"]
    assert ng_hot["gain_dc_db"] == pytest.approx(py_hot["gain_dc_db"], abs=0.05)


@pytest.mark.skipif(not spectre_is_runnable(), reason="Spectre binary or license unavailable")
def test_inamp_spectre_va_parity_and_mismatch(tmp_path: Path) -> None:
    """Zero-replay Python vs Spectre configurable_inamp.va parity."""
    cfg = InAmpConfig()
    py = simulate_inamp(cfg)
    sp = simulate_inamp_spectre(cfg, tmp_path / "spectre")

    assert sp["ac"]["metrics"]["gain_dc_db"] == pytest.approx(
        py["ac"]["metrics"]["gain_dc_db"], abs=0.05
    )
    assert sp["ac"]["metrics"]["bandwidth_hz"] == pytest.approx(
        py["ac"]["metrics"]["bandwidth_hz"], rel=1.0e-2
    )
    assert sp["cmrr"]["metrics"]["cmrr_dc_db"] == pytest.approx(
        py["cmrr"]["metrics"]["cmrr_dc_db"], abs=0.1
    )
    assert sp["cmrr"]["metrics"]["cmrr_hf_db"] == pytest.approx(
        py["cmrr"]["metrics"]["cmrr_hf_db"], abs=0.2
    )
    assert sp["noise"]["metrics"]["en_rti_1khz_v_per_sqrt_hz"] == pytest.approx(
        py["noise"]["metrics"]["en_rti_1khz_v_per_sqrt_hz"], rel=1.0e-2
    )
    assert sp["noise"]["metrics"]["integrated_noise_rms_v"] == pytest.approx(
        py["noise"]["metrics"]["integrated_noise_rms_v"], rel=1.0e-2
    )
    assert sp["gain_switch"]["metrics"]["settling_time_s"] == pytest.approx(
        py["gain_switch"]["metrics"]["settling_time_s"], rel=2.0e-2
    )

    # Verify programmable GAIN_CODE=7 + live Spectre temperature drift (85 C).
    hot_cfg = InAmpConfig(
        gain_code=7,
        gain_err_pct=0.5,
        gain_tc_ppm_per_c=100.0,
        enable_temp_drift=True,
        temp_c=85.0,
    )
    py_hot = simulate_inamp_ac(hot_cfg)["metrics"]
    sp_hot = simulate_inamp_ac_spectre(hot_cfg, tmp_path / "sp_hot")["metrics"]
    assert sp_hot["gain_dc_db"] == pytest.approx(py_hot["gain_dc_db"], abs=0.05)

    # Verify input impedance mismatch CMRR degradation in Spectre.
    mis_cfg = InAmpConfig(rsource_ohm=10.0e3, rcm_mismatch_pct=20.0, ccm_mismatch_pct=20.0)
    py_mis = simulate_inamp_cmrr(mis_cfg)["metrics"]
    sp_mis = simulate_inamp_cmrr_spectre(mis_cfg, tmp_path / "sp_mis")["metrics"]
    assert sp_mis["cmrr_hf_db"] == pytest.approx(py_mis["cmrr_hf_db"], abs=0.5)
    assert list(tmp_path.rglob("*.ahdlSimDB")) == []
