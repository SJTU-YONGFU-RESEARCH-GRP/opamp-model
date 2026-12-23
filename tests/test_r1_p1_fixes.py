"""Regression tests for R1 GPT review P1 fixes (items 1-8)."""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import numpy as np
import pytest

from opamp_model.cm_ps import simulate_cmrr
from opamp_model.config import BenchSweepConfig, GmConfig, OpampConfig, OpampNoiseConfig, TiaConfig
from opamp_model.gm import simulate_gm_ac, transconductance_transfer
from opamp_model.io import package_root
from opamp_model.model import simulate_ac, simulate_stb
from opamp_model.ngspice_engine import (
    render_ngspice_cm_netlist,
    render_ngspice_thd_netlist,
    render_ngspice_tia_netlist,
    simulate_ac_ngspice,
    simulate_gm_ac_ngspice,
    simulate_thd_ngspice,
    simulate_tia_ac_ngspice,
    try_cmrr_from_ngspice,
)
from opamp_model.spectre_engine import (
    render_spectre_ac_netlist,
    render_spectre_noise_netlist,
    render_spectre_psrr_netlist,
    render_spectre_slew_netlist,
    render_spectre_thd_netlist,
    simulate_ac_spectre,
    simulate_gm_ac_spectre,
    simulate_noise_spectre,
    simulate_stb_spectre,
    spectre_is_runnable,
)
from opamp_model.tia import simulate_tia_ac
from opamp_model.tran import compute_thd, simulate_sine_response

_NGSPICE_AVAILABLE = (
    shutil.which("ngspice") is not None or shutil.which("ngspice-shared") is not None
)


def _wrap_angle_diff_deg(a_deg: np.ndarray, b_deg: np.ndarray) -> np.ndarray:
    """Return shortest signed angular difference (a - b) in [-180, 180] deg."""
    return ((a_deg - b_deg + 180.0) % 360.0) - 180.0


# --- P1-1: ngspice THD cubic term without pow(|x|, 3) ---


def test_p1_1_ngspice_thd_uses_explicit_multiplication_not_pow() -> None:
    """thd_open_loop.cir uses explicit multiplication to preserve odd cubic sign."""
    cfg = OpampConfig(a0_db=80.0, nl_a2=0.0, nl_a3=1.0e7)
    text = render_ngspice_thd_netlist(
        package_root() / "testbench" / "ngspice" / "thd_open_loop.cir",
        cfg,
        amplitude_v=1.0e-3,
        freq_hz=1.0e3,
        cycles=10.0,
        dt_s=1.0e-6,
        wrdata_name="thd.raw",
    )
    assert "pow(" not in text
    assert "(V(inp)-V(inn))*(V(inp)-V(inn))*(V(inp)-V(inn))" in text


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_1_ngspice_thd_cubic_hd3_matches_python(tmp_path: Path) -> None:
    """Pure cubic nl_a3 produces exact HD3 (no |x|^3 even-harmonic distortion)."""
    cfg = OpampConfig(a0_db=80.0, nl_a2=0.0, nl_a3=1.0e7)
    py = simulate_sine_response(cfg, None, amplitude_v=1.0e-3, freq_hz=1.0e3, cycles=20.0, dt_s=1.0e-6)
    py_thd = compute_thd(py["time_s"], py["vout_v"], 1.0e3)
    _, ng_thd = simulate_thd_ngspice(
        cfg,
        tmp_path / "thd_a3",
        amplitude_v=1.0e-3,
        freq_hz=1.0e3,
        cycles=20.0,
        dt_s=1.0e-6,
    )
    assert ng_thd is not None
    assert ng_thd["thd_db"] == pytest.approx(py_thd["thd_db"], abs=0.1)
    assert ng_thd["hd3_db"] == pytest.approx(py_thd["hd3_db"], abs=0.1)
    assert ng_thd["hd2_db"] < -90.0


# --- P1-2: Spectre ENABLE_INTERNAL_ROUT + temp drift wiring & external ROUT/COUT guard ---


def test_p1_2_spectre_renderers_pass_internal_rout_and_temp_drift_and_strip_ext_load() -> None:
    """All Spectre renderers forward ENABLE_INTERNAL_ROUT/temp-drift and omit duplicate ROUT/COUT."""
    root = package_root()
    cfg = OpampConfig(
        a0_db=75.0,
        gbw_hz=8.0e6,
        rout_ohm=250.0,
        cout_f=10.0e-12,
        enable_internal_rout=True,
        enable_temp_drift=True,
        tnom_c=27.0,
        vos_v=10.0e-6,
        vos_tc_v_per_c=1.0e-6,
        sr_tc_per_c=-0.002,
        isc_a=40.0e-3,
        isc_tc_per_c=-0.003,
        cmrr_tc_db_per_c=-0.05,
        psrr_tc_db_per_c=-0.04,
    )
    ac_text = render_spectre_ac_netlist(root / "testbench/spectre/ac_open_loop.scs", cfg, repo_root=root)
    psrr_text = render_spectre_psrr_netlist(root / "testbench/spectre/psrr.scs", cfg, repo_root=root)
    noise_text = render_spectre_noise_netlist(
        root / "testbench/spectre/noise_open_loop.scs",
        cfg,
        OpampNoiseConfig(),
        repo_root=root,
    )
    slew_text = render_spectre_slew_netlist(
        root / "testbench/spectre/slew_follower.scs",
        cfg,
        step_v=0.5,
        duration_s=1.0e-6,
        dt_s=1.0e-9,
        repo_root=root,
    )
    thd_text = render_spectre_thd_netlist(
        root / "testbench/spectre/thd_open_loop.scs",
        cfg,
        amplitude_v=1.0e-3,
        freq_hz=1.0e3,
        cycles=5.0,
        dt_s=1.0e-6,
        repo_root=root,
    )
    for text in (ac_text, psrr_text, noise_text, slew_text, thd_text):
        assert "parameters enable_internal_rout=1" in text
        assert "parameters enable_temp_drift=1" in text
        assert "parameters tnom_c=27" in text
        assert "ENABLE_INTERNAL_ROUT=enable_internal_rout" in text
        assert "ENABLE_TEMP_DRIFT=enable_temp_drift" in text
        assert "ROUT (out 0) resistor" not in text
        assert "COUT (out 0) capacitor" not in text

    assert "parameters cmrr_tc_db_per_c=-0.05" in ac_text
    assert "parameters psrr_tc_db_per_c=-0.04" in psrr_text
    assert "parameters sr_tc_per_c=-0.002" in slew_text
    assert "SR_TC_PER_C=sr_tc_per_c" in slew_text
    assert "noise (out 0) noise" in noise_text
    assert "oprobe=ROUT" not in noise_text

    # When enable_internal_rout=False, external ROUT/COUT stay active.
    cfg_ext = OpampConfig(enable_internal_rout=False)
    ac_ext = render_spectre_ac_netlist(root / "testbench/spectre/ac_open_loop.scs", cfg_ext, repo_root=root)
    assert "parameters enable_internal_rout=0" in ac_ext
    assert "ROUT (out 0) resistor r=rout_ohm" in ac_ext
    assert "COUT (out 0) capacitor c=cout_f" in ac_ext


@pytest.mark.skipif(not spectre_is_runnable(), reason="Spectre not runnable")
def test_p1_2_spectre_internal_rout_no_6db_divider_or_double_cout(tmp_path: Path) -> None:
    """ENABLE_INTERNAL_ROUT=1 preserves DC A0 (no -6 dB shunt divider) and single ROUT*COUT pole."""
    pytest.importorskip("psf_parser")
    cfg = OpampConfig(
        a0_db=20.0,
        gbw_hz=100.0e9,
        rout_ohm=1.0e3,
        cout_f=159.154943e-12,  # f_p = 1.0 MHz
        enable_internal_rout=True,
        sweep=BenchSweepConfig(f_start_hz=1.0e3, f_stop_hz=100.0e6, points_per_decade=10),
    )
    sp = simulate_ac_spectre(cfg, tmp_path / "ac_int_rout")
    idx_1m = int(np.argmin(np.abs(sp["frequency_hz"] - 1.0e6)))
    assert sp["gain_db"][0] == pytest.approx(20.0, abs=0.05)
    assert sp["gain_db"][idx_1m] == pytest.approx(20.0 - 3.0103, abs=0.1)

    sp_n = simulate_noise_spectre(
        OpampConfig(a0_db=60.0, gbw_hz=1.0e6, enable_internal_rout=True),
        tmp_path / "noise_int_rout",
        OpampNoiseConfig(),
    )
    assert sp_n["metrics"]["integrated_noise_rms_v"] > 0.0


# --- P1-3: ngspice CMRR zero branch unity buffer isolation ---


def test_p1_3_ngspice_cmrr_pole_inserts_unity_buffer() -> None:
    """_ngspice_cmrr_pole_block isolates Rcm_z||Ccm_z from Rcm_hf||Ccm_hf via Ecm_zbuf."""
    cfg = OpampConfig(cmrr_db=90.0, cmrr_pole_hz=100.0)
    text = render_ngspice_cm_netlist(package_root() / "testbench/ngspice/ac_cm.cir", cfg)
    assert "Ecm_zbuf n_cmz 0 n_cmlpf 0 1" in text
    assert "Rcm_z n_cmz n_cmsum" in text
    assert "Ccm_z n_cmz n_cmsum" in text


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_3_ngspice_cmrr_pole_matches_python_at_100khz(tmp_path: Path) -> None:
    """ngspice CMRR with cmrr_pole_hz=100 Hz matches Python at 100 kHz (no +24 dB error)."""
    cfg = OpampConfig(
        a0_db=80.0,
        gbw_hz=10.0e6,
        cmrr_db=90.0,
        cmrr_pole_hz=100.0,
        sweep=BenchSweepConfig(f_start_hz=1.0, f_stop_hz=1.0e6, points_per_decade=10),
    )
    py_cmrr = simulate_cmrr(cfg)
    ng_ac = simulate_ac_ngspice(cfg, tmp_path)
    ng_cmrr = try_cmrr_from_ngspice(cfg, tmp_path, ng_ac)
    assert ng_cmrr is not None
    idx_100k = int(np.argmin(np.abs(ng_cmrr["frequency_hz"] - 100.0e3)))
    py_100k = float(np.interp(ng_cmrr["frequency_hz"][idx_100k], py_cmrr["frequency_hz"], py_cmrr["cmrr_db"]))
    assert ng_cmrr["cmrr_dc_db"] == pytest.approx(py_cmrr["cmrr_dc_db"], abs=0.1)
    assert ng_cmrr["cmrr_db"][idx_100k] == pytest.approx(py_100k, abs=0.2)


# --- P1-4: Spectre AC & STB symmetric differential AC drive ---


def test_p1_4_spectre_ac_and_stb_use_symmetric_diff_drive() -> None:
    """ac_open_loop.scs and stb_loop.scs drive inp/inn differentially (±0.5) with zero CM AC."""
    root = package_root()
    cfg = OpampConfig(loop_beta=0.5)
    ac_text = render_spectre_ac_netlist(root / "testbench/spectre/ac_open_loop.scs", cfg, repo_root=root)
    stb_text = render_spectre_ac_netlist(root / "testbench/spectre/stb_loop.scs", cfg, repo_root=root)
    assert "VACP (inp 0) vsource dc=0.9 type=dc mag=0.5 phase=0" in ac_text
    assert "VACN (inn 0) vsource dc=0.9 type=dc mag=0.5 phase=180" in ac_text
    assert "VACP (inp 0) vsource dc=0.9 type=dc mag=0.5*loop_beta phase=0" in stb_text
    assert "VACN (inn 0) vsource dc=0.9 type=dc mag=0.5*loop_beta phase=180" in stb_text


@pytest.mark.skipif(not spectre_is_runnable(), reason="Spectre not runnable")
def test_p1_4_spectre_ac_and_stb_no_cm_phase_bias_with_cmrr_pole(tmp_path: Path) -> None:
    """Symmetric AC drive eliminates CM phase bias even when CMRR rolls off early."""
    pytest.importorskip("psf_parser")
    cfg = OpampConfig(
        a0_db=80.0,
        gbw_hz=10.0e6,
        cmrr_db=90.0,
        cmrr_pole_hz=100.0,
        loop_beta=0.5,
    )
    py_ac = simulate_ac(cfg)
    sp_ac = simulate_ac_spectre(cfg, tmp_path / "ac")
    ph_err_ac = np.abs(_wrap_angle_diff_deg(sp_ac["phase_deg"], py_ac["phase_deg"]))
    assert float(np.max(ph_err_ac)) < 0.1
    assert sp_ac["metrics"]["a0_db"] == pytest.approx(py_ac["metrics"]["a0_db"], abs=1.0e-4)

    py_stb = simulate_stb(cfg)
    sp_stb = simulate_stb_spectre(cfg, tmp_path / "stb")
    ph_err_stb = np.abs(_wrap_angle_diff_deg(sp_stb["phase_deg"], py_stb["phase_deg"]))
    assert float(np.max(ph_err_stb)) < 0.1


# --- P1-5 & P1-7: ngspice TIA ground-referenced IIN polarity & FP2/FP3/FZ cascade ---


def test_p1_5_and_p1_7_render_ngspice_tia_polarity_and_multipole() -> None:
    """run_tia_ac.cir injects IIN from ground into iin and cascades FP2/FP3/FZ stages."""
    cfg = OpampConfig(a0_db=80.0, gbw_hz=10.0e6, fp2_hz=20.0e6, fp3_hz=60.0e6, fz_hz=40.0e6)
    tia = TiaConfig(rf_ohm=100.0e3, cf_f=100.0e-15)
    text = render_ngspice_tia_netlist(package_root() / "testbench/ngspice/run_tia_ac.cir", cfg, tia)
    assert "IIN 0 iin DC 0 AC 1" in text
    assert "IIN iin 0" not in text
    assert "Elpbuf n2 0 n2_rc 0 1" in text
    assert "Rfp2 n2 n3" in text
    assert "Efz_buf n_fzin 0 n3 0 1" in text
    assert "Hfz n4 0 Vfz_sense" in text
    assert "Rfp3 n4 n5" in text
    assert "Eout out 0 n5 0 1" in text


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_5_and_p1_7_ngspice_tia_phase_and_multipole_match_python(tmp_path: Path) -> None:
    """ngspice TIA matches Python magnitude and inverting phase (+180 deg at DC) with FP2/FP3/FZ."""
    cfg = OpampConfig(
        a0_db=80.0,
        gbw_hz=10.0e6,
        fp2_hz=15.0e6,
        fp3_hz=50.0e6,
        fz_hz=30.0e6,
    )
    tia = TiaConfig(rf_ohm=100.0e3, cf_f=100.0e-15)
    py = simulate_tia_ac(cfg, tia)
    ng = simulate_tia_ac_ngspice(cfg, tia, tmp_path / "tia")
    # DC phase must be ~+180 deg (inverting), not 0 deg
    assert abs(_wrap_angle_diff_deg(ng["zt_phase_deg"][:1], py["zt_phase_deg"][:1])[0]) < 0.2
    ph_err = np.abs(_wrap_angle_diff_deg(ng["zt_phase_deg"], py["zt_phase_deg"]))
    assert float(np.max(ph_err)) < 1.0
    np.testing.assert_allclose(ng["zt_db"], py["zt_db"], atol=0.1)


# --- P1-6: Gm sink-current polarity across Python / ngspice / Spectre ---


def test_p1_6_python_gm_uses_sink_polarity() -> None:
    """Python transconductance_transfer returns -gm * Z_out(s) (inverting sink polarity)."""
    cfg = GmConfig(gm_s=1.0e-3, rout_ohm=1.0e6, cout_f=500.0e-15)
    h = transconductance_transfer(cfg, np.array([1.0]))
    assert np.real(h[0]) < 0.0
    assert abs(h[0]) == pytest.approx(cfg.gm_s * cfg.rout_ohm, rel=1.0e-4)
    res = simulate_gm_ac(cfg)
    assert res["phase_deg"][0] == pytest.approx(180.0, abs=0.05)


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_p1_6_gm_phase_parity_python_ngspice_spectre(tmp_path: Path) -> None:
    """Python, ngspice, and Spectre Gm phases align without 180 deg inversion."""
    cfg = GmConfig(gm_s=1.0e-3, rout_ohm=1.0e6, cout_f=500.0e-15)
    py = simulate_gm_ac(cfg)
    ng = simulate_gm_ac_ngspice(cfg, tmp_path / "gm_ng")
    assert float(np.max(np.abs(_wrap_angle_diff_deg(ng["phase_deg"], py["phase_deg"])))) < 0.5
    if spectre_is_runnable():
        pytest.importorskip("psf_parser")
        sp = simulate_gm_ac_spectre(cfg, tmp_path / "gm_sp")
        assert float(np.max(np.abs(_wrap_angle_diff_deg(sp["phase_deg"], py["phase_deg"])))) < 0.5


# --- P1-8: adapters/opamp.py full exported instance parameter parity ---


def test_p1_8_opamp_adapter_verifies_full_exported_instance_block() -> None:
    """adapters/opamp.py exports COUT_F and reuses the exact exported instance_block in every bench."""
    adapter_path = (
        package_root().parents[1]
        / ".agents"
        / "skills"
        / "research-calibrate-model"
        / "scripts"
        / "adapters"
        / "opamp.py"
    )
    if not adapter_path.is_file():
        pytest.skip("parent repo adapters/opamp.py not present")
    text = adapter_path.read_text(encoding="utf-8")
    assert '"COUT_F": 0.0' in text
    assert "exported_instance_params" in text
    # Every Spectre verification bench must instantiate {instance_block}
    assert text.count("{instance_block}") >= 14  # 1 export + 13 verification benches
    # No hand-stripped inline overrides on configurable_opamp verification benches
    assert "configurable_opamp A0_DB=40" not in text
    assert "configurable_opamp A0_DB=100" not in text
    assert "CMRR_DB=200" not in text
