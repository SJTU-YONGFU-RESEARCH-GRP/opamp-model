"""Unit and 3-engine parity tests for the SAR ADC Reference Buffer variant (v0.5.0)."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np
import pytest

from opamp_model.cli_helpers import add_refbuf_args, build_refbuf_config
from opamp_model.config import RefBufConfig
from opamp_model.io import package_root
from opamp_model.ngspice_engine import (
    render_ngspice_refbuf_kickback_netlist,
    render_ngspice_refbuf_zout_netlist,
    simulate_refbuf_ngspice,
)
from opamp_model.refbuf import (
    kickback_current_waveform,
    plot_refbuf_kickback,
    plot_refbuf_zout,
    simulate_refbuf,
    simulate_refbuf_kickback,
    simulate_refbuf_zout,
    write_refbuf_kickback_csv,
    write_refbuf_report,
    write_refbuf_zout_csv,
)
from opamp_model.spectre_engine import (
    render_spectre_refbuf_kickback_netlist,
    render_spectre_refbuf_zout_netlist,
    simulate_refbuf_spectre,
    spectre_is_runnable,
)

_NGSPICE_AVAILABLE = (
    shutil.which("ngspice") is not None or shutil.which("ngspice-shared") is not None
)


def test_refbuf_zout_inductive_peaking_and_load_sensitivity() -> None:
    """Closed-loop Zout(f) shows inductive peaking controlled by Cload, ESR, and fp2."""
    cfg = RefBufConfig()
    res = simulate_refbuf_zout(cfg)
    m = res["metrics"]
    expected_zdc = cfg.rout_ol_ohm / (1.0 + cfg.a0_linear)
    assert m["zout_dc_ohm"] == pytest.approx(expected_zdc, rel=1.0e-3)
    assert m["zout_peak_ohm"] > 5.0 * cfg.esr_ohm
    assert m["peaking_db"] > 10.0
    assert 1.0e5 < m["zout_peak_freq_hz"] < 2.0e6

    # Lower ESR increases inductive peaking; larger Cload lowers peak frequency.
    low_esr = simulate_refbuf_zout(RefBufConfig(esr_ohm=0.2))["metrics"]
    assert low_esr["zout_peak_ohm"] > m["zout_peak_ohm"]

    big_cap = simulate_refbuf_zout(RefBufConfig(cload_f=1.0e-6))["metrics"]
    assert big_cap["zout_peak_freq_hz"] < m["zout_peak_freq_hz"]

    # Second pole adds phase lag and increases inductive Zout peaking.
    with_fp2 = simulate_refbuf_zout(RefBufConfig(fp2_hz=15.0e6))["metrics"]
    assert with_fp2["zout_peak_ohm"] > m["zout_peak_ohm"]


def test_refbuf_kickback_pulse_step_nonlinear_and_nbit_settling() -> None:
    """SAR kickback charge pulse, load step, and nonlinear slew/ISC settling work cleanly."""
    cfg = RefBufConfig()
    res = simulate_refbuf_kickback(cfg)
    km = res["metrics"]

    # Total injected charge matches Q_kick to < 1%.
    t = res["time_s"]
    i_k = kickback_current_waveform(cfg, t)
    q_int = float(np.trapezoid(i_k, t) if hasattr(np, "trapezoid") else np.trapz(i_k, t))
    assert q_int == pytest.approx(cfg.q_kick_c, rel=1.0e-2)

    assert km["settled"] is True
    assert km["droop_peak_v"] > 0.5e-3
    assert km["lsb_error_band_v"] == pytest.approx(0.5 * cfg.vref_v / (1 << 16))
    assert 0.5e-6 < km["settling_time_s"] < 10.0e-6

    # Load-step mode settles to DC droop target within 0.5 LSB.
    step_cfg = RefBufConfig(kick_mode="step", kick_step_a=1.0e-3, duration_s=20.0e-6)
    step_res = simulate_refbuf_kickback(step_cfg)["metrics"]
    assert step_res["settled"] is True
    assert step_res["droop_peak_v"] > 1.0e-3
    assert step_res["vout_target_v"] < step_res["vout_pre_v"]

    # Current-limited buffer exhibits larger droop / slower recovery.
    isc_cfg = RefBufConfig(isc_a=0.4e-3, duration_s=25.0e-6)
    isc_res = simulate_refbuf_kickback(isc_cfg)["metrics"]
    assert isc_res["droop_peak_v"] >= km["droop_peak_v"]

    # Live temperature drift shifts baseline Vout cleanly.
    hot_cfg = RefBufConfig(enable_temp_drift=True, vos_tc_v_per_c=100.0e-6, temp_c=85.0)
    hot_res = simulate_refbuf_kickback(hot_cfg)["metrics"]
    assert hot_res["vout_pre_v"] - km["vout_pre_v"] == pytest.approx(6.0e-3, rel=1.0e-2)


def test_refbuf_cli_rendering_and_artifacts(tmp_path: Path) -> None:
    """CLI args, SPICE/Spectre netlist rendering, SVGs, CSVs, and report work cleanly."""
    parser = argparse.ArgumentParser()
    add_refbuf_args(parser)
    args = parser.parse_args(
        ["--vref-v", "3.0", "--cload-f", "220e-9", "--esr-ohm", "0.5", "--adc-bits", "18"]
    )
    cfg = build_refbuf_config(args)
    assert cfg.vref_v == 3.0
    assert cfg.cload_f == 220.0e-9
    assert cfg.adc_bits == 18

    root = package_root()
    ng_z = render_ngspice_refbuf_zout_netlist(root / "testbench/ngspice/refbuf_zout.cir", cfg)
    ng_k = render_ngspice_refbuf_kickback_netlist(
        root / "testbench/ngspice/refbuf_kickback.cir", cfg
    )
    sp_z = render_spectre_refbuf_zout_netlist(root / "testbench/spectre/refbuf_zout.scs", cfg)
    sp_k = render_spectre_refbuf_kickback_netlist(
        root / "testbench/spectre/refbuf_kickback.scs", cfg
    )
    assert "R_esr" in ng_z and "C_load" in ng_k
    assert "configurable_refbuf.va" in sp_z and "configurable_refbuf.va" in sp_k

    res = simulate_refbuf(RefBufConfig())
    write_refbuf_zout_csv(tmp_path / "refbuf_zout.csv", res["zout"])
    write_refbuf_kickback_csv(tmp_path / "refbuf_kickback.csv", res["kickback"])
    z_svg = plot_refbuf_zout(res["zout"], tmp_path / "refbuf_zout.svg")
    k_svg = plot_refbuf_kickback(RefBufConfig(), res["kickback"], tmp_path / "refbuf_kickback.svg")
    md = write_refbuf_report(
        tmp_path,
        engine="python",
        cfg=RefBufConfig(),
        result=res,
        zout_svg=z_svg,
        kickback_svg=k_svg,
    )
    assert z_svg.is_file()
    assert (tmp_path / "refbuf_zout_phase.svg").is_file()
    assert k_svg.is_file()
    assert md.is_file()


@pytest.mark.skipif(not _NGSPICE_AVAILABLE, reason="ngspice not installed")
def test_refbuf_ngspice_parity(tmp_path: Path) -> None:
    """Zero-replay Python vs ngspice parity for Zout(f) peaking and SAR kickback recovery."""
    cfg = RefBufConfig()
    py = simulate_refbuf(cfg)
    ng = simulate_refbuf_ngspice(cfg, tmp_path / "ngspice")

    assert ng["zout"]["metrics"]["zout_dc_ohm"] == pytest.approx(
        py["zout"]["metrics"]["zout_dc_ohm"], rel=1.0e-3
    )
    assert ng["zout"]["metrics"]["zout_peak_ohm"] == pytest.approx(
        py["zout"]["metrics"]["zout_peak_ohm"], rel=1.0e-2
    )
    assert ng["zout"]["metrics"]["zout_peak_freq_hz"] == pytest.approx(
        py["zout"]["metrics"]["zout_peak_freq_hz"], rel=1.0e-2
    )
    assert ng["kickback"]["metrics"]["droop_peak_v"] == pytest.approx(
        py["kickback"]["metrics"]["droop_peak_v"], rel=2.0e-2
    )
    assert ng["kickback"]["metrics"]["settling_time_s"] == pytest.approx(
        py["kickback"]["metrics"]["settling_time_s"], rel=2.0e-2
    )


@pytest.mark.skipif(not spectre_is_runnable(), reason="Spectre binary or license unavailable")
def test_refbuf_spectre_va_parity(tmp_path: Path) -> None:
    """Zero-replay Python vs Spectre configurable_refbuf.va parity + zero leftover ahdlSimDB."""
    cfg = RefBufConfig()
    py = simulate_refbuf(cfg)
    sp = simulate_refbuf_spectre(cfg, tmp_path / "spectre")

    assert sp["zout"]["metrics"]["zout_dc_ohm"] == pytest.approx(
        py["zout"]["metrics"]["zout_dc_ohm"], rel=1.0e-3
    )
    assert sp["zout"]["metrics"]["zout_peak_ohm"] == pytest.approx(
        py["zout"]["metrics"]["zout_peak_ohm"], rel=1.0e-2
    )
    assert sp["zout"]["metrics"]["zout_peak_freq_hz"] == pytest.approx(
        py["zout"]["metrics"]["zout_peak_freq_hz"], rel=1.0e-2
    )
    assert sp["kickback"]["metrics"]["droop_peak_v"] == pytest.approx(
        py["kickback"]["metrics"]["droop_peak_v"], rel=2.0e-2
    )
    assert sp["kickback"]["metrics"]["settling_time_s"] == pytest.approx(
        py["kickback"]["metrics"]["settling_time_s"], rel=2.0e-2
    )
    assert list(tmp_path.rglob("*.ahdlSimDB")) == []
