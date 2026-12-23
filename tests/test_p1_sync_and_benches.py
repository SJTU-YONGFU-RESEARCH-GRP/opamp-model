"""P1 regression tests: 43-param sync, Spectre VA benches, ngspice native noise, STB, PSF units, report & compare."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest

from opamp_model.cli_helpers import (
    add_noise_args,
    add_opamp_args,
    build_noise_config,
    build_opamp_config,
)
from opamp_model.cm_ps import (
    common_mode_transfer,
    psrr_db_from_transfer,
    psrr_minus_transfer,
    simulate_cmrr,
    simulate_psrr_minus,
)
from opamp_model.compare import compare_engines
from opamp_model.config import BenchSweepConfig, GmConfig, OpampConfig, OpampNoiseConfig, TiaConfig
from opamp_model.core import open_loop_transfer
from opamp_model.gm import simulate_gm_ac
from opamp_model.impedance import zic, zin_diff
from opamp_model.io import package_root
from opamp_model.metrics import (
    build_metrics_report,
    build_noise_entries,
    merge_ac_comp_entries,
    write_metrics_json,
)
from opamp_model.model import simulate_ac, simulate_noise, simulate_stb
from opamp_model.ngspice_engine import (
    render_ngspice_ac_netlist,
    render_ngspice_cm_netlist,
    simulate_noise_ngspice,
    simulate_slew_ngspice,
    simulate_stb_ngspice,
)
from opamp_model.noise import flicker_current_density, in_flicker_corner_frequency
from opamp_model.report import write_engine_report
from opamp_model.spectre_engine import (
    find_spectre_executable,
    nl_to_va_thd_coeffs,
    render_spectre_ac_netlist,
    simulate_noise_spectre,
    simulate_slew_spectre,
    simulate_stb_spectre,
    simulate_tia_ac_spectre,
    spectre_is_runnable,
)
from opamp_model.spectre_psf import _noise_trace_is_squared_psd, read_spectre_ac_from_netlists
from opamp_model.tia import simulate_tia_ac

_NGSPICE_AVAILABLE = (
    shutil.which("ngspice") is not None or shutil.which("ngspice-shared") is not None
)


# --- P1-1: Full 43-param sync & single source of truth ---


def test_opamp_config_exposes_all_va_enhanced_params() -> None:
    """OpampConfig & OpampNoiseConfig carry all enhanced Verilog-A parameters."""
    cfg = OpampConfig(
        fp2_hz=20e6,
        fp3_hz=80e6,
        fz_hz=40e6,
        cmrr_pole_hz=500.0,
        psrr_minus_db=78.0,
        psrr_minus_pole_hz=200.0,
        rcm_ohm=1e9,
        ccm_f=3e-12,
        vos_v=20e-6,
        ib_a=2.5e-9,
        ios_a=1.0e-9,
        iq_a=3.7e-3,
        isc_a=45e-3,
        enable_internal_rout=True,
        voh_drop_v=1.5,
        vol_drop_v=1.5,
        enable_temp_drift=True,
        tnom_c=25.0,
        vos_tc_v_per_c=0.5e-6,
        sr_tc_per_c=-0.002,
        isc_tc_per_c=-0.003,
        cmrr_tc_db_per_c=-0.01,
        psrr_tc_db_per_c=-0.01,
    )
    assert cfg.fp3_hz == 80e6
    assert cfg.cmrr_pole_hz == 500.0
    assert cfg.psrr_minus_linear == pytest.approx(10.0 ** (78.0 / 20.0))
    assert cfg.enable_internal_rout is True
    assert cfg.enable_temp_drift is True

    noise = OpampNoiseConfig(
        in_white_a_per_sqrt_hz=1e-12,
        in_flicker_1hz_a_per_sqrt_hz=10e-12,
        en_flicker_ef=1.0,
        in_flicker_ef=2.0,
    )
    assert noise.in_flicker_ef == 2.0
    # With in_flicker_ef=2.0, current flicker density scales as 1/f (not 1/sqrt(f)).
    vals = flicker_current_density(np.array([1.0, 10.0]), noise)
    assert vals[0] == pytest.approx(10e-12)
    assert vals[1] == pytest.approx(1e-12)
    assert in_flicker_corner_frequency(noise) == pytest.approx(10.0)


def test_core_fp3_and_cmrr_pole_and_psrr_minus_and_zic() -> None:
    """Core/CM/PSRR-/ZIC equations match VA multi-pole & proper-zero math."""
    cfg = OpampConfig(
        a0_db=80.0,
        gbw_hz=10e6,
        fp2_hz=20e6,
        fp3_hz=50e6,
        cmrr_db=90.0,
        cmrr_pole_hz=1e3,
        psrr_minus_db=75.0,
        psrr_minus_pole_hz=200.0,
        rcm_ohm=1e6,
        ccm_f=5e-12,
    )
    f = np.array([1.0, 50e6])
    h_2p = open_loop_transfer(OpampConfig(a0_db=80.0, gbw_hz=10e6, fp2_hz=20e6), f)
    h_3p = open_loop_transfer(cfg, f)
    # At f = fp3_hz, 3rd pole attenuates magnitude by 1/sqrt(2) (-3.01 dB).
    assert abs(h_3p[1]) / abs(h_2p[1]) == pytest.approx(1.0 / math.sqrt(2.0), rel=1e-6)

    cm = simulate_cmrr(cfg)
    assert cm["cmrr_dc_db"] == pytest.approx(90.0, abs=0.05)
    # At 100x cmrr_pole_hz (100 kHz), CMRR rolls off by ~40 dB.
    f_cm = np.array([1.0, 100e3])
    acm = common_mode_transfer(cfg, f_cm)
    aol = open_loop_transfer(cfg, f_cm)
    cmrr_db = 20.0 * np.log10(np.abs(aol / acm))
    assert cmrr_db[1] == pytest.approx(90.0 - 40.0, abs=0.2)

    psm = simulate_psrr_minus(cfg)
    assert psm["psrr_dc_db"] == pytest.approx(75.0, abs=0.05)
    psm_hf = psrr_db_from_transfer(psrr_minus_transfer(cfg, np.array([20e3])))[0]
    assert psm_hf == pytest.approx(75.0 - 40.0, abs=0.2)

    z_ic = zic(cfg, np.array([1.0, 1.0 / (2.0 * math.pi * 1e6 * 5e-12)]))
    assert abs(z_ic[0]) == pytest.approx(1e6, rel=1e-3)
    assert abs(z_ic[1]) == pytest.approx(1e6 / math.sqrt(2.0), rel=1e-3)
    assert np.isinf(abs(zic(OpampConfig(), np.array([1e3]))[0]))


def test_cli_helpers_round_trip_enhanced_args() -> None:
    """CLI parser exposes and populates all P1 enhanced config/noise parameters."""
    parser = argparse.ArgumentParser()
    add_opamp_args(parser)
    add_noise_args(parser)
    args = parser.parse_args(
        [
            "--fp2-hz", "25e6",
            "--fp3-hz", "90e6",
            "--fz-hz", "40e6",
            "--cmrr-pole-hz", "1000",
            "--psrr-minus-db", "74",
            "--psrr-minus-pole-hz", "300",
            "--cin-f", "4e-12",
            "--cout-f", "5e-12",
            "--rcm-ohm", "2e9",
            "--ccm-f", "2e-12",
            "--vos-v", "1e-5",
            "--ib-a", "3e-9",
            "--ios-a", "1e-9",
            "--iq-a", "2e-3",
            "--isc-a", "30e-3",
            "--enable-internal-rout",
            "--voh-drop-v", "1.2",
            "--vol-drop-v", "1.3",
            "--enable-temp-drift",
            "--tnom-c", "27",
            "--vos-tc-v-per-c", "1e-6",
            "--sr-tc-per-c", "-0.001",
            "--isc-tc-per-c", "-0.002",
            "--cmrr-tc-db-per-c", "-0.02",
            "--psrr-tc-db-per-c", "-0.03",
            "--in-white-pa-per-sqrt-hz", "0.5",
            "--in-flicker-1hz-pa-per-sqrt-hz", "2.0",
            "--in-flicker-ef", "1.4",
        ]
    )
    cfg = build_opamp_config(args)
    noise = build_noise_config(args)
    assert cfg.fp2_hz == 25e6
    assert cfg.fp3_hz == 90e6
    assert cfg.fz_hz == 40e6
    assert cfg.cmrr_pole_hz == 1000.0
    assert cfg.psrr_minus_db == 74.0
    assert cfg.rcm_ohm == 2e9
    assert cfg.enable_internal_rout is True
    assert cfg.enable_temp_drift is True
    assert cfg.vos_tc_v_per_c == 1e-6
    assert noise.in_white_a_per_sqrt_hz == pytest.approx(0.5e-12)
    assert noise.in_flicker_1hz_a_per_sqrt_hz == pytest.approx(2.0e-12)
    assert noise.in_flicker_ef == pytest.approx(1.4)


# --- P1-2: VA enhancements, dead stub cleanup & swing clamp ---


def test_va_enhancements_and_dead_stubs_removed() -> None:
    """VA exposes SR_NEG_V_PER_S & internal COUT_F; configurable_tia connects iin; stubs removed."""
    root = package_root()
    opamp_va = (root / "veriloga" / "configurable_opamp.va").read_text(encoding="utf-8")
    tia_va = (root / "veriloga" / "configurable_tia.va").read_text(encoding="utf-8")

    assert "parameter real SR_NEG_V_PER_S = 0.0;" in opamp_va
    assert "SR_NEG_V_PER_S" in opamp_va.split("module configurable_opamp")[0]
    assert "I(out) <+ COUT_F * ddt(V(out));" in opamp_va
    assert "V(iin, inn) <+ 0.0;" in tia_va
    assert "parameter real FP2_HZ = 0.0;" in tia_va

    for dead in (
        root / "testbench" / "ngspice" / "slew_stub.cir",
        root / "testbench" / "ngspice" / "thd_stub.cir",
        root / "testbench" / "spectre" / "slew_stub.scs",
        root / "testbench" / "spectre" / "thd_stub.scs",
    ):
        assert not dead.exists()

    import opamp_model.ngspice_engine as ng_mod
    import opamp_model.spectre_engine as sp_mod

    assert not hasattr(ng_mod, "run_ngspice_tran_stub")
    assert not hasattr(sp_mod, "run_spectre_tran_stub")


def test_nl_to_va_thd_coeffs_scales_for_dominant_pole() -> None:
    """nl_to_va_thd_coeffs preserves HD2/HD3 ratio at any test frequency."""
    cfg = OpampConfig(a0_db=80.0, gbw_hz=10e6, nl_a2=1e5, nl_a3=1e7)
    thd_a2, thd_a3, v_half = nl_to_va_thd_coeffs(cfg, freq_hz=1e3)
    assert v_half == pytest.approx(0.9)
    assert thd_a2 > 0.0 and thd_a3 > 0.0
    # At f = fp = 1 kHz, |Aol| = a0/sqrt(2), so thd_a2 is sqrt(2) larger than DC-only scaling.
    a0 = cfg.a0_linear
    assert thd_a2 == pytest.approx(cfg.nl_a2 * v_half / (a0 * a0 / math.sqrt(2.0)), rel=1e-3)


# --- P1-3: PSF metadata unit detection, spectre_noise_psf, ngspice native noise ---


@dataclass
class _MockTypeDecl:
    id: int
    name: str
    properties: dict[str, str] = field(default_factory=dict)
    members: list[int] | None = None


@dataclass
class _MockTrace:
    name: str
    type_id: int
    data: list[object]
    properties: dict[str, str] = field(default_factory=dict)


class _MockRegistry:
    def __init__(self, types: list[_MockTypeDecl]) -> None:
        self._by_id = {t.id: t for t in types}

    def get_by_id(self, type_id: int):
        return self._by_id.get(type_id)


def test_psf_metadata_distinguishes_density_vs_squared_psd() -> None:
    """High-gain V/sqrt(Hz) (>1e-3) is NOT square-rooted; small V^2/Hz IS square-rooted."""
    reg = _MockRegistry(
        [
            _MockTypeDecl(2, "V/sqrt(Hz)", {"units": "V/sqrt(Hz)"}),
            _MockTypeDecl(3, "V^2/Hz", {"units": "V^2/Hz"}),
            _MockTypeDecl(11, "total", {"units": "V^2/Hz"}),
            _MockTypeDecl(4, "configurable_opamp", {"key": "inst"}, members=[11]),
        ]
    )
    high_gain_density = _MockTrace("out", 2, [0.054, 0.012])
    low_psd = _MockTrace("out", 3, [1e-16, 4e-16])
    struct_trace = _MockTrace("XOP", 4, [{"total": 2.5e-15}])

    assert _noise_trace_is_squared_psd(reg, high_gain_density) is False
    assert _noise_trace_is_squared_psd(reg, low_psd) is True
    assert _noise_trace_is_squared_psd(reg, struct_trace) is True


def test_metrics_tags_spectre_noise_psf() -> None:
    """Spectre noise entries default to spectre_noise_psf provenance."""
    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    res = simulate_noise(cfg, noise)
    entries = build_noise_entries(cfg, noise, engine="spectre", noise_result=res)
    assert entries["integrated_noise_rms_v"]["source"] == "spectre_noise_psf"


# --- P1-4: Parameterized .ac sweep & stb_loop activation ---


def test_ngspice_ac_and_cm_parameterize_sweep_and_fp3() -> None:
    """ac_open_loop.cir, ac_cm.cir, and stb_loop.cir honor cfg.sweep, fp3_hz, and loop_beta."""
    root = package_root()
    cfg = OpampConfig(
        a0_db=75.0,
        gbw_hz=5e6,
        fp2_hz=30e6,
        fp3_hz=90e6,
        cmrr_pole_hz=1e3,
        loop_beta=0.25,
        sweep=BenchSweepConfig(f_start_hz=10.0, f_stop_hz=5e6, points_per_decade=20),
    )
    ac_text = render_ngspice_ac_netlist(root / "testbench/ngspice/ac_open_loop.cir", cfg)
    cm_text = render_ngspice_cm_netlist(root / "testbench/ngspice/ac_cm.cir", cfg)
    stb_text = render_ngspice_ac_netlist(root / "testbench/ngspice/stb_loop.cir", cfg)

    assert ".ac dec 20 10 5000000" in ac_text
    assert "Rfp3 n4 n5" in ac_text
    assert ".ac dec 20 10 5000000" in cm_text
    assert "Ecm_zbuf n_cmz 0 n_cmlpf 0 1" in cm_text
    assert "Rcm_z n_cmz n_cmsum" in cm_text
    assert ".ac dec 20 10 5000000" in stb_text
    assert ".param loop_beta=0.25" in stb_text

    sp_stb = render_spectre_ac_netlist(root / "testbench/spectre/stb_loop.scs", cfg)
    assert "parameters loop_beta=0.25" in sp_stb
    assert "parameters fp3_hz=" in sp_stb


# --- P1-5: report.py & compare.py ---


def test_engine_report_links_gm_and_split_svgs(tmp_path: Path) -> None:
    """REPORT.md links GM_AC_REPORT.md and embeds split companion SVGs when present."""
    (tmp_path / "GM_AC_REPORT.md").write_text("# Gm AC\n", encoding="utf-8")
    for name in (
        "ac_bode.svg",
        "ac_bode_phase.svg",
        "impedance.svg",
        "impedance_zout.svg",
        "cmrr.svg",
        "cmrr_rejection.svg",
        "stb_bode.svg",
        "stb_bode_phase.svg",
        "noise_breakdown.svg",
        "noise_breakdown_out.svg",
        "tia_zt.svg",
        "tia_zt_phase.svg",
        "gm_ac_bode.svg",
        "gm_ac_bode_phase.svg",
        "gm_vs_f.svg",
    ):
        (tmp_path / name).write_text("<svg></svg>", encoding="utf-8")

    md = write_engine_report(tmp_path, engine="python")
    assert md is not None
    text = md.read_text(encoding="utf-8")
    assert "[Gm AC](GM_AC_REPORT.md)" in text
    for name in (
        "ac_bode_phase.svg",
        "impedance_zout.svg",
        "cmrr_rejection.svg",
        "stb_bode_phase.svg",
        "noise_breakdown_out.svg",
        "tia_zt_phase.svg",
        "gm_ac_bode.svg",
        "gm_ac_bode_phase.svg",
        "gm_vs_f.svg",
    ):
        assert name in text


def test_compare_checks_tia_gm_bandwidth_and_ac_peak(tmp_path: Path) -> None:
    """compare_engines checks tia.bandwidth_hz, gm.bandwidth_hz, and ac.peak_db."""
    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    ac = simulate_ac(cfg)
    tia = simulate_tia_ac(cfg, TiaConfig())
    gm = simulate_gm_ac(GmConfig())
    for engine in ("python", "ngspice"):
        rep = build_metrics_report(
            cfg,
            noise,
            engine=engine,
            ac_result=ac,
            stb_result=ac,
            tia_result=tia,
            gm_result=gm,
        )
        rep["ac"] = merge_ac_comp_entries(
            rep["ac"],
            {"peak_db": 0.1 if engine == "python" else 1.2, "peak_freq_hz": 10e6, "gbw_hz": 10e6, "a0_db": 80.0},
            engine=engine,
        )
        if engine == "ngspice":
            rep["tia"]["bandwidth_hz"]["value"] = tia["metrics"]["bandwidth_hz"] * 1.15
            rep["gm"]["bandwidth_hz"]["value"] = gm["metrics"]["bandwidth_hz"] * 1.15
        write_metrics_json(tmp_path / engine / "opamp_metrics.json", rep)

    result = compare_engines(tmp_path, engines=("python", "ngspice"))
    keys = {r.spec.key: r for r in result.rows}
    assert keys["peak_db"].within_tolerance is False
    assert keys["tia_bandwidth_hz"].within_tolerance is False
    assert keys["gm_bandwidth_hz"].within_tolerance is False
    assert not result.passed


# --- Live simulator parity tests (ngspice & Spectre) ---


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not on PATH")
def test_ngspice_native_noise_with_fp2_fp3_and_slew_clip_and_stb(tmp_path: Path) -> None:
    """ngspice noise uses native thermal amplification + FP2/FP3; slew clips; STB uses stb_loop."""
    cfg = OpampConfig(a0_db=70.0, gbw_hz=5e6, fp2_hz=15e6, fp3_hz=40e6, loop_beta=0.25)
    noise = OpampNoiseConfig(en_white_v_per_sqrt_hz=5e-9, en_flicker_1hz_v_per_sqrt_hz=50e-9)

    py_n = simulate_noise(cfg, noise)
    ng_n = simulate_noise_ngspice(cfg, tmp_path / "noise", noise)
    assert ng_n.get("source") == "ngspice_native_noise_merge"
    assert ng_n["metrics"]["integrated_noise_rms_v"] == pytest.approx(
        py_n["metrics"]["integrated_noise_rms_v"],
        rel=0.02,
    )

    # Slew output must clamp to vswing_high_v (1.0 V when vcm=0.9, step=0.8)
    slew_cfg = OpampConfig(gbw_hz=10e6, slew_pos_vps=10e6, slew_neg_vps=-10e6)
    _, pos, _ = simulate_slew_ngspice(slew_cfg, tmp_path / "slew", step_v=0.8)
    assert float(pos["vout_clean_v"][-1]) == pytest.approx(slew_cfg.vswing_high_v, abs=0.01)

    # STB uses stb_loop.cir and preserves ac_bode.csv
    stb_dir = tmp_path / "stb"
    stb_dir.mkdir(parents=True)
    sentinel = stb_dir / "ac_bode.csv"
    sentinel.write_text("KEEP_AC\n", encoding="utf-8")
    py_stb = simulate_stb(cfg)
    ng_stb = simulate_stb_ngspice(cfg, stb_dir)
    assert sentinel.read_text(encoding="utf-8") == "KEEP_AC\n"
    assert (stb_dir / "ngspice" / "stb_loop.cir").is_file()
    assert ng_stb["metrics"]["a0_db"] == pytest.approx(py_stb["metrics"]["a0_db"], abs=0.1)
    assert ng_stb["metrics"]["gbw_hz"] == pytest.approx(py_stb["metrics"]["gbw_hz"], rel=0.03)


@pytest.mark.skipif(not spectre_is_runnable(), reason="Spectre not runnable")
def test_spectre_va_tia_stb_noise_and_internal_rout_cout(tmp_path: Path) -> None:
    """Spectre VA TIA, STB, noise_psf, and ENABLE_INTERNAL_ROUT+COUT_F all match theory."""
    pytest.importorskip("psf_parser")

    cfg = OpampConfig(a0_db=80.0, gbw_hz=10e6, loop_beta=0.5)
    tia = TiaConfig(rf_ohm=100e3, cf_f=100e-15)
    py_tia = simulate_tia_ac(cfg, tia)
    sp_tia = simulate_tia_ac_spectre(cfg, tia, tmp_path / "tia")
    assert sp_tia["metrics"]["zt_dc_ohm"] == pytest.approx(py_tia["metrics"]["zt_dc_ohm"], rel=0.005)
    assert sp_tia["metrics"]["bandwidth_hz"] == pytest.approx(py_tia["metrics"]["bandwidth_hz"], rel=0.02)

    py_stb = simulate_stb(cfg)
    sp_stb = simulate_stb_spectre(cfg, tmp_path / "stb")
    assert (tmp_path / "stb" / "logs" / "netlists" / "stb_loop.scs").is_file()
    assert sp_stb["metrics"]["a0_db"] == pytest.approx(py_stb["metrics"]["a0_db"], abs=0.1)
    assert sp_stb["metrics"]["gbw_hz"] == pytest.approx(py_stb["metrics"]["gbw_hz"], rel=0.02)

    noise = OpampNoiseConfig()
    sp_n = simulate_noise_spectre(OpampConfig(), tmp_path / "noise", noise)
    assert sp_n.get("source") == "spectre_noise_psf"

    # Verify ENABLE_INTERNAL_ROUT=1 + COUT_F creates internal ROUT||COUT pole on out.
    va_path = (package_root() / "veriloga" / "configurable_opamp.va").resolve()
    rout_ohm = 1.0e3
    cout_f = 159.154943e-12  # f_p = 1 / (2*pi*R*C) = 1.0 MHz
    rc_dir = tmp_path / "internal_rout_cout"
    rc_dir.mkdir(parents=True)
    net = rc_dir / "rc_test.scs"
    net.write_text(
        f'simulator lang=spectre\nahdl_include "{va_path}"\n'
        f"VDD (vdd 0) vsource dc=5\nVSS (vss 0) vsource dc=-5\n"
        f"VINP (inp 0) vsource dc=0 type=dc mag=1 phase=0\n"
        f"VINN (inn 0) vsource dc=0 type=dc\n"
        f"XOP (inp inn out vdd vss) configurable_opamp \\\n"
        f"    A0_DB=20 GBW_HZ=100G ROUT_OHM={rout_ohm} COUT_F={cout_f} \\\n"
        f"    ENABLE_INTERNAL_ROUT=1 ENABLE_NOISE=0\n"
        f"save out\nac ac start=1k stop=100Meg dec=10 annotate=status\n",
        encoding="utf-8",
    )
    exe = find_spectre_executable()
    env = os.environ.copy()
    env["PATH"] = f"{Path(exe).parent}:{env.get('PATH', '')}"
    if not env.get("CDS_LIC_FILE") and Path("/eda/cadence/license.dat").is_file():
        env["CDS_LIC_FILE"] = "/eda/cadence/license.dat"
    comp = subprocess.run([exe, net.name, "+log", "status"], cwd=rc_dir, capture_output=True, text=True, timeout=60.0, env=env)
    assert comp.returncode == 0, comp.stdout + comp.stderr
    bode = read_spectre_ac_from_netlists(rc_dir, stem="rc_test", signal="out")
    idx_1m = int(np.argmin(np.abs(bode["frequency_hz"] - 1.0e6)))
    # At 1 MHz (internal ROUT*COUT corner), gain drops 3.01 dB below 20 dB DC gain.
    assert bode["gain_db"][0] == pytest.approx(20.0, abs=0.05)
    assert bode["gain_db"][idx_1m] == pytest.approx(20.0 - 3.0103, abs=0.1)
