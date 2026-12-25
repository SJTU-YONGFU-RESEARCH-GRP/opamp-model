"""ngspice AC testbench generation and execution."""

from __future__ import annotations

import math
import re
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from opamp_model.ac import cmrr_from_aol_and_acm, extract_gbw_phase_margin
from opamp_model.cm_ps import (
    CMRR_HF_CLAMP_HZ,
    PSRR_HF_CLAMP_HZ,
    CmrrSimulationResult,
    PsrrSimulationResult,
    psrr_db_from_transfer,
)
from opamp_model.config import (
    BenchSweepConfig,
    GmConfig,
    InAmpConfig,
    OpampConfig,
    OpampNoiseConfig,
    RefBufConfig,
    TiaConfig,
)
from opamp_model.core import dominant_pole_rad_s
from opamp_model.gm import GmAcSimulationResult, bode_to_gm_result
from opamp_model.inamp import (
    INAMP_CMRR_HF_CLAMP_HZ,
    InAmpAcResult,
    InAmpCmrrResult,
    InAmpNoiseResult,
    InAmpSimulationResult,
    InAmpSwitchResult,
    _inamp_output_from_pins,
    _input_pin_voltages,
    build_inamp_noise_result,
    inamp_ac_from_bode,
    inamp_cmrr_from_bode,
    inamp_stage1_transfer,
    inamp_stage2_transfer,
    inamp_switch_from_tran,
)
from opamp_model.io import (
    log_frequency_sweep,
    package_root,
    read_ngspice_ac_wrdata,
    read_ngspice_noise_wrdata,
    read_ngspice_psrr_wrdata,
    read_ngspice_tran_wrdata,
    write_bode_csv,
    write_psrr_csv,
)
from opamp_model.model import AcSimulationResult, NoiseSimulationResult
from opamp_model.noise import flicker_voltage_density
from opamp_model.noise_analysis import extract_noise_metrics
from opamp_model.refbuf import (
    RefBufKickbackResult,
    RefBufSimulationResult,
    RefBufZoutResult,
    kickback_from_tran,
    merge_refbuf_zout_sweeps,
    refbuf_peak_refinement_window,
    zout_from_ac_bode,
)
from opamp_model.tia import TiaSimulationResult, bode_to_tia_result
from opamp_model.tran import (
    SlewMetrics,
    ThdMetrics,
    TranSineResult,
    TranStepResult,
    compute_thd,
    extract_slew_rate,
    is_thd_ideal,
    overlay_transient_noise_on_sine,
    overlay_transient_noise_on_step,
)


class NgspiceNotFoundError(RuntimeError):
    """Raised when the ``ngspice`` executable is not on PATH."""


@dataclass(frozen=True)
class NgspiceAcResult:
    """Artifacts from an ngspice AC run."""

    netlist_path: Path
    wrdata_path: Path
    log_path: Path
    csv_path: Path | None


def find_ngspice_executable() -> str:
    """Return the ngspice binary path or raise ``NgspiceNotFoundError``."""
    import shutil

    for name in ("ngspice", "ngspice-shared"):
        found = shutil.which(name)
        if found:
            return found
    raise NgspiceNotFoundError(
        "ngspice not found on PATH. Install ngspice or use --simulator python."
    )


def _spectre_value(value: float) -> str:
    """Format a numeric value for SPICE netlists."""
    if value == 0.0:
        return "0"
    if abs(value) >= 1.0e9:
        return f"{value:.12g}"
    return f"{value:.12g}"


# Reference capacitor for the dominant-pole RC (R*C = 1/wp); value only sets R scale.
_CLP_REF_F = 1.0e-12


def _ngspice_fp2_fz_blocks(
    cfg: OpampConfig,
    *,
    noiseless_r: bool = False,
) -> tuple[str, str, str]:
    """Return (fp2_block, fz_block, out_node) for optional pole/zero stages.

    Equations (match ``core.py`` / VA):
      second pole: ``1 / (1 + s/wp2)`` via ``Rfp2*Cfp2 = 1/wp2``
      zero: ``(1 + s/wz)`` via B-source ``laplace(V, {wz, 1}, {wz, 0})``
    """
    r_suffix = " noisy=0" if noiseless_r else ""
    if cfg.fp2_hz > 0.0:
        wp2 = 2.0 * np.pi * cfg.fp2_hz
        cfp2_f = _CLP_REF_F
        rfp2_ohm = 1.0 / (wp2 * cfp2_f)
        fp2_block = (
            f"Rfp2 n2 n3 {_spectre_value(rfp2_ohm)}{r_suffix}\n"
            f"Cfp2 n3 0 {_spectre_value(cfp2_f)}"
        )
        pole_out = "n3"
    else:
        fp2_block = "Efp2byp n3 0 n2 0 1"
        pole_out = "n3"

    if cfg.fz_hz > 0.0:
        wz = 2.0 * np.pi * cfg.fz_hz
        rfz_ohm = _RPS_REF_OHM
        cfz_f = 1.0 / (wz * rfz_ohm)
        fz_block = "\n".join(
            [
                f"Efz_buf n_fzin 0 {pole_out} 0 1",
                f"Rfz n_fzin n_fzsum {_spectre_value(rfz_ohm)}{r_suffix}",
                f"Cfz n_fzin n_fzsum {_spectre_value(cfz_f)}",
                "Vfz_sense n_fzsum 0 DC 0",
                f"Hfz n4 0 Vfz_sense {_spectre_value(rfz_ohm)}",
            ]
        )
        out_node = "n4"
    else:
        fz_block = f"Efzbyp n4 0 {pole_out} 0 1"
        out_node = "n4"
    return fp2_block, fz_block, out_node


def _ngspice_fp3_block(
    cfg: OpampConfig,
    in_node: str,
    *,
    noiseless_r: bool = False,
) -> tuple[str, str]:
    """Return (fp3_block, out_node) for optional third pole ``1 / (1 + s/wp3)``."""
    if cfg.fp3_hz > 0.0:
        wp3 = 2.0 * np.pi * cfg.fp3_hz
        cfp3_f = _CLP_REF_F
        rfp3_ohm = 1.0 / (wp3 * cfp3_f)
        r_suffix = " noisy=0" if noiseless_r else ""
        fp3_block = (
            f"Rfp3 {in_node} n5 {_spectre_value(rfp3_ohm)}{r_suffix}\n"
            f"Cfp3 n5 0 {_spectre_value(cfp3_f)}"
        )
        return fp3_block, "n5"
    return "* fp3 bypassed", in_node


def _ngspice_cmrr_pole_block(cfg: OpampConfig, in_node: str) -> tuple[str, str]:
    """Return (cmrr_pole_block, out_node) for ``(1 + s/wp_cmrr) / (1 + s/wp_hf)``."""
    if cfg.cmrr_pole_hz <= 0.0:
        return "* cmrr pole bypassed", in_node
    wp_cmrr = 2.0 * np.pi * cfg.cmrr_pole_hz
    rcm_ohm = _RPS_REF_OHM
    ccm_f = 1.0 / (wp_cmrr * rcm_ohm)
    wp_hf = 2.0 * np.pi * CMRR_HF_CLAMP_HZ
    chf_f = _CHF_REF_F
    rhf_ohm = 1.0 / (wp_hf * chf_f)
    block = "\n".join(
        [
            f"Ecm_hf n_cmhf 0 {in_node} 0 1",
            f"Rcm_hf n_cmhf n_cmlpf {_spectre_value(rhf_ohm)}",
            f"Ccm_hf n_cmlpf 0 {_spectre_value(chf_f)}",
            "Ecm_zbuf n_cmz 0 n_cmlpf 0 1",
            f"Rcm_z n_cmz n_cmsum {_spectre_value(rcm_ohm)}",
            f"Ccm_z n_cmz n_cmsum {_spectre_value(ccm_f)}",
            "Vcm_sense n_cmsum 0 DC 0",
            f"Hcm_out n_cmout 0 Vcm_sense {_spectre_value(rcm_ohm)}",
        ]
    )
    return block, "n_cmout"


def _apply_ngspice_param_replacements(text: str, replacements: dict[str, str]) -> str:
    for key, val in replacements.items():
        text = re.sub(
            rf"^\.param\s+{key}=.*$",
            f".param {key}={val}",
            text,
            flags=re.MULTILINE,
        )
    return text


def render_ngspice_ac_netlist(
    template_path: Path,
    cfg: OpampConfig,
) -> str:
    """Render an ngspice AC or STB netlist with macromodel parameters.

    Pole placement matches ``dominant_pole_rad_s`` / Spectre ``laplace_nd``:
    ``wp = 2*pi*GBW/A0``, ``Rlp*Clp = 1/wp`` with ``Clp = _CLP_REF_F``.
    Optional ``fp2_hz`` / ``fp3_hz`` / ``fz_hz`` add RC poles and a B-source zero.
    """
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp = dominant_pole_rad_s(cfg)
    clp_f = _CLP_REF_F
    rlp_ohm = 1.0 / (wp * clp_f)
    fp2_block, fz_block, mid_node = _ngspice_fp2_fz_blocks(cfg)
    fp3_block, out_node = _ngspice_fp3_block(cfg, mid_node)
    replacements = {
        "a0_db": str(cfg.a0_db),
        "gbw_hz": _spectre_value(cfg.gbw_hz),
        "fp2_hz": _spectre_value(cfg.fp2_hz),
        "fp3_hz": _spectre_value(cfg.fp3_hz),
        "fz_hz": _spectre_value(cfg.fz_hz),
        "loop_beta": _spectre_value(cfg.loop_beta),
        "rin_ohm": _spectre_value(cfg.rin_ohm),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "a0_linear": _spectre_value(a0),
        "wp_rad_s": _spectre_value(wp),
        "rlp_ohm": _spectre_value(rlp_ohm),
        "clp_f": _spectre_value(clp_f),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_A0", _spectre_value(a0))
        .replace("PLACEHOLDER_WP", _spectre_value(wp))
        .replace("PLACEHOLDER_RLP", _spectre_value(rlp_ohm))
        .replace("PLACEHOLDER_CLP", _spectre_value(clp_f))
        .replace("PLACEHOLDER_FP2_BLOCK", fp2_block)
        .replace("PLACEHOLDER_FZ_BLOCK", fz_block)
        .replace("PLACEHOLDER_FP3_BLOCK", fp3_block)
        .replace("PLACEHOLDER_OUT_NODE", out_node)
        .replace("PLACEHOLDER_DEC", str(cfg.sweep.points_per_decade))
        .replace("PLACEHOLDER_FSTART", _spectre_value(cfg.sweep.f_start_hz))
        .replace("PLACEHOLDER_FSTOP", _spectre_value(cfg.sweep.f_stop_hz))
    )


def render_ngspice_cm_netlist(
    template_path: Path,
    cfg: OpampConfig,
) -> str:
    """Render ngspice common-mode AC netlist (``ACM = Aol / CMRR * (1+s/wp_cmrr)/(1+s/wp_hf)``)."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    cmrr_linear = max(cfg.cmrr_linear, 1.0)
    acm_gain = a0 / cmrr_linear
    wp = dominant_pole_rad_s(cfg)
    clp_f = _CLP_REF_F
    rlp_ohm = 1.0 / (wp * clp_f)
    fp2_block, fz_block, mid_node = _ngspice_fp2_fz_blocks(cfg)
    fp3_block, post_fp3 = _ngspice_fp3_block(cfg, mid_node)
    cmrr_pole_block, out_node = _ngspice_cmrr_pole_block(cfg, post_fp3)
    replacements = {
        "a0_db": str(cfg.a0_db),
        "gbw_hz": _spectre_value(cfg.gbw_hz),
        "fp2_hz": _spectre_value(cfg.fp2_hz),
        "fp3_hz": _spectre_value(cfg.fp3_hz),
        "fz_hz": _spectre_value(cfg.fz_hz),
        "cmrr_db": str(cfg.cmrr_db),
        "cmrr_pole_hz": _spectre_value(cfg.cmrr_pole_hz),
        "rin_ohm": _spectre_value(cfg.rin_ohm),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "a0_linear": _spectre_value(a0),
        "cmrr_linear": _spectre_value(cmrr_linear),
        "acm_gain": _spectre_value(acm_gain),
        "wp_rad_s": _spectre_value(wp),
        "rlp_ohm": _spectre_value(rlp_ohm),
        "clp_f": _spectre_value(clp_f),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_CMRR_POLE_BLOCK", cmrr_pole_block)
        .replace("PLACEHOLDER_A0", _spectre_value(a0))
        .replace("PLACEHOLDER_CMRR", _spectre_value(cmrr_linear))
        .replace("PLACEHOLDER_ACM", _spectre_value(acm_gain))
        .replace("PLACEHOLDER_WP", _spectre_value(wp))
        .replace("PLACEHOLDER_RLP", _spectre_value(rlp_ohm))
        .replace("PLACEHOLDER_CLP", _spectre_value(clp_f))
        .replace("PLACEHOLDER_FP2_BLOCK", fp2_block)
        .replace("PLACEHOLDER_FZ_BLOCK", fz_block)
        .replace("PLACEHOLDER_FP3_BLOCK", fp3_block)
        .replace("PLACEHOLDER_OUT_NODE", out_node)
        .replace("PLACEHOLDER_DEC", str(cfg.sweep.points_per_decade))
        .replace("PLACEHOLDER_FSTART", _spectre_value(cfg.sweep.f_start_hz))
        .replace("PLACEHOLDER_FSTOP", _spectre_value(cfg.sweep.f_stop_hz))
    )


def _resolve_ac_work_subdir(
    csv_name: str | None,
    work_subdir: str | None,
) -> str | None:
    """Resolve an isolated AC cache subdirectory so custom sweeps do not overwrite ``ac_bode.raw``."""
    if work_subdir is not None:
        return work_subdir or None
    if csv_name is not None and csv_name not in ("ac_bode.csv", "stb_bode.csv"):
        return Path(csv_name).stem
    return None


def run_ngspice_ac(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    template_name: str = "ac_open_loop.cir",
    csv_name: str | None = "ac_bode.csv",
    work_subdir: str | None = None,
) -> NgspiceAcResult:
    """Run ngspice AC and export Bode data to CSV."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    sub = _resolve_ac_work_subdir(csv_name, work_subdir)
    ng_dir = (output_dir / "ngspice" / sub) if sub else (output_dir / "ngspice")
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_ac_netlist(template, cfg), encoding="utf-8")
    stem = template_name.replace(".cir", "")
    log_path = logs_dir / (f"ngspice_{sub}_{stem}.log" if sub else f"ngspice_{stem}.log")
    wrdata_name = "ac_bode.raw" if "ac_open" in template_name else "stb_bode.raw"
    wrdata_path = ng_dir / wrdata_name
    csv_path = output_dir / csv_name if csv_name is not None else None

    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)

    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)

    bode = read_ngspice_ac_wrdata(wrdata_path)
    if csv_path is not None:
        write_bode_csv(
            csv_path,
            bode["frequency_hz"],
            bode["gain_db"],
            bode["phase_deg"],
        )
    return NgspiceAcResult(
        netlist_path=netlist_path,
        wrdata_path=wrdata_path,
        log_path=log_path,
        csv_path=csv_path,
    )


def ngspice_ac_to_simulation_result(
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
    phase_deg: NDArray[np.float64],
) -> AcSimulationResult:
    """Build ``AcSimulationResult`` from ngspice AC columns."""
    metrics = extract_gbw_phase_margin(frequency_hz, gain_db, phase_deg)
    return AcSimulationResult(
        frequency_hz=frequency_hz,
        gain_db=gain_db,
        phase_deg=phase_deg,
        metrics=metrics,
    )


def simulate_ac_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
    *,
    csv_name: str | None = "ac_bode.csv",
    work_subdir: str | None = None,
) -> AcSimulationResult:
    """Run open-loop AC in ngspice and return aligned metrics."""
    _ = noise
    artifacts = run_ngspice_ac(cfg, output_dir, csv_name=csv_name, work_subdir=work_subdir)
    bode = read_ngspice_ac_wrdata(artifacts.wrdata_path)
    return ngspice_ac_to_simulation_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def simulate_stb_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
    *,
    csv_name: str | None = "stb_bode.csv",
) -> AcSimulationResult:
    """Run loop-gain STB in ngspice using ``stb_loop.cir``."""
    _ = noise
    artifacts = run_ngspice_ac(
        cfg,
        output_dir,
        template_name="stb_loop.cir",
        csv_name=csv_name,
    )
    bode = read_ngspice_ac_wrdata(artifacts.wrdata_path)
    return ngspice_ac_to_simulation_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def run_ngspice_ac_cm(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    template_name: str = "ac_cm.cir",
) -> NgspiceAcResult:
    """Run ngspice common-mode AC and export ACM Bode data."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_cm_netlist(template, cfg), encoding="utf-8")
    log_path = logs_dir / f"ngspice_{template_name.replace('.cir', '')}.log"
    wrdata_path = ng_dir / "ac_cm.raw"

    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice CM AC failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)

    bode = read_ngspice_ac_wrdata(wrdata_path)
    csv_path = output_dir / "ac_cm_bode.csv"
    write_bode_csv(
        csv_path,
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )
    return NgspiceAcResult(
        netlist_path=netlist_path,
        wrdata_path=wrdata_path,
        log_path=log_path,
        csv_path=csv_path,
    )


def try_cmrr_from_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
    ac_result: AcSimulationResult,
) -> CmrrSimulationResult | None:
    """Derive CMRR from ngspice diff + CM AC benches when ngspice is available."""
    try:
        cm_artifacts = run_ngspice_ac_cm(cfg, output_dir)
        acm = read_ngspice_ac_wrdata(cm_artifacts.wrdata_path)
    except (NgspiceNotFoundError, RuntimeError):
        return None
    return cmrr_from_aol_and_acm(
        ac_result["frequency_hz"],
        ac_result["gain_db"],
        acm["frequency_hz"],
        acm["gain_db"],
        source="cmrr_bench",
    )


_RPS_REF_OHM = 1.0e3
_CHF_REF_F = 1.0e-12


def render_ngspice_psrr_netlist(
    template_path: Path,
    cfg: OpampConfig,
) -> str:
    """Render an ngspice PSRR netlist with proper zero roll-off supply feedthrough."""
    text = template_path.read_text(encoding="utf-8")
    psrr_linear = max(cfg.psrr_linear, 1.0)
    wp_psrr = 2.0 * np.pi * cfg.psrr_pole_hz if cfg.psrr_pole_hz > 0.0 else 1.0e30
    rps_ohm = _RPS_REF_OHM
    cps_f = 1.0 / (wp_psrr * rps_ohm) if cfg.psrr_pole_hz > 0.0 else 1.0e-30
    wp_hf = 2.0 * np.pi * PSRR_HF_CLAMP_HZ
    chf_f = _CHF_REF_F
    rhf_ohm = 1.0 / (wp_hf * chf_f)
    psrr_inv = 1.0 / psrr_linear
    replacements = {
        "psrr_db": str(cfg.psrr_db),
        "psrr_pole_hz": _spectre_value(cfg.psrr_pole_hz),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "psrr_linear": _spectre_value(psrr_linear),
        "psrr_inv": _spectre_value(psrr_inv),
        "wp_psrr_rad_s": _spectre_value(wp_psrr),
        "rps_ohm": _spectre_value(rps_ohm),
        "cps_f": _spectre_value(cps_f),
        "rhf_ohm": _spectre_value(rhf_ohm),
        "chf_f": _spectre_value(chf_f),
    }
    for key, val in replacements.items():
        text = re.sub(
            rf"^\.param\s+{key}=.*$",
            f".param {key}={val}",
            text,
            flags=re.MULTILINE,
        )
    return (
        text.replace("PLACEHOLDER_PSRR_LINEAR", _spectre_value(psrr_linear))
        .replace("PLACEHOLDER_PSRR_INV", _spectre_value(psrr_inv))
        .replace("PLACEHOLDER_WP_PSRR", _spectre_value(wp_psrr))
        .replace("PLACEHOLDER_RPS", _spectre_value(rps_ohm))
        .replace("PLACEHOLDER_CPS", _spectre_value(cps_f))
        .replace("PLACEHOLDER_RHF", _spectre_value(rhf_ohm))
        .replace("PLACEHOLDER_CHF", _spectre_value(chf_f))
        .replace("PLACEHOLDER_DEC", str(cfg.sweep.points_per_decade))
        .replace("PLACEHOLDER_FSTART", _spectre_value(cfg.sweep.f_start_hz))
        .replace("PLACEHOLDER_FSTOP", _spectre_value(cfg.sweep.f_stop_hz))
    )


@dataclass(frozen=True)
class NgspicePsrrResult:
    """Artifacts from an ngspice PSRR run."""

    netlist_path: Path
    wrdata_path: Path
    log_path: Path
    csv_path: Path


def run_ngspice_psrr(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    template_name: str = "psrr.cir",
) -> NgspicePsrrResult:
    """Run ngspice PSRR AC and export supply-transfer data to CSV."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_psrr_netlist(template, cfg), encoding="utf-8")
    log_path = logs_dir / "ngspice_psrr.log"
    wrdata_path = ng_dir / "psrr.raw"
    csv_path = output_dir / "psrr.csv"

    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice PSRR failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)

    psrr_data = read_ngspice_psrr_wrdata(wrdata_path)
    transfer = psrr_data["magnitude"].astype(np.complex128)
    psrr_db = psrr_db_from_transfer(transfer)
    write_psrr_csv(csv_path, psrr_data["frequency_hz"], psrr_db)
    return NgspicePsrrResult(
        netlist_path=netlist_path,
        wrdata_path=wrdata_path,
        log_path=log_path,
        csv_path=csv_path,
    )


def ngspice_psrr_to_simulation_result(
    frequency_hz: NDArray[np.float64],
    magnitude: NDArray[np.float64],
) -> PsrrSimulationResult:
    """Build ``PsrrSimulationResult`` from ngspice ``vm(out)`` columns."""
    transfer = magnitude.astype(np.complex128)
    psrr_db = psrr_db_from_transfer(transfer)
    return PsrrSimulationResult(
        frequency_hz=frequency_hz,
        psrr_db=psrr_db,
        psrr_dc_db=float(psrr_db[0]),
    )


def simulate_psrr_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
) -> PsrrSimulationResult:
    """Run PSRR bench in ngspice and return supply-transfer data from wrdata."""
    artifacts = run_ngspice_psrr(cfg, output_dir)
    psrr_data = read_ngspice_psrr_wrdata(artifacts.wrdata_path)
    return ngspice_psrr_to_simulation_result(
        psrr_data["frequency_hz"],
        psrr_data["magnitude"],
    )


@dataclass(frozen=True)
class NgspiceNoiseResult:
    """Artifacts from an ngspice noise + AC run."""

    netlist_path: Path
    noise_wrdata_path: Path
    ac_wrdata_path: Path
    log_path: Path


def _boltzmann_kT_v2_per_hz() -> float:
    """Return ``4*k*T`` at 300 K in V²/Hz (for thermal resistor noise)."""
    return 4.0 * 1.380649e-23 * 300.0


def render_ngspice_noise_netlist(
    template_path: Path,
    cfg: OpampConfig,
    noise: OpampNoiseConfig,
) -> str:
    """Render ngspice open-loop noise netlist (``.noise`` + AC with FP2/FP3/FZ)."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp = dominant_pole_rad_s(cfg)
    clp_f = _CLP_REF_F
    rlp_ohm = 1.0 / (wp * clp_f)
    en_white = noise.en_white_v_per_sqrt_hz if noise.enabled else 0.0
    rn_white = (en_white * en_white) / _boltzmann_kT_v2_per_hz() if en_white > 0.0 else 1.0e-6
    fp2_block, fz_block, mid_node = _ngspice_fp2_fz_blocks(cfg, noiseless_r=True)
    fp3_block, out_node = _ngspice_fp3_block(cfg, mid_node, noiseless_r=True)
    replacements = {
        "a0_db": str(cfg.a0_db),
        "gbw_hz": _spectre_value(cfg.gbw_hz),
        "fp2_hz": _spectre_value(cfg.fp2_hz),
        "fp3_hz": _spectre_value(cfg.fp3_hz),
        "fz_hz": _spectre_value(cfg.fz_hz),
        "rin_ohm": _spectre_value(cfg.rin_ohm),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "en_white": _spectre_value(en_white),
        "a0_linear": _spectre_value(a0),
        "wp_rad_s": _spectre_value(wp),
        "rlp_ohm": _spectre_value(rlp_ohm),
        "clp_f": _spectre_value(clp_f),
        "rn_white": _spectre_value(rn_white),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_A0", _spectre_value(a0))
        .replace("PLACEHOLDER_WP", _spectre_value(wp))
        .replace("PLACEHOLDER_RLP", _spectre_value(rlp_ohm))
        .replace("PLACEHOLDER_CLP", _spectre_value(clp_f))
        .replace("PLACEHOLDER_RN", _spectre_value(rn_white))
        .replace("PLACEHOLDER_FP2_BLOCK", fp2_block)
        .replace("PLACEHOLDER_FZ_BLOCK", fz_block)
        .replace("PLACEHOLDER_FP3_BLOCK", fp3_block)
        .replace("PLACEHOLDER_OUT_NODE", out_node)
        .replace("PLACEHOLDER_DEC", str(cfg.sweep.points_per_decade))
        .replace("PLACEHOLDER_FSTART", _spectre_value(cfg.sweep.f_start_hz))
        .replace("PLACEHOLDER_FSTOP", _spectre_value(cfg.sweep.f_stop_hz))
    )


def _interp_gain_linear(
    frequency_hz: NDArray[np.float64],
    ac_frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Interpolate open-loop |A(f)| (linear) onto ``frequency_hz``."""
    log_f = np.log10(np.maximum(frequency_hz, 1.0e-30))
    log_ac = np.log10(np.maximum(ac_frequency_hz, 1.0e-30))
    gain_db_i = np.interp(log_f, log_ac, gain_db)
    return (10.0 ** (gain_db_i / 20.0)).astype(np.float64)


def ngspice_output_noise_spectrum(
    cfg: OpampConfig,
    noise: OpampNoiseConfig,
    *,
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
    ac_frequency_hz: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Build output-referred noise density from ngspice AC gain and noise parameters.

    ngspice ``.noise`` on this bench does not amplify input thermal noise through
    ideal VCVS elements; open-loop gain is taken from the companion AC analysis in
    the same netlist. Input-referred density follows ``OpampNoiseConfig`` (white +
    flicker), matching the Python macromodel in ``noise.py``.
    """
    _ = cfg
    if not noise.enabled:
        return np.zeros_like(frequency_hz, dtype=np.float64)
    a_mag = _interp_gain_linear(frequency_hz, ac_frequency_hz, gain_db)
    white = np.full_like(frequency_hz, noise.en_white_v_per_sqrt_hz, dtype=np.float64)
    flicker = flicker_voltage_density(frequency_hz, noise)
    en_in = np.sqrt(white**2 + flicker**2)
    return (en_in * a_mag).astype(np.float64)


def merge_engine_noise_spectrum(
    cfg: OpampConfig,
    noise: OpampNoiseConfig,
    *,
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
    ac_frequency_hz: NDArray[np.float64],
    native_onoise: NDArray[np.float64] | None = None,
    native_frequency_hz: NDArray[np.float64] | None = None,
) -> tuple[NDArray[np.float64], str]:
    """Merge native ``.noise`` output spectrum with AC-gain × ``OpampNoiseConfig``.

    When native output noise from SPICE is negligible (ideal VCVS / ``laplace_nd``
    benches), fall back to the AC-gain merge that matches the Python macromodel.
    """
    ac_merge = ngspice_output_noise_spectrum(
        cfg,
        noise,
        frequency_hz=frequency_hz,
        gain_db=gain_db,
        ac_frequency_hz=ac_frequency_hz,
    )
    if native_onoise is None or native_frequency_hz is None or not noise.enabled:
        return ac_merge, "ac_noise_merge"
    log_f = np.log10(np.maximum(frequency_hz.astype(np.float64), 1.0e-30))
    log_native = np.log10(np.maximum(native_frequency_hz.astype(np.float64), 1.0e-30))
    native_interp = np.interp(log_f, log_native, native_onoise.astype(np.float64))
    a_mag = _interp_gain_linear(frequency_hz, ac_frequency_hz, gain_db)
    white_out = noise.en_white_v_per_sqrt_hz * a_mag
    native_peak = float(np.nanmax(native_interp))
    white_peak = float(np.nanmax(white_out))
    if white_peak > 0.0 and 0.5 <= (native_peak / white_peak) <= 2.0:
        flicker = flicker_voltage_density(frequency_hz, noise)
        flicker_out = flicker * a_mag
        merged = np.sqrt(native_interp**2 + flicker_out**2).astype(np.float64)
        return merged, "native_noise_merge"
    return ac_merge, "ac_noise_merge"


def run_ngspice_noise(
    cfg: OpampConfig,
    noise: OpampNoiseConfig,
    output_dir: Path,
    *,
    template_name: str = "noise_open_loop.cir",
) -> NgspiceNoiseResult:
    """Run ngspice ``.noise`` and companion AC; export ``wrdata`` spectra."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    netlist_path = ng_dir / template_name
    netlist_path.write_text(
        render_ngspice_noise_netlist(template, cfg, noise),
        encoding="utf-8",
    )
    log_path = logs_dir / "ngspice_noise.log"
    noise_wrdata_path = ng_dir / "noise_spectrum.raw"
    ac_wrdata_path = ng_dir / "noise_ac.raw"

    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice noise failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not noise_wrdata_path.is_file():
        msg = f"ngspice did not produce {noise_wrdata_path}"
        raise RuntimeError(msg)
    if not ac_wrdata_path.is_file():
        msg = f"ngspice did not produce {ac_wrdata_path}"
        raise RuntimeError(msg)
    return NgspiceNoiseResult(
        netlist_path=netlist_path,
        noise_wrdata_path=noise_wrdata_path,
        ac_wrdata_path=ac_wrdata_path,
        log_path=log_path,
    )


def simulate_noise_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
    noise: OpampNoiseConfig,
) -> NoiseSimulationResult:
    """Run ngspice noise bench; merge native ``.noise`` with AC-gain spectrum."""
    artifacts = run_ngspice_noise(cfg, noise, output_dir)
    native = read_ngspice_noise_wrdata(artifacts.noise_wrdata_path)
    ac = read_ngspice_ac_wrdata(artifacts.ac_wrdata_path)
    frequency_hz = log_frequency_sweep(
        cfg.sweep.f_start_hz,
        cfg.sweep.f_stop_hz,
        cfg.sweep.points_per_decade,
    )
    spectrum, merge_source = merge_engine_noise_spectrum(
        cfg,
        noise,
        frequency_hz=frequency_hz,
        gain_db=ac["gain_db"],
        ac_frequency_hz=ac["frequency_hz"],
        native_onoise=native["onoise_v_per_sqrt_hz"],
        native_frequency_hz=native["frequency_hz"],
    )
    metrics = extract_noise_metrics(cfg, noise, frequency_hz, spectrum)
    return NoiseSimulationResult(
        frequency_hz=frequency_hz,
        noise_v_per_sqrt_hz=spectrum,
        metrics=metrics,
        source="ngspice_noise_merge" if merge_source != "native_noise_merge" else "ngspice_native_noise_merge",
    )


def render_ngspice_tia_netlist(
    template_path: Path,
    cfg: OpampConfig,
    tia: TiaConfig,
) -> str:
    """Render ngspice TIA AC netlist with multi-pole op-amp (FP2/FP3/FZ) and feedback network."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp = dominant_pole_rad_s(cfg)
    clp_f = _CLP_REF_F
    rlp_ohm = 1.0 / (wp * clp_f)
    cshunt_f = cfg.cin_f + tia.cs_f
    fp2_block, fz_block, mid_node = _ngspice_fp2_fz_blocks(cfg)
    fp3_block, out_node = _ngspice_fp3_block(cfg, mid_node)
    replacements = {
        "rf_ohm": _spectre_value(tia.rf_ohm),
        "cf_f": _spectre_value(tia.cf_f),
        "cs_f": _spectre_value(tia.cs_f),
        "a0_db": str(cfg.a0_db),
        "gbw_hz": _spectre_value(cfg.gbw_hz),
        "fp2_hz": _spectre_value(cfg.fp2_hz),
        "fp3_hz": _spectre_value(cfg.fp3_hz),
        "fz_hz": _spectre_value(cfg.fz_hz),
        "rin_ohm": _spectre_value(cfg.rin_ohm),
        "cin_f": _spectre_value(cfg.cin_f),
        "cshunt_f": _spectre_value(cshunt_f),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "cout_f": _spectre_value(cfg.cout_f),
        "a0_linear": _spectre_value(a0),
        "wp_rad_s": _spectre_value(wp),
        "rlp_ohm": _spectre_value(rlp_ohm),
        "clp_f": _spectre_value(clp_f),
        "f_start": _spectre_value(cfg.sweep.f_start_hz),
        "f_stop": _spectre_value(cfg.sweep.f_stop_hz),
        "dec": str(cfg.sweep.points_per_decade),
    }
    for key, val in replacements.items():
        text = re.sub(
            rf"^\.param\s+{key}=.*$",
            f".param {key}={val}",
            text,
            flags=re.MULTILINE,
        )
    return (
        text.replace("PLACEHOLDER_A0", _spectre_value(a0))
        .replace("PLACEHOLDER_WP", _spectre_value(wp))
        .replace("PLACEHOLDER_RLP", _spectre_value(rlp_ohm))
        .replace("PLACEHOLDER_CLP", _spectre_value(clp_f))
        .replace("PLACEHOLDER_FP2_BLOCK", fp2_block)
        .replace("PLACEHOLDER_FZ_BLOCK", fz_block)
        .replace("PLACEHOLDER_FP3_BLOCK", fp3_block)
        .replace("PLACEHOLDER_OUT_NODE", out_node)
    )


def run_ngspice_tia_ac(
    cfg: OpampConfig,
    tia: TiaConfig,
    output_dir: Path,
    *,
    template_name: str = "run_tia_ac.cir",
) -> Path:
    """Run ngspice TIA AC and export ``tia_zt.raw``."""
    if not tia.current_input:
        msg = "ngspice TIA bench supports current-input mode only; use --simulator python."
        raise ValueError(msg)
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_tia_netlist(template, cfg, tia), encoding="utf-8")
    log_path = logs_dir / "ngspice_tia_ac.log"
    wrdata_path = ng_dir / "tia_zt.raw"

    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice TIA AC failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)
    return wrdata_path


def simulate_tia_ac_ngspice(
    cfg: OpampConfig,
    tia: TiaConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
) -> TiaSimulationResult:
    """Run TIA AC in ngspice and return transimpedance curves."""
    _ = noise
    wrdata_path = run_ngspice_tia_ac(cfg, tia, output_dir)
    bode = read_ngspice_ac_wrdata(wrdata_path)
    return bode_to_tia_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def render_ngspice_gm_netlist(
    template_path: Path,
    gm_cfg: GmConfig,
    *,
    sweep: BenchSweepConfig | None = None,
) -> str:
    """Render ngspice Gm loaded AC netlist."""
    text = template_path.read_text(encoding="utf-8")
    bench = sweep or BenchSweepConfig()
    replacements = {
        "gm_s": _spectre_value(gm_cfg.gm_s),
        "rout_ohm": _spectre_value(gm_cfg.rout_ohm),
        "cout_f": _spectre_value(gm_cfg.cout_f),
        "f_start": _spectre_value(bench.f_start_hz),
        "f_stop": _spectre_value(bench.f_stop_hz),
        "dec": str(bench.points_per_decade),
    }
    for key, val in replacements.items():
        text = re.sub(
            rf"^\.param\s+{key}=.*$",
            f".param {key}={val}",
            text,
            flags=re.MULTILINE,
        )
    return text


def run_ngspice_gm_ac(
    gm_cfg: GmConfig,
    output_dir: Path,
    *,
    sweep: BenchSweepConfig | None = None,
    template_name: str = "run_gm_ac.cir",
) -> Path:
    """Run ngspice Gm AC and export ``gm_ac_bode.raw``."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    netlist_path = ng_dir / template_name
    netlist_path.write_text(
        render_ngspice_gm_netlist(template, gm_cfg, sweep=sweep),
        encoding="utf-8",
    )
    log_path = logs_dir / "ngspice_gm_ac.log"
    wrdata_path = ng_dir / "gm_ac_bode.raw"

    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice Gm AC failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)
    return wrdata_path


def simulate_gm_ac_ngspice(
    gm_cfg: GmConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
    *,
    sweep: BenchSweepConfig | None = None,
) -> GmAcSimulationResult:
    """Run Gm loaded AC in ngspice and return Bode data."""
    _ = noise
    wrdata_path = run_ngspice_gm_ac(gm_cfg, output_dir, sweep=sweep)
    bode = read_ngspice_ac_wrdata(wrdata_path)
    return bode_to_gm_result(
        gm_cfg,
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def render_ngspice_slew_netlist(
    template_path: Path,
    cfg: OpampConfig,
    *,
    step_v: float,
    duration_s: float,
    dt_s: float,
    wrdata_name: str,
) -> str:
    """Render ngspice unity-gain follower slew transient netlist."""
    gm = 2.0 * math.pi * cfg.gbw_hz
    slew_pos = abs(cfg.slew_pos_vps)
    slew_neg_mag = abs(cfg.slew_neg_vps)
    slew_neg = -slew_neg_mag
    if slew_pos >= 1.0e15 and slew_neg_mag >= 1.0e15:
        bs_expr = f"{_spectre_value(gm)}*(V(vin)-V(n))"
    else:
        vsat_pos = max(slew_pos / gm, 1.0e-6)
        vsat_neg = max(slew_neg_mag / gm, 1.0e-6)
        if math.isclose(slew_pos, slew_neg_mag, rel_tol=1.0e-9):
            bs_expr = f"{_spectre_value(slew_pos)}*tanh((V(vin)-V(n))/{_spectre_value(vsat_pos)})"
        else:
            bs_expr = (
                f"(V(vin)-V(n) >= 0) ? "
                f"({_spectre_value(slew_pos)}*tanh((V(vin)-V(n))/{_spectre_value(vsat_pos)})) : "
                f"({_spectre_value(slew_neg_mag)}*tanh((V(vin)-V(n))/{_spectre_value(vsat_neg)}))"
            )
    return (
        template_path.read_text(encoding="utf-8")
        .replace("PLACEHOLDER_VCM", _spectre_value(cfg.vcm_v))
        .replace("PLACEHOLDER_STEP", _spectre_value(step_v))
        .replace("PLACEHOLDER_GBW", _spectre_value(cfg.gbw_hz))
        .replace("PLACEHOLDER_SLEW_POS", _spectre_value(slew_pos))
        .replace("PLACEHOLDER_SLEW_NEG", _spectre_value(slew_neg))
        .replace("PLACEHOLDER_VSW_HIGH", _spectre_value(cfg.vswing_high_v))
        .replace("PLACEHOLDER_VSW_LOW", _spectre_value(cfg.vswing_low_v))
        .replace("PLACEHOLDER_TSTOP", _spectre_value(duration_s))
        .replace("PLACEHOLDER_TSTEP", _spectre_value(dt_s))
        .replace("PLACEHOLDER_GM", _spectre_value(gm))
        .replace("PLACEHOLDER_BS_EXPR", bs_expr)
        .replace("PLACEHOLDER_WRDATA", wrdata_name)
    )


def run_ngspice_slew_step(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    step_v: float,
    duration_s: float,
    dt_s: float,
    wrdata_name: str,
    template_name: str = "slew_follower.cir",
) -> Path:
    """Run one ngspice slew step transient and export ``wrdata``."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / f"{wrdata_name.replace('.raw', '')}.cir"
    netlist_path.write_text(
        render_ngspice_slew_netlist(
            template,
            cfg,
            step_v=step_v,
            duration_s=duration_s,
            dt_s=dt_s,
            wrdata_name=wrdata_name,
        ),
        encoding="utf-8",
    )
    wrdata_path = ng_dir / wrdata_name
    log_path = logs_dir / f"ngspice_{wrdata_name.replace('.raw', '')}.log"
    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice slew TRAN failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)
    return wrdata_path


def _tran_step_from_wrdata(wrdata_path: Path) -> TranStepResult:
    """Build a ``TranStepResult`` from ngspice slew ``wrdata``."""
    data = read_ngspice_tran_wrdata(wrdata_path)
    vout = data["signal_v"]
    zeros = np.zeros_like(vout, dtype=np.float64)
    return TranStepResult(
        time_s=data["time_s"],
        vout_v=vout,
        vout_clean_v=vout,
        noise_v=zeros,
    )


def simulate_slew_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    step_v: float = 0.8,
    duration_s: float = 2.0e-6,
    dt_s: float = 1.0e-9,
    noise: OpampNoiseConfig | None = None,
) -> tuple[SlewMetrics, TranStepResult, TranStepResult]:
    """Run positive/negative slew steps in ngspice and extract slew rates."""
    pos_path = run_ngspice_slew_step(
        cfg,
        output_dir,
        step_v=step_v,
        duration_s=duration_s,
        dt_s=dt_s,
        wrdata_name="slew_pos.raw",
    )
    neg_path = run_ngspice_slew_step(
        cfg,
        output_dir,
        step_v=-step_v,
        duration_s=duration_s,
        dt_s=dt_s,
        wrdata_name="slew_neg.raw",
    )
    pos = overlay_transient_noise_on_step(_tran_step_from_wrdata(pos_path), cfg, noise)
    neg = overlay_transient_noise_on_step(_tran_step_from_wrdata(neg_path), cfg, noise)
    vfinal_pos = float(
        np.clip(cfg.vcm_v + step_v, cfg.vswing_low_v, cfg.vswing_high_v)
    )
    vfinal_neg = float(
        np.clip(cfg.vcm_v - step_v, cfg.vswing_low_v, cfg.vswing_high_v)
    )
    sr_pos, _ = extract_slew_rate(pos["time_s"], pos["vout_clean_v"], vfinal_pos)
    _, sr_neg = extract_slew_rate(neg["time_s"], neg["vout_clean_v"], vfinal_neg)
    metrics = SlewMetrics(
        slew_pos_vps=float(sr_pos),
        slew_neg_vps=float(sr_neg),
    )
    return metrics, pos, neg


def render_ngspice_thd_netlist(
    template_path: Path,
    cfg: OpampConfig,
    *,
    amplitude_v: float,
    freq_hz: float,
    cycles: float,
    dt_s: float,
    wrdata_name: str,
) -> str:
    """Render ngspice open-loop THD transient netlist."""
    duration_s = cycles / freq_hz
    return (
        template_path.read_text(encoding="utf-8")
        .replace("PLACEHOLDER_VCM", _spectre_value(cfg.vcm_v))
        .replace("PLACEHOLDER_AMP", _spectre_value(amplitude_v))
        .replace("PLACEHOLDER_FREQ", _spectre_value(freq_hz))
        .replace("PLACEHOLDER_A0", _spectre_value(max(cfg.a0_linear, 1.0)))
        .replace("PLACEHOLDER_A2", _spectre_value(cfg.nl_a2))
        .replace("PLACEHOLDER_A3", _spectre_value(cfg.nl_a3))
        .replace("PLACEHOLDER_TSTOP", _spectre_value(duration_s))
        .replace("PLACEHOLDER_TSTEP", _spectre_value(dt_s))
        .replace("PLACEHOLDER_WRDATA", wrdata_name)
    )


def run_ngspice_thd(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    amplitude_v: float,
    freq_hz: float,
    cycles: float,
    dt_s: float,
    template_name: str = "thd_open_loop.cir",
) -> Path:
    """Run ngspice THD transient and export waveform ``wrdata``."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(
        render_ngspice_thd_netlist(
            template,
            cfg,
            amplitude_v=amplitude_v,
            freq_hz=freq_hz,
            cycles=cycles,
            dt_s=dt_s,
            wrdata_name="thd_waveform.raw",
        ),
        encoding="utf-8",
    )
    wrdata_path = ng_dir / "thd_waveform.raw"
    log_path = logs_dir / "ngspice_thd.log"
    executable = find_ngspice_executable()
    completed = subprocess.run(
        [executable, "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        msg = f"ngspice THD TRAN failed with code {completed.returncode}; see {log_path}"
        raise RuntimeError(msg)
    if not wrdata_path.is_file():
        msg = f"ngspice did not produce {wrdata_path}"
        raise RuntimeError(msg)
    return wrdata_path


def simulate_thd_ngspice(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    amplitude_v: float,
    freq_hz: float,
    cycles: float,
    dt_s: float,
    ideal_flag: bool = False,
    noise: OpampNoiseConfig | None = None,
) -> tuple[TranSineResult, ThdMetrics | None]:
    """Run ngspice THD transient and compute distortion metrics from ``wrdata``."""
    wrdata_path = run_ngspice_thd(
        cfg,
        output_dir,
        amplitude_v=amplitude_v,
        freq_hz=freq_hz,
        cycles=cycles,
        dt_s=dt_s,
    )
    data = read_ngspice_tran_wrdata(wrdata_path)
    zeros = np.zeros_like(data["signal_v"], dtype=np.float64)
    sine = TranSineResult(
        time_s=data["time_s"],
        vout_v=data["signal_v"],
        vout_clean_v=data["signal_v"],
        noise_v=zeros,
    )
    sine = overlay_transient_noise_on_sine(
        sine,
        cfg,
        noise,
        amplitude_v=amplitude_v,
        freq_hz=freq_hz,
    )
    thd = None if is_thd_ideal(cfg, ideal_flag=ideal_flag) else compute_thd(
        sine["time_s"],
        sine["vout_v"],
        freq_hz,
    )
    return sine, thd


# --- Reference Buffer (v0.5.0) ---


_REFBUF_CDOM_F = 1.0e-9


def _ngspice_refbuf_common_blocks(cfg: RefBufConfig) -> tuple[str, str, str]:
    """Return ``(fp2_block, p2_node, load_block)`` for ngspice RefBuf decks."""
    if cfg.fp2_hz > 0.0:
        wp2 = 2.0 * math.pi * cfg.fp2_hz
        r_fp2 = 1.0 / (wp2 * _REFBUF_CDOM_F)
        fp2_block = (
            "E_fp2buf n_p2_in 0 n_dom 0 1\n"
            f"R_fp2 n_p2_in n_p2 {_spectre_value(r_fp2)}\n"
            f"C_fp2 n_p2 0 {_spectre_value(_REFBUF_CDOM_F)}"
        )
        p2_node = "n_p2"
    else:
        fp2_block = "* fp2 bypassed"
        p2_node = "n_dom"

    if cfg.cload_f > 0.0:
        if cfg.esr_ohm > 0.0:
            load_block = (
                f"R_esr vout n_esr {_spectre_value(cfg.esr_ohm)}\n"
                f"C_load n_esr 0 {_spectre_value(cfg.cload_f)}"
            )
        else:
            load_block = f"C_load vout 0 {_spectre_value(cfg.cload_f)}"
    else:
        load_block = "* no external capacitive load"
    return fp2_block, p2_node, load_block


def render_ngspice_refbuf_zout_netlist(
    template_path: Path,
    cfg: RefBufConfig,
) -> str:
    """Render ngspice Reference Buffer closed-loop Zout(f) netlist."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp = 2.0 * math.pi * cfg.gbw_hz / a0
    gm_dom = _REFBUF_CDOM_F * 2.0 * math.pi * cfg.gbw_hz
    r_dom = 1.0 / (wp * _REFBUF_CDOM_F)
    fp2_block, p2_node, load_block = _ngspice_refbuf_common_blocks(cfg)
    replacements = {
        "vref_v": _spectre_value(cfg.vref_v),
        "a0_db": _spectre_value(cfg.a0_db),
        "gbw_hz": _spectre_value(cfg.gbw_hz),
        "rout_ol_ohm": _spectre_value(max(cfg.rout_ol_ohm, 1.0e-6)),
        "cload_f": _spectre_value(cfg.cload_f),
        "esr_ohm": _spectre_value(cfg.esr_ohm),
        "c_dom": _spectre_value(_REFBUF_CDOM_F),
        "gm_dom": _spectre_value(gm_dom),
        "r_dom": _spectre_value(r_dom),
        "f_start": _spectre_value(cfg.sweep.f_start_hz),
        "f_stop": _spectre_value(cfg.sweep.f_stop_hz),
        "dec": str(cfg.sweep.points_per_decade),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_GM_DOM", _spectre_value(gm_dom))
        .replace("PLACEHOLDER_R_DOM", _spectre_value(r_dom))
        .replace("PLACEHOLDER_FP2_BLOCK", fp2_block)
        .replace("PLACEHOLDER_P2_NODE", p2_node)
        .replace("PLACEHOLDER_LOAD_BLOCK", load_block)
    )


def render_ngspice_refbuf_kickback_netlist(
    template_path: Path,
    cfg: RefBufConfig,
) -> str:
    """Render ngspice Reference Buffer SAR kickback transient netlist."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp = 2.0 * math.pi * cfg.gbw_hz / a0
    gm_rad = 2.0 * math.pi * cfg.gbw_hz
    gm_dom = _REFBUF_CDOM_F * gm_rad
    r_dom = 1.0 / (wp * _REFBUF_CDOM_F)
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    v_in_dc = cfg.vref_v + cfg.vos_v + cfg.vos_tc_v_per_c * dt_c
    fp2_block, p2_node, load_block = _ngspice_refbuf_common_blocks(cfg)

    if cfg.slew_vps > 0.0:
        vsat = max(cfg.slew_vps / gm_rad, 1.0e-6)
        dom_driver = (
            f"B_dom 0 n_dom I = {_spectre_value(_REFBUF_CDOM_F * cfg.slew_vps)} "
            f"* tanh((V(vref_in) - V(vout)) / {_spectre_value(vsat)})"
        )
    else:
        dom_driver = "G_dom 0 n_dom vref_in vout {gm_dom}"

    r_ol = max(cfg.rout_ol_ohm, 1.0e-6)
    if cfg.isc_a > 0.0:
        rout_block = (
            f"B_rout n_int vout I = {_spectre_value(cfg.isc_a)} "
            f"* tanh(V(n_int, vout) / {_spectre_value(r_ol * cfg.isc_a)})"
        )
    else:
        rout_block = "R_ol n_int vout {rout_ol_ohm}"

    t_edge = max(cfg.t_edge_s, 1.0e-12)
    if cfg.kick_mode == "step":
        t_pw = max(cfg.duration_s * 4.0, 1.0)
    else:
        t_pw = max(cfg.t_kick_s - t_edge, 0.0)
    t_per = max(cfg.duration_s * 4.0, 2.0 * t_pw + 1.0)

    replacements = {
        "v_in_dc": _spectre_value(v_in_dc),
        "rout_ol_ohm": _spectre_value(r_ol),
        "cload_f": _spectre_value(cfg.cload_f),
        "esr_ohm": _spectre_value(cfg.esr_ohm),
        "c_dom": _spectre_value(_REFBUF_CDOM_F),
        "gm_dom": _spectre_value(gm_dom),
        "r_dom": _spectre_value(r_dom),
        "i_peak": _spectre_value(cfg.i_kick_peak_a),
        "t_delay": _spectre_value(cfg.t_delay_s),
        "t_edge": _spectre_value(t_edge),
        "t_pw": _spectre_value(t_pw),
        "t_per": _spectre_value(t_per),
        "tstep": _spectre_value(cfg.dt_s),
        "tstop": _spectre_value(cfg.duration_s),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_GM_DOM", _spectre_value(gm_dom))
        .replace("PLACEHOLDER_R_DOM", _spectre_value(r_dom))
        .replace("PLACEHOLDER_I_PEAK", _spectre_value(cfg.i_kick_peak_a))
        .replace("PLACEHOLDER_T_DELAY", _spectre_value(cfg.t_delay_s))
        .replace("PLACEHOLDER_T_EDGE", _spectre_value(t_edge))
        .replace("PLACEHOLDER_T_PW", _spectre_value(t_pw))
        .replace("PLACEHOLDER_T_PER", _spectre_value(t_per))
        .replace("PLACEHOLDER_TSTEP", _spectre_value(cfg.dt_s))
        .replace("PLACEHOLDER_TSTOP", _spectre_value(cfg.duration_s))
        .replace("PLACEHOLDER_DOM_DRIVER", dom_driver)
        .replace("PLACEHOLDER_ROUT_BLOCK", rout_block)
        .replace("PLACEHOLDER_FP2_BLOCK", fp2_block)
        .replace("PLACEHOLDER_P2_NODE", p2_node)
        .replace("PLACEHOLDER_LOAD_BLOCK", load_block)
    )


def simulate_refbuf_zout_ngspice(
    cfg: RefBufConfig,
    output_dir: Path,
    *,
    template_name: str = "refbuf_zout.cir",
) -> RefBufZoutResult:
    """Run Reference Buffer Zout(f) AC bench in ngspice with local peak refinement."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_refbuf_zout_netlist(template, cfg), encoding="utf-8")
    wrdata_path = ng_dir / "refbuf_zout.raw"
    log_path = logs_dir / "ngspice_refbuf_zout.log"
    completed = subprocess.run(
        [find_ngspice_executable(), "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0 or not wrdata_path.is_file():
        msg = f"ngspice refbuf Zout failed (rc={completed.returncode}); see {log_path}"
        raise RuntimeError(msg)
    bode = read_ngspice_ac_wrdata(wrdata_path)
    freq = bode["frequency_hz"]
    gain_db = bode["gain_db"]
    phase_deg = bode["phase_deg"]

    window = refbuf_peak_refinement_window(freq, np.power(10.0, gain_db / 20.0))
    if window is not None:
        f_lo, f_hi, dec_fine = window
        fine_cfg = replace(
            cfg,
            sweep=BenchSweepConfig(
                f_start_hz=f_lo,
                f_stop_hz=f_hi,
                points_per_decade=dec_fine,
            ),
        )
        fine_netlist = ng_dir / "refbuf_zout_fine.cir"
        fine_raw = ng_dir / "refbuf_zout_fine.raw"
        fine_text = render_ngspice_refbuf_zout_netlist(template, fine_cfg).replace(
            "wrdata refbuf_zout.raw",
            "wrdata refbuf_zout_fine.raw",
        )
        fine_netlist.write_text(fine_text, encoding="utf-8")
        fine_log = logs_dir / "ngspice_refbuf_zout_fine.log"
        fine_completed = subprocess.run(
            [find_ngspice_executable(), "-b", fine_netlist.name],
            cwd=ng_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        fine_log.write_text(fine_completed.stdout + fine_completed.stderr, encoding="utf-8")
        if fine_completed.returncode != 0 or not fine_raw.is_file():
            msg = (
                f"ngspice refbuf Zout fine pass failed (rc={fine_completed.returncode}); "
                f"see {fine_log}"
            )
            raise RuntimeError(msg)
        fine_bode = read_ngspice_ac_wrdata(fine_raw)
        freq, gain_db, phase_deg = merge_refbuf_zout_sweeps(
            freq,
            gain_db,
            phase_deg,
            fine_bode["frequency_hz"],
            fine_bode["gain_db"],
            fine_bode["phase_deg"],
        )

    return zout_from_ac_bode(cfg, freq, gain_db, phase_deg)


def simulate_refbuf_kickback_ngspice(
    cfg: RefBufConfig,
    output_dir: Path,
    *,
    template_name: str = "refbuf_kickback.cir",
) -> RefBufKickbackResult:
    """Run Reference Buffer SAR kickback recovery transient in ngspice."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(
        render_ngspice_refbuf_kickback_netlist(template, cfg),
        encoding="utf-8",
    )
    wrdata_path = ng_dir / "refbuf_kickback.raw"
    log_path = logs_dir / "ngspice_refbuf_kickback.log"
    completed = subprocess.run(
        [find_ngspice_executable(), "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0 or not wrdata_path.is_file():
        msg = f"ngspice refbuf kickback failed (rc={completed.returncode}); see {log_path}"
        raise RuntimeError(msg)
    tran = read_ngspice_tran_wrdata(wrdata_path)
    return kickback_from_tran(cfg, tran["time_s"], tran["signal_v"])


def simulate_refbuf_ngspice(
    cfg: RefBufConfig,
    output_dir: Path,
) -> RefBufSimulationResult:
    """Run both Reference Buffer Zout(f) and kickback benches in ngspice."""
    return RefBufSimulationResult(
        zout=simulate_refbuf_zout_ngspice(cfg, output_dir),
        kickback=simulate_refbuf_kickback_ngspice(cfg, output_dir),
    )


# --- Instrumentation Amplifier / PGA (v0.5.0) ---


_INAMP_CDOM_F = 1.0e-9


def _ngspice_inamp_common_blocks(
    cfg: InAmpConfig,
    *,
    noiseless: bool = False,
) -> dict[str, str]:
    """Build reusable ngspice netlist blocks for 3-opamp InAmp benches."""
    ns = " noisy=0" if noiseless else ""
    in_lines: list[str] = []
    if cfg.rsource_ohm > 0.0:
        in_lines.append(f"RS_P src_p inp {_spectre_value(cfg.rsource_ohm)}{ns}")
        in_lines.append(f"RS_N src_n inn {_spectre_value(cfg.rsource_ohm)}{ns}")
    else:
        in_lines.append("E_rsp inp 0 src_p 0 1")
        in_lines.append("E_rsn inn 0 src_n 0 1")

    if cfg.rin_diff_ohm > 0.0:
        in_lines.append(f"R_ID inp inn {_spectre_value(cfg.rin_diff_ohm)}{ns}")
    if cfg.cin_diff_f > 0.0:
        in_lines.append(f"C_ID inp inn {_spectre_value(cfg.cin_diff_f)}")
    if cfg.rcm_ohm > 0.0:
        in_lines.append(f"R_CMP inp 0 {_spectre_value(cfg.rcm_p_ohm)}{ns}")
        in_lines.append(f"R_CMN inn 0 {_spectre_value(cfg.rcm_n_ohm)}{ns}")
    if cfg.ccm_f > 0.0:
        if cfg.ccm_p_f > 0.0:
            in_lines.append(f"C_CMP inp 0 {_spectre_value(cfg.ccm_p_f)}")
        if cfg.ccm_n_f > 0.0:
            in_lines.append(f"C_CMN inn 0 {_spectre_value(cfg.ccm_n_f)}")

    rg = cfg.effective_rg_ohm
    if math.isfinite(rg) and rg > 0.0:
        rg_block = f"RG rg1 rg2 {_spectre_value(rg)}{ns}"
    else:
        rg_block = "* RG open (G=1)"

    wp_hf = 2.0 * math.pi * INAMP_CMRR_HF_CLAMP_HZ
    chf_f = _CHF_REF_F
    rhf_ohm = 1.0 / (wp_hf * chf_f)
    cm_lines = [
        f"R_cmhf n_cm_in n_cmhf {_spectre_value(rhf_ohm)}{ns}",
        f"C_cmhf n_cmhf 0 {_spectre_value(chf_f)}",
    ]
    if cfg.cmrr_pole_hz > 0.0:
        wp_cmrr = 2.0 * math.pi * cfg.cmrr_pole_hz
        rcm_z = _RPS_REF_OHM
        ccm_z = 1.0 / (wp_cmrr * rcm_z)
        cm_lines.extend(
            [
                "E_cmzbuf n_cmz 0 n_cmhf 0 1",
                f"R_cmz n_cmz n_cmsum {_spectre_value(rcm_z)}{ns}",
                f"C_cmz n_cmz n_cmsum {_spectre_value(ccm_z)}",
                "V_cmsense n_cmsum 0 DC 0",
                f"H_cmout n_cmfilt 0 V_cmsense {_spectre_value(rcm_z)}",
            ]
        )
    else:
        cm_lines.append("E_cmout n_cmfilt 0 n_cmhf 0 1")

    if cfg.stage2_bw_hz > 0.0:
        wp_s2 = 2.0 * math.pi * cfg.stage2_bw_hz
        r_s2 = 1.0 / (wp_s2 * _INAMP_CDOM_F)
        s2_block = (
            f"R_s2 n_s2_in n_s2_p {_spectre_value(r_s2)}{ns}\n"
            f"C_s2 n_s2_p 0 {_spectre_value(_INAMP_CDOM_F)}"
        )
        s2_out = "n_s2_p"
    else:
        s2_block = "* stage-2 pole bypassed"
        s2_out = "n_s2_in"

    return {
        "input_block": "\n".join(in_lines),
        "rg_block": rg_block,
        "cmrr_filter_block": "\n".join(cm_lines),
        "s2_pole_block": s2_block,
        "s2_out": s2_out,
    }


def render_ngspice_inamp_ac_netlist(
    template_path: Path,
    cfg: InAmpConfig,
) -> str:
    """Render ngspice InAmp differential or common-mode AC netlist."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp1 = 2.0 * math.pi * cfg.gbw_hz / a0
    gm1 = _INAMP_CDOM_F * 2.0 * math.pi * cfg.gbw_hz
    r_p1 = 1.0 / (wp1 * _INAMP_CDOM_F)
    cmrr_g1_inv = 1.0 / max(cfg.cmrr_g1_linear, 1.0) if cfg.cmrr_g1_db > 0.0 else 0.0
    cmrr_max_inv = (
        1.0 / max(cfg.cmrr_max_linear, 1.0) if math.isfinite(cfg.cmrr_max_linear) else 0.0
    )
    gain_err_mult = 1.0 + cfg.gain_error_fraction
    blocks = _ngspice_inamp_common_blocks(cfg, noiseless=False)

    replacements = {
        "rf_ohm": _spectre_value(cfg.rf_ohm),
        "gain_err_mult": _spectre_value(gain_err_mult),
        "c_dom": _spectre_value(_INAMP_CDOM_F),
        "gm1": _spectre_value(gm1),
        "r_p1": _spectre_value(r_p1),
        "cmrr_g1_inv": _spectre_value(cmrr_g1_inv),
        "cmrr_max_inv": _spectre_value(cmrr_max_inv),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "cout_f": _spectre_value(cfg.cout_f),
        "f_start": _spectre_value(cfg.sweep.f_start_hz),
        "f_stop": _spectre_value(cfg.sweep.f_stop_hz),
        "dec": str(cfg.sweep.points_per_decade),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_GM1", _spectre_value(gm1))
        .replace("PLACEHOLDER_R_P1", _spectre_value(r_p1))
        .replace("PLACEHOLDER_CMRR_G1_INV", _spectre_value(cmrr_g1_inv))
        .replace("PLACEHOLDER_CMRR_MAX_INV", _spectre_value(cmrr_max_inv))
        .replace("PLACEHOLDER_INPUT_BLOCK", blocks["input_block"])
        .replace("PLACEHOLDER_CMRR_FILTER_BLOCK", blocks["cmrr_filter_block"])
        .replace("PLACEHOLDER_RG_BLOCK", blocks["rg_block"])
        .replace("PLACEHOLDER_S2_POLE_BLOCK", blocks["s2_pole_block"])
        .replace("PLACEHOLDER_S2_OUT", blocks["s2_out"])
    )


def render_ngspice_inamp_noise_netlist(
    template_path: Path,
    cfg: InAmpConfig,
) -> str:
    """Render ngspice InAmp dual-stage native thermal ``.noise`` + AC netlist."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp1 = 2.0 * math.pi * cfg.gbw_hz / a0
    gm1 = _INAMP_CDOM_F * 2.0 * math.pi * cfg.gbw_hz
    r_p1 = 1.0 / (wp1 * _INAMP_CDOM_F)
    cmrr_g1_inv = 1.0 / max(cfg.cmrr_g1_linear, 1.0) if cfg.cmrr_g1_db > 0.0 else 0.0
    cmrr_max_inv = (
        1.0 / max(cfg.cmrr_max_linear, 1.0) if math.isfinite(cfg.cmrr_max_linear) else 0.0
    )
    gain_err_mult = 1.0 + cfg.gain_error_fraction
    k_t4 = 4.0 * 1.380649e-23 * 300.0
    rn_in = (
        (cfg.en_in_white_v_per_sqrt_hz ** 2) / k_t4
        if cfg.en_in_white_v_per_sqrt_hz > 0.0
        else 1.0e-12
    )
    rn_out = (
        (cfg.en_out_white_v_per_sqrt_hz ** 2) / k_t4
        if cfg.en_out_white_v_per_sqrt_hz > 0.0
        else 1.0e-12
    )
    g_in_curr = (
        cfg.in_white_a_per_sqrt_hz / math.sqrt(k_t4)
        if cfg.in_white_a_per_sqrt_hz > 0.0
        else 0.0
    )
    blocks = _ngspice_inamp_common_blocks(cfg, noiseless=True)

    replacements = {
        "rf_ohm": _spectre_value(cfg.rf_ohm),
        "gain_err_mult": _spectre_value(gain_err_mult),
        "c_dom": _spectre_value(_INAMP_CDOM_F),
        "gm1": _spectre_value(gm1),
        "r_p1": _spectre_value(r_p1),
        "cmrr_g1_inv": _spectre_value(cmrr_g1_inv),
        "cmrr_max_inv": _spectre_value(cmrr_max_inv),
        "rn_in_white": _spectre_value(rn_in),
        "rn_out_white": _spectre_value(rn_out),
        "g_in_curr": _spectre_value(g_in_curr),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
        "cout_f": _spectre_value(cfg.cout_f),
        "f_start": _spectre_value(cfg.sweep.f_start_hz),
        "f_stop": _spectre_value(cfg.sweep.f_stop_hz),
        "dec": str(cfg.sweep.points_per_decade),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_GM1", _spectre_value(gm1))
        .replace("PLACEHOLDER_R_P1", _spectre_value(r_p1))
        .replace("PLACEHOLDER_CMRR_G1_INV", _spectre_value(cmrr_g1_inv))
        .replace("PLACEHOLDER_CMRR_MAX_INV", _spectre_value(cmrr_max_inv))
        .replace("PLACEHOLDER_RN_IN", _spectre_value(rn_in))
        .replace("PLACEHOLDER_RN_OUT", _spectre_value(rn_out))
        .replace("PLACEHOLDER_G_IN_CURR", _spectre_value(g_in_curr))
        .replace("PLACEHOLDER_INPUT_BLOCK_NOISELESS", blocks["input_block"])
        .replace("PLACEHOLDER_CMRR_FILTER_BLOCK_NOISELESS", blocks["cmrr_filter_block"])
        .replace("PLACEHOLDER_RG_BLOCK_NOISELESS", blocks["rg_block"])
        .replace("PLACEHOLDER_S2_POLE_BLOCK_NOISELESS", blocks["s2_pole_block"])
        .replace("PLACEHOLDER_S2_OUT", blocks["s2_out"])
    )


def render_ngspice_inamp_switch_netlist(
    template_path: Path,
    cfg: InAmpConfig,
) -> str:
    """Render ngspice InAmp/PGA gain-switch transient netlist."""
    text = template_path.read_text(encoding="utf-8")
    a0 = max(cfg.a0_linear, 1.0)
    wp1 = 2.0 * math.pi * cfg.gbw_hz / a0
    gm1 = _INAMP_CDOM_F * 2.0 * math.pi * cfg.gbw_hz
    r_p1 = 1.0 / (wp1 * _INAMP_CDOM_F)
    gain_err_mult = 1.0 + cfg.gain_error_fraction
    dt_c = (cfg.temp_c - cfg.tnom_c) if cfg.enable_temp_drift else 0.0
    vos_in_eff = cfg.vos_in_v + cfg.vos_in_tc_v_per_c * dt_c
    vos_out_eff = cfg.vos_out_v + cfg.vos_out_tc_v_per_c * dt_c
    g_rg_init = (cfg.g_switch_init - 1.0) / (2.0 * cfg.rf_ohm)
    g_rg_final = (cfg.g_switch_final - 1.0) / (2.0 * cfg.rf_ohm)
    g_rg_delta = g_rg_final - g_rg_init
    t_pw = max(cfg.switch_duration_s * 4.0, 1.0)
    t_per = t_pw * 2.0
    blocks = _ngspice_inamp_common_blocks(cfg, noiseless=False)

    replacements = {
        "rf_ohm": _spectre_value(cfg.rf_ohm),
        "gain_err_mult": _spectre_value(gain_err_mult),
        "c_dom": _spectre_value(_INAMP_CDOM_F),
        "gm1": _spectre_value(gm1),
        "r_p1": _spectre_value(r_p1),
        "vref_v": _spectre_value(cfg.vref_v),
        "vdiff_p": _spectre_value(cfg.vcm_v + 0.5 * cfg.vdiff_switch_v),
        "vdiff_n": _spectre_value(cfg.vcm_v - 0.5 * cfg.vdiff_switch_v),
        "vos_in_eff": _spectre_value(vos_in_eff),
        "vos_out_eff": _spectre_value(vos_out_eff),
        "g_rg_init": _spectre_value(g_rg_init),
        "g_rg_delta": _spectre_value(g_rg_delta),
        "t_sw": _spectre_value(cfg.switch_time_s),
        "t_edge": _spectre_value(max(cfg.switch_edge_s, 1.0e-12)),
        "t_pw": _spectre_value(t_pw),
        "t_per": _spectre_value(t_per),
        "tstep": _spectre_value(cfg.switch_dt_s),
        "tstop": _spectre_value(cfg.switch_duration_s),
        "rout_ohm": _spectre_value(cfg.rout_ohm),
    }
    text = _apply_ngspice_param_replacements(text, replacements)
    return (
        text.replace("PLACEHOLDER_GM1", _spectre_value(gm1))
        .replace("PLACEHOLDER_R_P1", _spectre_value(r_p1))
        .replace("PLACEHOLDER_VREF", _spectre_value(cfg.vref_v))
        .replace("PLACEHOLDER_VDIFF_P", _spectre_value(cfg.vcm_v + 0.5 * cfg.vdiff_switch_v))
        .replace("PLACEHOLDER_VDIFF_N", _spectre_value(cfg.vcm_v - 0.5 * cfg.vdiff_switch_v))
        .replace("PLACEHOLDER_VOS_IN", _spectre_value(vos_in_eff))
        .replace("PLACEHOLDER_VOS_OUT", _spectre_value(vos_out_eff))
        .replace("PLACEHOLDER_G_RG_INIT", _spectre_value(g_rg_init))
        .replace("PLACEHOLDER_G_RG_DELTA", _spectre_value(g_rg_delta))
        .replace("PLACEHOLDER_T_SW", _spectre_value(cfg.switch_time_s))
        .replace("PLACEHOLDER_T_EDGE", _spectre_value(max(cfg.switch_edge_s, 1.0e-12)))
        .replace("PLACEHOLDER_T_PW", _spectre_value(t_pw))
        .replace("PLACEHOLDER_T_PER", _spectre_value(t_per))
        .replace("PLACEHOLDER_TSTEP", _spectre_value(cfg.switch_dt_s))
        .replace("PLACEHOLDER_TSTOP", _spectre_value(cfg.switch_duration_s))
        .replace("PLACEHOLDER_S2_POLE_BLOCK", blocks["s2_pole_block"])
        .replace("PLACEHOLDER_S2_OUT", blocks["s2_out"])
    )


def simulate_inamp_ac_ngspice(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    template_name: str = "inamp_ac.cir",
) -> InAmpAcResult:
    """Run InAmp differential AC bench in ngspice."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_inamp_ac_netlist(template, cfg), encoding="utf-8")
    wrdata_path = ng_dir / "inamp_ac_bode.raw"
    log_path = logs_dir / "ngspice_inamp_ac.log"
    completed = subprocess.run(
        [find_ngspice_executable(), "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0 or not wrdata_path.is_file():
        msg = f"ngspice inamp AC failed (rc={completed.returncode}); see {log_path}"
        raise RuntimeError(msg)
    bode = read_ngspice_ac_wrdata(wrdata_path)
    return inamp_ac_from_bode(cfg, bode["frequency_hz"], bode["gain_db"], bode["phase_deg"])


def simulate_inamp_cmrr_ngspice(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    ac_result: InAmpAcResult | None = None,
    template_name: str = "inamp_cmrr.cir",
) -> InAmpCmrrResult:
    """Run InAmp common-mode AC bench in ngspice and compute CMRR(f)."""
    diff = ac_result if ac_result is not None else simulate_inamp_ac_ngspice(cfg, output_dir)
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_inamp_ac_netlist(template, cfg), encoding="utf-8")
    wrdata_path = ng_dir / "inamp_cm.raw"
    log_path = logs_dir / "ngspice_inamp_cmrr.log"
    completed = subprocess.run(
        [find_ngspice_executable(), "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0 or not wrdata_path.is_file():
        msg = f"ngspice inamp CMRR failed (rc={completed.returncode}); see {log_path}"
        raise RuntimeError(msg)
    cm = read_ngspice_ac_wrdata(wrdata_path)
    return inamp_cmrr_from_bode(cfg, diff["frequency_hz"], diff["gain_db"], cm["gain_db"])


def simulate_inamp_noise_ngspice(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    template_name: str = "inamp_noise.cir",
) -> InAmpNoiseResult:
    """Run InAmp dual-stage native ``.noise`` thermal + 1/f flicker merge in ngspice."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_inamp_noise_netlist(template, cfg), encoding="utf-8")
    noise_raw = ng_dir / "inamp_noise.raw"
    ac_raw = ng_dir / "inamp_noise_ac.raw"
    log_path = logs_dir / "ngspice_inamp_noise.log"
    completed = subprocess.run(
        [find_ngspice_executable(), "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0 or not noise_raw.is_file() or not ac_raw.is_file():
        msg = f"ngspice inamp noise failed (rc={completed.returncode}); see {log_path}"
        raise RuntimeError(msg)

    noi = read_ngspice_noise_wrdata(noise_raw)
    f = noi["frequency_hz"]
    onoise_white = noi["onoise_v_per_sqrt_hz"]
    g1 = inamp_stage1_transfer(cfg, f)
    h_s2 = inamp_stage2_transfer(cfg, f)
    g_err = 1.0 + cfg.gain_error_fraction
    gain_diff = np.abs(g_err * g1 * h_s2)
    s2_mag = np.abs(h_s2)

    f_safe = np.maximum(f, 1.0e-30)
    en_in_f = cfg.en_in_flicker_1hz_v_per_sqrt_hz / np.power(f_safe, 0.5 * cfg.en_in_flicker_ef)
    en_out_f = cfg.en_out_flicker_1hz_v_per_sqrt_hz / np.power(f_safe, 0.5 * cfg.en_out_flicker_ef)
    rto_curr_f_sq = np.zeros_like(f, dtype=np.float64)
    if cfg.rsource_ohm > 0.0 and cfg.in_flicker_1hz_a_per_sqrt_hz > 0.0:
        in_f = cfg.in_flicker_1hz_a_per_sqrt_hz / np.power(f_safe, 0.5 * cfg.in_flicker_ef)
        vp1, vn1 = _input_pin_voltages(cfg, f, vs_p=1.0, vs_n=0.0)
        vp2, vn2 = _input_pin_voltages(cfg, f, vs_p=0.0, vs_n=1.0)
        z_tr_p = np.abs(_inamp_output_from_pins(cfg, f, vp1, vn1)) * cfg.rsource_ohm
        z_tr_n = np.abs(_inamp_output_from_pins(cfg, f, vp2, vn2)) * cfg.rsource_ohm
        rto_curr_f_sq = (in_f * z_tr_p) ** 2 + (in_f * z_tr_n) ** 2

    onoise_total = np.sqrt(
        onoise_white**2 + (gain_diff * en_in_f) ** 2 + (s2_mag * en_out_f) ** 2 + rto_curr_f_sq
    ).astype(np.float64)
    return build_inamp_noise_result(
        cfg,
        f,
        onoise_total,
        source="ngspice_native_noise_merge",
    )


def simulate_inamp_gain_switch_ngspice(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    template_name: str = "inamp_gain_switch.cir",
) -> InAmpSwitchResult:
    """Run InAmp/PGA gain-switch transient in ngspice."""
    repo = package_root()
    template = repo / "testbench" / "ngspice" / template_name
    ng_dir = output_dir / "ngspice"
    logs_dir = output_dir / "logs"
    ng_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = ng_dir / template_name
    netlist_path.write_text(render_ngspice_inamp_switch_netlist(template, cfg), encoding="utf-8")
    wrdata_path = ng_dir / "inamp_gain_switch.raw"
    log_path = logs_dir / "ngspice_inamp_gain_switch.log"
    completed = subprocess.run(
        [find_ngspice_executable(), "-b", netlist_path.name],
        cwd=ng_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode != 0 or not wrdata_path.is_file():
        msg = f"ngspice inamp gain-switch failed (rc={completed.returncode}); see {log_path}"
        raise RuntimeError(msg)
    tran = read_ngspice_tran_wrdata(wrdata_path)
    return inamp_switch_from_tran(cfg, tran["time_s"], tran["signal_v"])


def simulate_inamp_ngspice(
    cfg: InAmpConfig,
    output_dir: Path,
) -> InAmpSimulationResult:
    """Run full InAmp characterization (AC, CMRR, noise, gain switch) in ngspice."""
    ac = simulate_inamp_ac_ngspice(cfg, output_dir)
    cmrr = simulate_inamp_cmrr_ngspice(cfg, output_dir, ac_result=ac)
    noise = simulate_inamp_noise_ngspice(cfg, output_dir)
    switch = simulate_inamp_gain_switch_ngspice(cfg, output_dir)
    return InAmpSimulationResult(ac=ac, cmrr=cmrr, noise=noise, gain_switch=switch)
