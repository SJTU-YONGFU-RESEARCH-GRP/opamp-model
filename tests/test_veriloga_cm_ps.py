"""Verilog-A CMRR/PSRR compile and source-structure tests."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from opamp_model.config import OpampConfig
from opamp_model.io import package_root
from opamp_model.spectre_engine import (
    SpectreNotFoundError,
    _absolutize_spectre_includes,
    find_spectre_executable,
    render_spectre_ac_netlist,
)

_SCS_INCLUDE = re.compile(
    r'include\s+"\./testbench/spectre/opamp_include\.scs"\s*',
    re.IGNORECASE,
)


def _va_path() -> Path:
    return package_root() / "veriloga/configurable_opamp.va"


def _render_spectre_template(template_name: str, cfg: OpampConfig | None = None) -> str:
    root = package_root()
    text = (root / "testbench" / "spectre" / template_name).read_text(encoding="utf-8")
    if cfg is not None and template_name == "ac_open_loop.scs":
        return render_spectre_ac_netlist(
            root / "testbench" / "spectre" / template_name,
            cfg,
            repo_root=root,
        )
    va_path = (root / "veriloga/configurable_opamp.va").resolve()
    return _SCS_INCLUDE.sub(f'ahdl_include "{va_path}"\n', text)


def _spectre_executable() -> str | None:
    try:
        return find_spectre_executable()
    except SpectreNotFoundError:
        pass
    for candidate in (
        "/eda/cadence/SPECTRE241/bin/spectre",
        "/tools/cadence/SPECTRE241/bin/spectre",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def _run_spectre_compile(netlist_text: str, *, label: str) -> subprocess.CompletedProcess[str]:
    executable = _spectre_executable()
    if executable is None:
        pytest.skip("Cadence Spectre not available")
    with tempfile.TemporaryDirectory(prefix=f"va_cm_ps_{label}_") as tmp:
        work = Path(tmp)
        netlist = work / f"{label}.scs"
        netlist.write_text(netlist_text, encoding="utf-8")
        env = os.environ.copy()
        spectre_bin = str(Path(executable).parent)
        env["PATH"] = f"{spectre_bin}:{env.get('PATH', '')}"
        if not env.get("CDS_LIC_FILE"):
            default_lic = Path("/eda/cadence/license.dat")
            if default_lic.is_file():
                env["CDS_LIC_FILE"] = str(default_lic)
        return subprocess.run(
            [executable, str(netlist), "+log", "status"],
            cwd=work,
            capture_output=True,
            text=True,
            check=False,
            timeout=120.0,
            env=env,
        )


def _assert_spectre_compile_ok(completed: subprocess.CompletedProcess[str]) -> None:
    """Require AHDL compile success; skip when Spectre license is unavailable."""
    output = completed.stdout + completed.stderr
    if "LMC-01902" in output or "Failed to initialize license API" in output:
        pytest.skip("Cadence Spectre license unavailable (LMC-01902)")
    assert completed.returncode == 0, output


def test_veriloga_declares_cm_ps_parameters() -> None:
    """VA module exposes CMRR_DB, PSRR_DB, PSRR_POLE_HZ matching OpampConfig."""
    va = _va_path().read_text(encoding="utf-8")
    assert "parameter real FP2_HZ" in va
    assert "parameter real FZ_HZ" in va
    assert "parameter real CMRR_DB" in va
    assert "parameter real PSRR_DB" in va
    assert "parameter real PSRR_POLE_HZ" in va
    assert "CMRR_DB" in va
    assert "instance_parameter_list" in va


def test_veriloga_laplace_uses_array_variables_for_cm_ps() -> None:
    """Spectre laplace_nd coeffs for diff, CM, and PS paths use array variables."""
    va = _va_path().read_text(encoding="utf-8")
    assert "real numer[0:1]" in va
    assert "real fp2_numer[0:1]" in va
    assert "real fz_numer[0:1]" in va
    assert "real cm_numer[0:1]" in va
    assert "real ps_numer[0:1]" in va
    assert "laplace_nd(V(inp) - V(inn) + vos_eff + V(n_noi), numer, denom)" in va
    assert "laplace_nd(V(n_stage1), fp2_numer, fp2_denom)" in va
    assert "laplace_nd(0.5 * (V(inp) + V(inn)), cm_numer, cm_denom)" in va
    assert "laplace_nd(V(vdd), ps_numer, ps_denom)" in va
    assert "cm_numer[0] = numer[0] / cmrr_linear" in va
    assert "ps_numer[0] = wp_hf / psrr_linear" in va
    assert "ps_numer[1] = (wp_hf / psrr_linear) / wp_psrr" in va
    assert "wp2 = (FP2_HZ > 0.0) ? (2.0 * `M_PI * FP2_HZ) : 1.0e30;" in va
    assert "wz = (FZ_HZ > 0.0) ? (2.0 * `M_PI * FZ_HZ) : 1.0e30;" in va
    assert "{a0_linear * wp" not in va


def test_veriloga_common_mode_voltage_definition() -> None:
    """Common-mode stimulus is half-sum of input pins in the CM laplace path."""
    va = _va_path().read_text(encoding="utf-8")
    assert "0.5 * (V(inp) + V(inn))" in va


def test_psrr_netlist_wires_cm_ps_parameters() -> None:
    """PSRR Spectre deck passes CMRR/PSRR parameters into the op-amp instance."""
    text = _render_spectre_template("psrr.scs")
    assert "CMRR_DB=cmrr_db" in text
    assert "PSRR_DB=psrr_db" in text
    assert "PSRR_POLE_HZ=psrr_pole_hz" in text
    assert "mag=1" in text


def test_spectre_compiles_ac_open_loop_with_cm_ps() -> None:
    """Spectre AHDL compile succeeds for AC netlist with CMRR/PSRR parameters."""
    cfg = OpampConfig(a0_db=70.0, gbw_hz=2.0e6, cmrr_db=85.0, psrr_db=75.0)
    netlist = _render_spectre_template("ac_open_loop.scs", cfg)
    completed = _run_spectre_compile(netlist, label="ac_open_loop")
    _assert_spectre_compile_ok(completed)


def test_spectre_ac_netlist_passes_fp2_fz() -> None:
    """Rendered Spectre AC deck wires optional fp2_hz and fz_hz into the VA instance."""
    cfg = OpampConfig(a0_db=70.0, gbw_hz=2.0e6, fp2_hz=120.0e6, fz_hz=25.0e6)
    netlist = _render_spectre_template("ac_open_loop.scs", cfg)
    assert "parameters fp2_hz=120000000" in netlist or "parameters fp2_hz=1.2e8" in netlist
    assert "FP2_HZ=fp2_hz" in netlist
    assert "FZ_HZ=fz_hz" in netlist


def test_spectre_compiles_ac_open_loop_with_fp2_fz() -> None:
    """Spectre AHDL compile succeeds when fp2_hz and fz_hz are non-zero."""
    cfg = OpampConfig(
        a0_db=70.0,
        gbw_hz=2.0e6,
        fp2_hz=100.0e6,
        fz_hz=20.0e6,
        cmrr_db=85.0,
    )
    netlist = _render_spectre_template("ac_open_loop.scs", cfg)
    completed = _run_spectre_compile(netlist, label="ac_open_loop_fp2_fz")
    _assert_spectre_compile_ok(completed)


def test_spectre_compiles_psrr_netlist() -> None:
    """Spectre AHDL compile succeeds for PSRR supply-AC netlist."""
    netlist = _absolutize_spectre_includes(
        (package_root() / "testbench/spectre/psrr.scs").read_text(encoding="utf-8"),
        package_root(),
    )
    completed = _run_spectre_compile(netlist, label="psrr")
    _assert_spectre_compile_ok(completed)


def test_spectre_slew_coexists_with_fp2_fp3_fz(tmp_path: Path) -> None:
    """Enabling SR_V_PER_S > 0 must preserve FP2_HZ/FP3_HZ/FZ_HZ in AC and slew cleanly in TRAN."""
    executable = _spectre_executable()
    if executable is None:
        pytest.skip("Cadence Spectre not available")
    pytest.importorskip("psf_parser")

    import numpy as np
    from opamp_model.spectre_psf import (
        read_spectre_ac_from_netlists,
        read_spectre_tran_from_netlists,
    )

    va_path = _va_path().resolve()
    a0_db = 80.0
    gbw_hz = 10.0e6
    fp2_hz = 20.0e6
    fp3_hz = 50.0e6
    fz_hz = 100.0e6
    sr_vps = 5.0e6

    netlist_text = f"""simulator lang=spectre
ahdl_include "{va_path}"

VDD (vdd 0) vsource dc=10
VSS (vss 0) vsource dc=-10

// Open-loop AC instance with SR_V_PER_S > 0 and FP2/FP3/FZ all active
VINP_AC (inp_ac 0) vsource dc=0 type=dc mag=1 phase=0
VINN_AC (inn_ac 0) vsource dc=0 type=dc
XOP_AC (inp_ac inn_ac out_ac vdd vss) configurable_opamp \\
    A0_DB={a0_db} GBW_HZ={gbw_hz} FP2_HZ={fp2_hz} FP3_HZ={fp3_hz} FZ_HZ={fz_hz} \\
    SR_V_PER_S={sr_vps} CMRR_DB=200 ENABLE_NOISE=0
RL_AC (out_ac 0) resistor r=1Meg

// Unity-gain TRAN follower instance with same SR + FP2/FP3/FZ parameters
VIN_TR (inp_tr 0) vsource type=pulse val0=-2 val1=2 delay=0.2u rise=1n fall=1n width=3u period=10u
XOP_TR (inp_tr out_tr out_tr vdd vss) configurable_opamp \\
    A0_DB={a0_db} GBW_HZ={gbw_hz} FP2_HZ={fp2_hz} FP3_HZ={fp3_hz} FZ_HZ={fz_hz} \\
    SR_V_PER_S={sr_vps} CMRR_DB=200 ENABLE_NOISE=0
RL_TR (out_tr 0) resistor r=1Meg

save out_ac out_tr
ac ac start=1 stop=100Meg dec=10 annotate=status
tran tran stop=2.5u maxstep=5n errpreset=moderate
"""
    netlist = tmp_path / "sr_fp2_fp3_fz.scs"
    netlist.write_text(netlist_text, encoding="utf-8")
    env = os.environ.copy()
    env["PATH"] = f"{Path(executable).parent}:{env.get('PATH', '')}"
    if not env.get("CDS_LIC_FILE") and Path("/eda/cadence/license.dat").is_file():
        env["CDS_LIC_FILE"] = "/eda/cadence/license.dat"
    completed = subprocess.run(
        [executable, netlist.name, "+log", "status", "-format", "psfascii"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=60.0,
        env=env,
    )
    _assert_spectre_compile_ok(completed)

    bode = read_spectre_ac_from_netlists(tmp_path, stem="sr_fp2_fp3_fz", signal="out_ac")
    f = bode["frequency_hz"]
    a0 = 10.0 ** (a0_db / 20.0)
    wp = 2.0 * np.pi * gbw_hz / a0
    s = 1j * 2.0 * np.pi * f
    h_ref = (
        a0
        / (1.0 + s / wp)
        / (1.0 + s / (2.0 * np.pi * fp2_hz))
        / (1.0 + s / (2.0 * np.pi * fp3_hz))
        * (1.0 + s / (2.0 * np.pi * fz_hz))
    )
    gain_ref_db = 20.0 * np.log10(np.abs(h_ref))
    phase_ref_deg = np.degrees(np.unwrap(np.angle(h_ref)))
    phase_sp_deg = np.degrees(np.unwrap(np.radians(bode["phase_deg"])))
    np.testing.assert_allclose(bode["gain_db"], gain_ref_db, atol=0.2)
    np.testing.assert_allclose(phase_sp_deg, phase_ref_deg, atol=1.0)

    tran = read_spectre_tran_from_netlists(tmp_path, stem="sr_fp2_fp3_fz", signal="out_tr")
    t = tran["time_s"]
    v = tran["signal_v"]
    mid = (v > -0.5) & (v < 0.5) & (t > 0.2e-6)
    assert np.sum(mid) >= 3
    sr_meas = float(np.median(np.diff(v[mid]) / np.diff(t[mid])))
    assert sr_meas == pytest.approx(sr_vps, rel=0.05)
    assert float(v[-1]) == pytest.approx(2.0, abs=0.02)
