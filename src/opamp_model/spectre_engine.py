"""Cadence Spectre AC testbench runner."""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from opamp_model.ac import cmrr_from_aol_and_acm, extract_gbw_phase_margin
from opamp_model.cm_ps import CmrrSimulationResult, PsrrSimulationResult, psrr_db_from_transfer
from opamp_model.config import (
    BenchSweepConfig,
    GmConfig,
    InAmpConfig,
    OpampConfig,
    OpampNoiseConfig,
    RefBufConfig,
    TiaConfig,
)
from opamp_model.core import open_loop_transfer
from opamp_model.gm import GmAcSimulationResult, bode_to_gm_result
from opamp_model.inamp import (
    InAmpAcResult,
    InAmpCmrrResult,
    InAmpNoiseResult,
    InAmpSimulationResult,
    InAmpSwitchResult,
    build_inamp_noise_result,
    inamp_ac_from_bode,
    inamp_cmrr_from_bode,
    inamp_switch_from_tran,
)
from opamp_model.io import log_frequency_sweep, package_root, write_bode_csv, write_psrr_csv
from opamp_model.model import AcSimulationResult, NoiseSimulationResult
from opamp_model.ngspice_engine import merge_engine_noise_spectrum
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
from opamp_model.spectre_psf import (
    SpectrePsfError,
    locate_ac_psf,
    locate_noise_psf,
    read_spectre_ac_from_netlists,
    read_spectre_noise_from_netlists,
    read_spectre_psrr_from_netlists,
    read_spectre_tran_from_netlists,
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


class SpectreNotFoundError(RuntimeError):
    """Raised when the ``spectre`` executable is not on PATH."""


class SpectreLicenseError(RuntimeError):
    """Raised when Spectre is installed but the license file/server is unavailable."""


_DEFAULT_CDS_LIC_FILE = Path("/eda/cadence/license.dat")
_LICENSE_FAILURE_MARKERS = (
    "LMC-01902",
    "Failed to initialize license API",
    "Can't find license file",
)


_SCS_INCLUDE = re.compile(
    r'include\s+"\./testbench/spectre/opamp_include\.scs"\s*',
    re.IGNORECASE,
)
_SCS_AHDL_INCLUDE = re.compile(
    r'ahdl_include\s+"\./veriloga/([^"]+)"\s*',
    re.IGNORECASE,
)


def find_spectre_executable() -> str:
    """Return the Spectre binary path or raise ``SpectreNotFoundError``."""
    found = shutil.which("spectre")
    if found:
        return found
    for candidate in (
        "/eda/cadence/SPECTRE241/tools/bin/spectre",
        "/eda/cadence/SPECTRE231/tools/bin/spectre",
    ):
        if Path(candidate).is_file():
            return candidate
    raise SpectreNotFoundError(
        "Cadence Spectre not found on PATH. Install Spectre or use --simulator python."
    )


def spectre_is_runnable() -> bool:
    """Return True when Spectre exists and a license file/env is configured."""
    try:
        find_spectre_executable()
    except SpectreNotFoundError:
        return False
    if os.environ.get("CDS_LIC_FILE") or os.environ.get("LM_LICENSE_FILE"):
        return True
    return _DEFAULT_CDS_LIC_FILE.is_file()


def _spectre_subprocess_env() -> dict[str, str]:
    """Build subprocess env with Spectre bin on PATH and a default license file."""
    env = os.environ.copy()
    executable = find_spectre_executable()
    spectre_bin = str(Path(executable).parent)
    env["PATH"] = f"{spectre_bin}:{env.get('PATH', '')}"
    if not env.get("CDS_LIC_FILE") and _DEFAULT_CDS_LIC_FILE.is_file():
        env["CDS_LIC_FILE"] = str(_DEFAULT_CDS_LIC_FILE)
    return env


def _raise_if_spectre_license_failure(
    completed: subprocess.CompletedProcess[str],
    *,
    log_path: Path,
) -> None:
    """Raise ``SpectreLicenseError`` when Spectre output indicates license failure."""
    output = completed.stdout + completed.stderr
    if any(marker in output for marker in _LICENSE_FAILURE_MARKERS):
        raise SpectreLicenseError(f"Cadence Spectre license unavailable; see {log_path}")


def _raise_if_spectre_failed(
    completed: subprocess.CompletedProcess[str],
    *,
    log_path: Path,
    message: str,
) -> None:
    """Raise on Spectre failure, distinguishing license errors from other faults."""
    if completed.returncode == 0:
        return
    _raise_if_spectre_license_failure(completed, log_path=log_path)
    raise RuntimeError(f"{message} with code {completed.returncode}; see {log_path}")


def _format_param(value: float | int) -> str:
    if isinstance(value, int):
        return str(value)
    return f"{value:.12g}"


def _absolutize_spectre_includes(text: str, repo_root: Path) -> str:
    """Replace repo-relative includes with absolute Verilog-A paths.

    Rendered netlists run from ``<output>/logs/netlists/``; relative paths break.
    """
    opamp_va = (repo_root / "veriloga/configurable_opamp.va").resolve()
    text = _SCS_INCLUDE.sub(f'ahdl_include "{opamp_va}"\n', text)

    def _va_repl(match: re.Match[str]) -> str:
        va_path = (repo_root / "veriloga" / match.group(1)).resolve()
        return f'ahdl_include "{va_path}"\n'

    return _SCS_AHDL_INCLUDE.sub(_va_repl, text)


def _common_va_overrides(cfg: OpampConfig) -> dict[str, str]:
    """Return VA DC/output/temperature-drift parameter overrides from ``OpampConfig``."""
    return {
        "vos_v": _format_param(cfg.vos_v),
        "vos_tc_v_per_c": _format_param(cfg.vos_tc_v_per_c),
        "ib_a": _format_param(cfg.ib_a),
        "ios_a": _format_param(cfg.ios_a),
        "iq_a": _format_param(cfg.iq_a),
        "isc_a": _format_param(cfg.isc_a),
        "isc_tc_per_c": _format_param(cfg.isc_tc_per_c),
        "sr_tc_per_c": _format_param(cfg.sr_tc_per_c),
        "cmrr_tc_db_per_c": _format_param(cfg.cmrr_tc_db_per_c),
        "psrr_tc_db_per_c": _format_param(cfg.psrr_tc_db_per_c),
        "enable_internal_rout": _format_param(1 if cfg.enable_internal_rout else 0),
        "enable_temp_drift": _format_param(1 if cfg.enable_temp_drift else 0),
        "tnom_c": _format_param(cfg.tnom_c),
    }


def _strip_external_rout_cout(text: str, *, is_noise: bool = False) -> str:
    """Omit external shunt ROUT/COUT when ``ENABLE_INTERNAL_ROUT=1`` is active in VA."""
    text = re.sub(
        r"^ROUT\s+\(out\s+0\)\s+resistor\b.*$",
        "// ROUT external omitted (ENABLE_INTERNAL_ROUT=1)",
        text,
        flags=re.MULTILINE,
    )
    text = re.sub(
        r"^COUT\s+\(out\s+0\)\s+capacitor\b.*$",
        "// COUT external omitted (ENABLE_INTERNAL_ROUT=1)",
        text,
        flags=re.MULTILINE,
    )
    if is_noise:
        text = re.sub(
            r"^noise\s+noise\s+(.*)\boprobe=ROUT\b(.*)$",
            r"noise (out 0) noise \1\2",
            text,
            flags=re.MULTILINE,
        )
    return text


def render_spectre_ac_netlist(
    template_path: Path,
    cfg: OpampConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render a Spectre AC/CM/STB netlist with CLI macromodel settings."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    overrides = {
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "fp3_hz": _format_param(cfg.fp3_hz),
        "fz_hz": _format_param(cfg.fz_hz),
        "cmrr_db": _format_param(cfg.cmrr_db),
        "cmrr_pole_hz": _format_param(cfg.cmrr_pole_hz),
        "psrr_db": _format_param(cfg.psrr_db),
        "psrr_pole_hz": _format_param(cfg.psrr_pole_hz),
        "psrr_minus_db": _format_param(cfg.psrr_minus_db),
        "psrr_minus_pole_hz": _format_param(cfg.psrr_minus_pole_hz),
        "rin_ohm": _format_param(cfg.rin_ohm),
        "cin_f": _format_param(cfg.cin_f),
        "rcm_ohm": _format_param(cfg.rcm_ohm),
        "ccm_f": _format_param(cfg.ccm_f),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "loop_beta": _format_param(cfg.loop_beta),
        "f_start": _format_param(cfg.sweep.f_start_hz),
        "f_stop": _format_param(cfg.sweep.f_stop_hz),
        "dec": _format_param(cfg.sweep.points_per_decade),
        **_common_va_overrides(cfg),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    if cfg.enable_internal_rout:
        text = _strip_external_rout_cout(text)
    return _absolutize_spectre_includes(text, root)


def render_spectre_psrr_netlist(
    template_path: Path,
    cfg: OpampConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render a Spectre PSRR netlist with supply-AC stimulus parameters."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    overrides = {
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "fp3_hz": _format_param(cfg.fp3_hz),
        "fz_hz": _format_param(cfg.fz_hz),
        "cmrr_db": _format_param(cfg.cmrr_db),
        "cmrr_pole_hz": _format_param(cfg.cmrr_pole_hz),
        "psrr_db": _format_param(cfg.psrr_db),
        "psrr_pole_hz": _format_param(cfg.psrr_pole_hz),
        "psrr_minus_db": _format_param(cfg.psrr_minus_db),
        "psrr_minus_pole_hz": _format_param(cfg.psrr_minus_pole_hz),
        "rin_ohm": _format_param(cfg.rin_ohm),
        "cin_f": _format_param(cfg.cin_f),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "f_start": _format_param(cfg.sweep.f_start_hz),
        "f_stop": _format_param(cfg.sweep.f_stop_hz),
        "dec": _format_param(cfg.sweep.points_per_decade),
        **_common_va_overrides(cfg),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    if cfg.enable_internal_rout:
        text = _strip_external_rout_cout(text)
    return _absolutize_spectre_includes(text, root)


def _noise_en_flicker_1hz(noise: OpampNoiseConfig) -> float:
    return float(
        getattr(
            noise,
            "en_flicker_1hz_v_per_sqrt_hz",
            getattr(noise, "en_flicker_at_1hz_v_per_sqrt_hz", 0.0),
        )
    )


def _noise_en_flicker_ef(noise: OpampNoiseConfig) -> float:
    return float(getattr(noise, "en_flicker_ef", 1.0))


def _noise_kf(noise: OpampNoiseConfig) -> float:
    return float(getattr(noise, "kf", 0.0))


def _noise_af(noise: OpampNoiseConfig) -> float:
    return float(getattr(noise, "af", 1.0))


def _noise_bias_current_a(noise: OpampNoiseConfig) -> float:
    return float(getattr(noise, "bias_current_a", 0.0))


def _va_intrinsic_white(noise: OpampNoiseConfig) -> bool:
    return noise.enabled and noise.en_white_v_per_sqrt_hz > 0.0


def _va_intrinsic_flicker(noise: OpampNoiseConfig) -> bool:
    if not noise.enabled:
        return False
    if _noise_en_flicker_1hz(noise) > 0.0:
        return True
    return _noise_kf(noise) > 0.0 and abs(_noise_bias_current_a(noise)) > 0.0


def render_spectre_noise_netlist(
    template_path: Path,
    cfg: OpampConfig,
    noise: OpampNoiseConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render a Spectre open-loop noise netlist (``noise`` + ``ac`` analyses)."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    en_white = noise.en_white_v_per_sqrt_hz if noise.enabled else 0.0
    en_flicker_1hz = _noise_en_flicker_1hz(noise) if noise.enabled else 0.0
    kT = 4.0 * 1.380649e-23 * 300.0
    rn_fallback = (en_white * en_white) / kT if en_white > 0.0 else 1.0e-6
    # VA white_noise replaces RN when intrinsic noise is enabled.
    rn_white = 1.0e12 if _va_intrinsic_white(noise) else rn_fallback
    enable_noise = 1 if noise.enabled else 0
    in_white = noise.in_white_a_per_sqrt_hz if noise.enabled else 0.0
    in_flicker_1hz = noise.in_flicker_1hz_a_per_sqrt_hz if noise.enabled else 0.0
    in_flicker_ef = float(getattr(noise, "in_flicker_ef", 1.0))
    overrides = {
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "fp3_hz": _format_param(cfg.fp3_hz),
        "fz_hz": _format_param(cfg.fz_hz),
        "rin_ohm": _format_param(cfg.rin_ohm),
        "cin_f": _format_param(cfg.cin_f),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "en_white_v_per_sqrt_hz": _format_param(en_white),
        "rn_white_ohm": _format_param(rn_white),
        "en_flicker_1hz_v_per_sqrt_hz": _format_param(en_flicker_1hz),
        "en_flicker_ef": _format_param(_noise_en_flicker_ef(noise)),
        "in_white_a_per_sqrt_hz": _format_param(in_white),
        "in_flicker_1hz_a_per_sqrt_hz": _format_param(in_flicker_1hz),
        "in_flicker_ef": _format_param(in_flicker_ef),
        "kf": _format_param(_noise_kf(noise)),
        "af": _format_param(_noise_af(noise)),
        "bias_current_a": _format_param(_noise_bias_current_a(noise)),
        "enable_noise": _format_param(enable_noise),
        "en_flicker_corner_hz": _format_param(
            getattr(noise, "en_flicker_corner_hz", float("nan"))
        ),
        "en_flicker_at_1hz_v_per_sqrt_hz": _format_param(en_flicker_1hz),
        "f_start": _format_param(cfg.sweep.f_start_hz),
        "f_stop": _format_param(cfg.sweep.f_stop_hz),
        "dec": _format_param(cfg.sweep.points_per_decade),
        **_common_va_overrides(cfg),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    text = text.replace("PLACEHOLDER_RN", _format_param(rn_white))
    if cfg.enable_internal_rout:
        text = _strip_external_rout_cout(text, is_noise=True)
    return _absolutize_spectre_includes(text, root)


DEFAULT_SPECTRE_TIMEOUT_S = 180.0


def _cleanup_ahdl_sim_db(work_dir: Path) -> None:
    """Remove any Cadence ``*.ahdlSimDB`` compile caches generated in ``work_dir``."""
    for cache_dir in work_dir.glob("*.ahdlSimDB"):
        if cache_dir.is_dir():
            shutil.rmtree(cache_dir, ignore_errors=True)


def run_spectre_netlist(
    netlist: Path,
    *,
    cwd: Path | None = None,
    timeout_s: float | None = DEFAULT_SPECTRE_TIMEOUT_S,
    psf_format: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run Spectre on a rendered ``.scs`` netlist with a hard timeout and cache cleanup."""
    executable = find_spectre_executable()
    work_dir = (cwd or netlist.parent).resolve()
    netlist_arg = netlist.name if netlist.resolve().parent == work_dir else str(netlist.resolve())
    args = [executable, netlist_arg, "+log", "status"]
    if psf_format is not None:
        args.extend(["-format", psf_format])
    try:
        return subprocess.run(
            args,
            cwd=work_dir,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_s,
            env=_spectre_subprocess_env(),
        )
    finally:
        _cleanup_ahdl_sim_db(work_dir)


@dataclass(frozen=True)
class SpectreAcResult:
    """Artifacts from a Spectre AC run."""

    netlist_path: Path
    log_path: Path
    raw_dir: Path
    csv_path: Path | None


def _resolve_ac_work_subdir(
    csv_name: str | None,
    work_subdir: str | None,
) -> str | None:
    """Resolve an isolated AC cache subdirectory so custom sweeps do not overwrite ``ac_open_loop``."""
    if work_subdir is not None:
        return work_subdir or None
    if csv_name is not None and csv_name not in ("ac_bode.csv", "stb_bode.csv"):
        return Path(csv_name).stem
    return None


def run_spectre_ac(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    template_name: str = "ac_open_loop.scs",
    csv_name: str | None = "ac_bode.csv",
    work_subdir: str | None = None,
) -> SpectreAcResult:
    """Render and execute a Spectre AC netlist; export Bode CSV from PSF."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    sub = _resolve_ac_work_subdir(csv_name, work_subdir)
    logs_dir = (output_dir / "logs" / "netlists" / sub) if sub else (output_dir / "logs" / "netlists")
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_ac_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / (f"spectre_{sub}_{stem}.log" if sub else f"spectre_{stem}.log")
    resolved_csv_name = (
        "stb_bode.csv" if (stem == "stb_loop" and csv_name == "ac_bode.csv") else csv_name
    )
    csv_path = output_dir / resolved_csv_name if resolved_csv_name is not None else None
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre failed",
    )

    try:
        bode = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="out")
    except SpectrePsfError as exc:
        msg = f"Spectre AC PSF read failed: {exc}"
        raise RuntimeError(msg) from exc

    if csv_path is not None:
        write_bode_csv(
            csv_path,
            bode["frequency_hz"],
            bode["gain_db"],
            bode["phase_deg"],
        )
    raw_dir = locate_ac_psf(logs_dir, stem=stem).raw_dir
    return SpectreAcResult(
        netlist_path=netlist_path,
        log_path=log_path,
        raw_dir=raw_dir,
        csv_path=csv_path,
    )


def spectre_ac_to_simulation_result(
    frequency_hz: NDArray[np.float64],
    gain_db: NDArray[np.float64],
    phase_deg: NDArray[np.float64],
) -> AcSimulationResult:
    """Build ``AcSimulationResult`` from Spectre AC PSF columns."""
    metrics = extract_gbw_phase_margin(frequency_hz, gain_db, phase_deg)
    return AcSimulationResult(
        frequency_hz=frequency_hz,
        gain_db=gain_db,
        phase_deg=phase_deg,
        metrics=metrics,
    )


def simulate_ac_spectre(
    cfg: OpampConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
    *,
    csv_name: str | None = "ac_bode.csv",
    work_subdir: str | None = None,
) -> AcSimulationResult:
    """Run open-loop AC in Spectre and return Bode data parsed from PSF."""
    _ = noise
    artifacts = run_spectre_ac(cfg, output_dir, csv_name=csv_name, work_subdir=work_subdir)
    bode = read_spectre_ac_from_netlists(
        artifacts.netlist_path.parent,
        stem=artifacts.netlist_path.stem,
        signal="out",
    )
    return spectre_ac_to_simulation_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def simulate_stb_spectre(
    cfg: OpampConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
    *,
    csv_name: str | None = "stb_bode.csv",
) -> AcSimulationResult:
    """Run loop-gain STB in Spectre using ``stb_loop.scs``."""
    _ = noise
    artifacts = run_spectre_ac(
        cfg,
        output_dir,
        template_name="stb_loop.scs",
        csv_name=csv_name,
    )
    bode = read_spectre_ac_from_netlists(
        artifacts.netlist_path.parent,
        stem=artifacts.netlist_path.stem,
        signal="out",
    )
    return spectre_ac_to_simulation_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def run_spectre_ac_cm(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    template_name: str = "ac_cm.scs",
) -> SpectreAcResult:
    """Render and execute a Spectre common-mode AC netlist; export ACM from PSF."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_ac_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / f"spectre_{stem}.log"
    csv_path = output_dir / "ac_cm_bode.csv"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre CM AC failed",
    )

    try:
        bode = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="out")
    except SpectrePsfError as exc:
        msg = f"Spectre CM AC PSF read failed: {exc}"
        raise RuntimeError(msg) from exc

    write_bode_csv(
        csv_path,
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )
    raw_dir = locate_ac_psf(logs_dir, stem=stem).raw_dir
    return SpectreAcResult(
        netlist_path=netlist_path,
        log_path=log_path,
        raw_dir=raw_dir,
        csv_path=csv_path,
    )


def try_cmrr_from_spectre(
    cfg: OpampConfig,
    output_dir: Path,
    ac_result: AcSimulationResult,
) -> CmrrSimulationResult | None:
    """Derive CMRR from Spectre diff + CM AC PSF when Spectre/PSF are available."""
    try:
        cm_artifacts = run_spectre_ac_cm(cfg, output_dir)
        acm = read_spectre_ac_from_netlists(
            cm_artifacts.netlist_path.parent,
            stem=cm_artifacts.netlist_path.stem,
            signal="out",
        )
    except (SpectreNotFoundError, SpectreLicenseError, RuntimeError, SpectrePsfError):
        return None
    return cmrr_from_aol_and_acm(
        ac_result["frequency_hz"],
        ac_result["gain_db"],
        acm["frequency_hz"],
        acm["gain_db"],
        source="cmrr_bench",
    )


@dataclass(frozen=True)
class SpectrePsrrResult:
    """Artifacts from a Spectre PSRR run."""

    netlist_path: Path
    log_path: Path
    raw_dir: Path
    csv_path: Path


def run_spectre_psrr(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    template_name: str = "psrr.scs",
) -> SpectrePsrrResult:
    """Render and execute a Spectre PSRR netlist; export PSRR CSV from PSF."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_psrr_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / f"spectre_{stem}.log"
    csv_path = output_dir / "psrr.csv"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre PSRR failed",
    )

    try:
        psrr_data = read_spectre_psrr_from_netlists(logs_dir, stem=stem)
    except SpectrePsfError as exc:
        msg = f"Spectre PSRR PSF read failed: {exc}"
        raise RuntimeError(msg) from exc

    psrr_db = psrr_db_from_transfer(psrr_data["transfer"])
    write_psrr_csv(csv_path, psrr_data["frequency_hz"], psrr_db)
    raw_dir = locate_ac_psf(logs_dir, stem=stem).raw_dir
    return SpectrePsrrResult(
        netlist_path=netlist_path,
        log_path=log_path,
        raw_dir=raw_dir,
        csv_path=csv_path,
    )


def spectre_psrr_to_simulation_result(
    frequency_hz: NDArray[np.float64],
    transfer: NDArray[np.complex128],
) -> PsrrSimulationResult:
    """Build ``PsrrSimulationResult`` from Spectre supply-transfer PSF columns."""
    psrr_db = psrr_db_from_transfer(transfer)
    return PsrrSimulationResult(
        frequency_hz=frequency_hz,
        psrr_db=psrr_db,
        psrr_dc_db=float(psrr_db[0]),
    )


def simulate_psrr_spectre(
    cfg: OpampConfig,
    output_dir: Path,
) -> PsrrSimulationResult:
    """Run PSRR bench in Spectre and return supply-transfer data parsed from PSF."""
    artifacts = run_spectre_psrr(cfg, output_dir)
    psrr_data = read_spectre_psrr_from_netlists(
        artifacts.netlist_path.parent,
        stem=artifacts.netlist_path.stem,
    )
    return spectre_psrr_to_simulation_result(
        psrr_data["frequency_hz"],
        psrr_data["transfer"],
    )


@dataclass(frozen=True)
class SpectreNoiseResult:
    """Artifacts from a Spectre noise analysis run."""

    netlist_path: Path
    log_path: Path
    raw_dir: Path


def run_spectre_noise(
    cfg: OpampConfig,
    noise: OpampNoiseConfig,
    output_dir: Path,
    *,
    template_name: str = "noise_open_loop.scs",
) -> SpectreNoiseResult:
    """Render and execute a Spectre open-loop noise netlist."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_noise_netlist(template, cfg, noise, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / f"spectre_{stem}.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre noise failed",
    )
    raw_dir = locate_noise_psf(logs_dir, stem=stem).raw_dir
    return SpectreNoiseResult(
        netlist_path=netlist_path,
        log_path=log_path,
        raw_dir=raw_dir,
    )


def simulate_noise_spectre(
    cfg: OpampConfig,
    output_dir: Path,
    noise: OpampNoiseConfig,
) -> NoiseSimulationResult:
    """Run Spectre noise bench; merge native PSF with AC-gain spectrum."""
    artifacts = run_spectre_noise(cfg, noise, output_dir)
    logs_dir = output_dir / "logs" / "netlists"
    try:
        ac = read_spectre_ac_from_netlists(logs_dir, stem="noise_open_loop", signal="out")
        native = read_spectre_noise_from_netlists(logs_dir, stem="noise_open_loop")
    except SpectrePsfError as exc:
        msg = f"Spectre noise PSF read failed: {exc}"
        raise RuntimeError(msg) from exc
    frequency_hz = log_frequency_sweep(
        cfg.sweep.f_start_hz,
        cfg.sweep.f_stop_hz,
        cfg.sweep.points_per_decade,
    )
    # configurable_opamp.va already models white + flicker noise natively;
    # avoid double-counting flicker via merge_engine_noise_spectrum.
    native_f = np.asarray(native["frequency_hz"], dtype=np.float64)
    native_n = np.asarray(native["noise_v_per_sqrt_hz"], dtype=np.float64)
    if len(native_f) >= 2 and np.all(np.isfinite(native_n)) and np.max(native_n) > 0.0:
        spectrum = np.exp(
            np.interp(
                np.log(np.maximum(frequency_hz, 1.0e-30)),
                np.log(np.maximum(native_f, 1.0e-30)),
                np.log(np.maximum(native_n, 1.0e-30)),
            )
        ).astype(np.float64)
        noise_source = "spectre_noise_psf"
    else:
        spectrum, _ = merge_engine_noise_spectrum(
            cfg,
            noise,
            frequency_hz=frequency_hz,
            gain_db=ac["gain_db"],
            ac_frequency_hz=ac["frequency_hz"],
            native_onoise=native["noise_v_per_sqrt_hz"],
            native_frequency_hz=native["frequency_hz"],
        )
        noise_source = "spectre_noise_merge"
    _ = artifacts
    metrics = extract_noise_metrics(cfg, noise, frequency_hz, spectrum)
    return NoiseSimulationResult(
        frequency_hz=frequency_hz,
        noise_v_per_sqrt_hz=spectrum,
        metrics=metrics,
        source=noise_source,
    )


def render_spectre_tia_netlist(
    template_path: Path,
    cfg: OpampConfig,
    tia: TiaConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render a Spectre TIA AC netlist driven by ``configurable_tia.va``."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    overrides = {
        "rf_ohm": _format_param(tia.rf_ohm),
        "cf_f": _format_param(tia.cf_f),
        "cs_f": _format_param(tia.cs_f),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "fp3_hz": _format_param(cfg.fp3_hz),
        "fz_hz": _format_param(cfg.fz_hz),
        "rin_ohm": _format_param(cfg.rin_ohm),
        "cin_f": _format_param(cfg.cin_f),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "f_start": _format_param(cfg.sweep.f_start_hz),
        "f_stop": _format_param(cfg.sweep.f_stop_hz),
        "dec": _format_param(cfg.sweep.points_per_decade),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    return _absolutize_spectre_includes(text, root)


def run_spectre_tia_ac(
    cfg: OpampConfig,
    tia: TiaConfig,
    output_dir: Path,
    *,
    template_name: str = "run_tia_ac.scs",
) -> SpectreAcResult:
    """Render and execute a Spectre TIA AC netlist; export Zt CSV from PSF."""
    if not tia.current_input:
        msg = "Spectre TIA bench supports current-input mode only; use --simulator python."
        raise ValueError(msg)
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_tia_netlist(template, cfg, tia, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_tia_ac.log"
    csv_path = output_dir / "tia_zt.csv"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre TIA AC failed",
    )

    try:
        bode = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="out")
    except SpectrePsfError as exc:
        msg = f"Spectre TIA AC PSF read failed: {exc}"
        raise RuntimeError(msg) from exc

    result = bode_to_tia_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )
    from opamp_model.io import write_tia_csv

    write_tia_csv(
        csv_path,
        result["frequency_hz"],
        result["zt_ohm"],
        result["zt_db"],
        result["zt_phase_deg"],
    )
    raw_dir = locate_ac_psf(logs_dir, stem=stem).raw_dir
    return SpectreAcResult(
        netlist_path=netlist_path,
        log_path=log_path,
        raw_dir=raw_dir,
        csv_path=csv_path,
    )


def simulate_tia_ac_spectre(
    cfg: OpampConfig,
    tia: TiaConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
) -> TiaSimulationResult:
    """Run TIA AC in Spectre and return transimpedance curves from PSF."""
    _ = noise
    artifacts = run_spectre_tia_ac(cfg, tia, output_dir)
    bode = read_spectre_ac_from_netlists(
        artifacts.netlist_path.parent,
        stem=artifacts.netlist_path.stem,
        signal="out",
    )
    return bode_to_tia_result(
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def render_spectre_gm_netlist(
    template_path: Path,
    gm_cfg: GmConfig,
    *,
    sweep: BenchSweepConfig | None = None,
    repo_root: Path | None = None,
) -> str:
    """Render a Spectre Gm loaded AC netlist."""
    root = repo_root or package_root()
    bench = sweep or BenchSweepConfig()
    text = template_path.read_text(encoding="utf-8")
    overrides = {
        "gm_s": _format_param(gm_cfg.gm_s),
        "rout_ohm": _format_param(gm_cfg.rout_ohm),
        "cout_f": _format_param(gm_cfg.cout_f),
        "f_start": _format_param(bench.f_start_hz),
        "f_stop": _format_param(bench.f_stop_hz),
        "dec": _format_param(bench.points_per_decade),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    return _absolutize_spectre_includes(text, root)


def run_spectre_gm_ac(
    gm_cfg: GmConfig,
    output_dir: Path,
    *,
    sweep: BenchSweepConfig | None = None,
    template_name: str = "run_gm_ac.scs",
) -> SpectreAcResult:
    """Render and execute a Spectre Gm AC netlist; export Bode CSV from PSF."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_gm_netlist(template, gm_cfg, sweep=sweep, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_gm_ac.log"
    csv_path = output_dir / "gm_ac_bode.csv"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre Gm AC failed",
    )

    try:
        bode = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="iout")
    except SpectrePsfError as exc:
        msg = f"Spectre Gm AC PSF read failed: {exc}"
        raise RuntimeError(msg) from exc

    write_bode_csv(
        csv_path,
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )
    raw_dir = locate_ac_psf(logs_dir, stem=stem).raw_dir
    return SpectreAcResult(
        netlist_path=netlist_path,
        log_path=log_path,
        raw_dir=raw_dir,
        csv_path=csv_path,
    )


def simulate_gm_ac_spectre(
    gm_cfg: GmConfig,
    output_dir: Path,
    noise: OpampNoiseConfig | None = None,
    *,
    sweep: BenchSweepConfig | None = None,
) -> GmAcSimulationResult:
    """Run Gm loaded AC in Spectre and return Bode data parsed from PSF."""
    _ = noise
    artifacts = run_spectre_gm_ac(gm_cfg, output_dir, sweep=sweep)
    bode = read_spectre_ac_from_netlists(
        artifacts.netlist_path.parent,
        stem=artifacts.netlist_path.stem,
        signal="iout",
    )
    return bode_to_gm_result(
        gm_cfg,
        bode["frequency_hz"],
        bode["gain_db"],
        bode["phase_deg"],
    )


def render_spectre_slew_netlist(
    template_path: Path,
    cfg: OpampConfig,
    *,
    step_v: float,
    duration_s: float,
    dt_s: float,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre unity-gain follower slew netlist driven by ``configurable_opamp.va``."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    slew_pos = abs(cfg.slew_pos_vps)
    slew_neg = abs(cfg.slew_neg_vps)
    # Disable VA slew clamp when --ideal sets effectively infinite slew limits.
    sr_pos_va = 0.0 if slew_pos >= 1.0e15 else slew_pos
    sr_neg_va = 0.0 if slew_neg >= 1.0e15 else slew_neg
    pulse_period = max(duration_s * 4.0, duration_s + 1.0e-9)
    overrides = {
        "vdd_v": _format_param(cfg.vdd_v),
        "vss_v": _format_param(cfg.vss_v),
        "vcm": _format_param(cfg.vcm_v),
        "step_v": _format_param(step_v),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "fp3_hz": _format_param(cfg.fp3_hz),
        "fz_hz": _format_param(cfg.fz_hz),
        "sr_pos": _format_param(sr_pos_va),
        "sr_neg": _format_param(sr_neg_va),
        "voh_drop_v": _format_param(cfg.voh_drop_v),
        "vol_drop_v": _format_param(cfg.vol_drop_v),
        "vsw_high": _format_param(cfg.vswing_high_v),
        "vsw_low": _format_param(cfg.vswing_low_v),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "tstop": _format_param(duration_s),
        "tstep": _format_param(dt_s),
        "pulse_period": _format_param(pulse_period),
        **_common_va_overrides(cfg),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    if cfg.enable_internal_rout:
        text = _strip_external_rout_cout(text)
    return _absolutize_spectre_includes(text, root)


def run_spectre_slew_step(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    step_v: float,
    duration_s: float,
    dt_s: float,
    stem: str,
    template_name: str = "slew_follower.scs",
) -> Path:
    """Run one Spectre slew step transient and return the netlist directory."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / f"{stem}.scs"
    netlist_path.write_text(
        render_spectre_slew_netlist(
            template,
            cfg,
            step_v=step_v,
            duration_s=duration_s,
            dt_s=dt_s,
            repo_root=repo,
        ),
        encoding="utf-8",
    )
    log_path = output_dir / "logs" / f"spectre_{stem}.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir, psf_format="psfascii")
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message=f"Spectre slew TRAN failed ({stem})",
    )
    return logs_dir


def _spectre_tran_step_from_netlists(
    netlists_dir: Path,
    *,
    stem: str,
) -> TranStepResult:
    """Build a ``TranStepResult`` from Spectre slew PSF."""
    data = read_spectre_tran_from_netlists(netlists_dir, stem=stem, signal="out")
    zeros = np.zeros_like(data["signal_v"], dtype=np.float64)
    return TranStepResult(
        time_s=data["time_s"],
        vout_v=data["signal_v"],
        vout_clean_v=data["signal_v"],
        noise_v=zeros,
    )


def simulate_slew_spectre(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    step_v: float = 0.8,
    duration_s: float = 2.0e-6,
    dt_s: float = 1.0e-9,
    noise: OpampNoiseConfig | None = None,
) -> tuple[SlewMetrics, TranStepResult, TranStepResult]:
    """Run positive/negative slew steps in Spectre and extract slew rates."""
    netlists_dir = run_spectre_slew_step(
        cfg,
        output_dir,
        step_v=step_v,
        duration_s=duration_s,
        dt_s=dt_s,
        stem="slew_pos",
    )
    pos = overlay_transient_noise_on_step(
        _spectre_tran_step_from_netlists(netlists_dir, stem="slew_pos"),
        cfg,
        noise,
    )
    run_spectre_slew_step(
        cfg,
        output_dir,
        step_v=-step_v,
        duration_s=duration_s,
        dt_s=dt_s,
        stem="slew_neg",
    )
    neg = overlay_transient_noise_on_step(
        _spectre_tran_step_from_netlists(netlists_dir, stem="slew_neg"),
        cfg,
        noise,
    )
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


def nl_to_va_thd_coeffs(
    cfg: OpampConfig,
    *,
    freq_hz: float,
) -> tuple[float, float, float]:
    """Convert input-referred ``(nl_a2, nl_a3)`` to VA normalized ``(THD_A2, THD_A3, v_half)``."""
    v_half = max(0.5 * (cfg.vdd_v - cfg.vss_v), 0.1)
    a0 = max(cfg.a0_linear, 1.0)
    a_mag = float(np.abs(open_loop_transfer(cfg, np.array([freq_hz], dtype=np.float64))[0]))
    a_mag = max(a_mag, 1.0)
    thd_a2 = cfg.nl_a2 * v_half / (a0 * a_mag)
    thd_a3 = cfg.nl_a3 * (v_half ** 2) / (a0 * (a_mag ** 2))
    return thd_a2, thd_a3, v_half


def render_spectre_thd_netlist(
    template_path: Path,
    cfg: OpampConfig,
    *,
    amplitude_v: float,
    freq_hz: float,
    cycles: float,
    dt_s: float,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre open-loop THD transient netlist driven by ``configurable_opamp.va``."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    duration_s = cycles / freq_hz
    thd_a2, thd_a3, v_half = nl_to_va_thd_coeffs(cfg, freq_hz=freq_hz)
    overrides = {
        "v_half": _format_param(v_half),
        "amp": _format_param(amplitude_v),
        "freq_hz": _format_param(freq_hz),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "fp3_hz": _format_param(cfg.fp3_hz),
        "fz_hz": _format_param(cfg.fz_hz),
        "thd_a2": _format_param(thd_a2),
        "thd_a3": _format_param(thd_a3),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "tstop": _format_param(duration_s),
        "tstep": _format_param(dt_s),
        **_common_va_overrides(cfg),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    if cfg.enable_internal_rout:
        text = _strip_external_rout_cout(text)
    return _absolutize_spectre_includes(text, root)


def run_spectre_thd(
    cfg: OpampConfig,
    output_dir: Path,
    *,
    amplitude_v: float,
    freq_hz: float,
    cycles: float,
    dt_s: float,
    template_name: str = "thd_open_loop.scs",
) -> Path:
    """Run Spectre THD transient and return the netlist directory."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_thd_netlist(
            template,
            cfg,
            amplitude_v=amplitude_v,
            freq_hz=freq_hz,
            cycles=cycles,
            dt_s=dt_s,
            repo_root=repo,
        ),
        encoding="utf-8",
    )
    log_path = output_dir / "logs" / "spectre_thd.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir, psf_format="psfascii")
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre THD TRAN failed",
    )
    return logs_dir


def simulate_thd_spectre(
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
    """Run Spectre THD transient and compute distortion metrics from PSF."""
    netlists_dir = run_spectre_thd(
        cfg,
        output_dir,
        amplitude_v=amplitude_v,
        freq_hz=freq_hz,
        cycles=cycles,
        dt_s=dt_s,
    )
    data = read_spectre_tran_from_netlists(
        netlists_dir,
        stem="thd_open_loop",
        signal="out",
    )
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


def _spectre_refbuf_load_block(cfg: RefBufConfig) -> str:
    """Build external Cload + ESR Spectre netlist statements."""
    if cfg.cload_f <= 0.0:
        return "// no external capacitive load"
    if cfg.esr_ohm > 0.0:
        return (
            f"RESR (vout n_esr) resistor r={_format_param(cfg.esr_ohm)}\n"
            f"CLOAD (n_esr 0) capacitor c={_format_param(cfg.cload_f)}"
        )
    return f"CLOAD (vout 0) capacitor c={_format_param(cfg.cload_f)}"


def render_spectre_refbuf_zout_netlist(
    template_path: Path,
    cfg: RefBufConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre Reference Buffer closed-loop Zout(f) netlist."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    overrides = {
        "vdd_v": _format_param(cfg.vdd_v),
        "vss_v": _format_param(cfg.vss_v),
        "vref_v": _format_param(cfg.vref_v),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "rout_ol_ohm": _format_param(max(cfg.rout_ol_ohm, 1.0e-6)),
        "cload_f": _format_param(cfg.cload_f),
        "esr_ohm": _format_param(cfg.esr_ohm),
        "vos_v": _format_param(cfg.vos_v),
        "vos_tc_v_per_c": _format_param(cfg.vos_tc_v_per_c),
        "enable_temp_drift": _format_param(1 if cfg.enable_temp_drift else 0),
        "tnom_c": _format_param(cfg.tnom_c),
        "temp_c": _format_param(cfg.temp_c),
        "f_start": _format_param(cfg.sweep.f_start_hz),
        "f_stop": _format_param(cfg.sweep.f_stop_hz),
        "dec": _format_param(cfg.sweep.points_per_decade),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    text = text.replace("PLACEHOLDER_LOAD_BLOCK", _spectre_refbuf_load_block(cfg))
    return _absolutize_spectre_includes(text, root)


def render_spectre_refbuf_kickback_netlist(
    template_path: Path,
    cfg: RefBufConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre Reference Buffer SAR kickback recovery transient netlist."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    t_edge = max(cfg.t_edge_s, 1.0e-12)
    t_pw = (
        max(cfg.duration_s * 4.0, 1.0)
        if cfg.kick_mode == "step"
        else max(cfg.t_kick_s - t_edge, 0.0)
    )
    t_per = max(cfg.duration_s * 4.0, 2.0 * t_pw + 1.0)
    overrides = {
        "vdd_v": _format_param(cfg.vdd_v),
        "vss_v": _format_param(cfg.vss_v),
        "vref_v": _format_param(cfg.vref_v),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "fp2_hz": _format_param(cfg.fp2_hz),
        "rout_ol_ohm": _format_param(max(cfg.rout_ol_ohm, 1.0e-6)),
        "cload_f": _format_param(cfg.cload_f),
        "esr_ohm": _format_param(cfg.esr_ohm),
        "vos_v": _format_param(cfg.vos_v),
        "vos_tc_v_per_c": _format_param(cfg.vos_tc_v_per_c),
        "enable_temp_drift": _format_param(1 if cfg.enable_temp_drift else 0),
        "tnom_c": _format_param(cfg.tnom_c),
        "temp_c": _format_param(cfg.temp_c),
        "slew_vps": _format_param(cfg.slew_vps),
        "isc_a": _format_param(cfg.isc_a),
        "i_peak": _format_param(cfg.i_kick_peak_a),
        "t_delay": _format_param(cfg.t_delay_s),
        "t_edge": _format_param(t_edge),
        "t_pw": _format_param(t_pw),
        "t_per": _format_param(t_per),
        "tstep": _format_param(cfg.dt_s),
        "tstop": _format_param(cfg.duration_s),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    text = text.replace("PLACEHOLDER_LOAD_BLOCK", _spectre_refbuf_load_block(cfg))
    return _absolutize_spectre_includes(text, root)


def simulate_refbuf_zout_spectre(
    cfg: RefBufConfig,
    output_dir: Path,
    *,
    template_name: str = "refbuf_zout.scs",
) -> RefBufZoutResult:
    """Run Reference Buffer Zout(f) AC bench in Cadence Spectre with local peak refinement."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_refbuf_zout_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_refbuf_zout.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(completed, log_path=log_path, message="Spectre refbuf Zout failed")
    bode = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="vout")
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
        fine_stem = f"{stem}_fine"
        fine_netlist = logs_dir / f"{fine_stem}.scs"
        fine_netlist.write_text(
            render_spectre_refbuf_zout_netlist(template, fine_cfg, repo_root=repo),
            encoding="utf-8",
        )
        fine_log = output_dir / "logs" / "spectre_refbuf_zout_fine.log"
        fine_completed = run_spectre_netlist(fine_netlist, cwd=logs_dir)
        fine_log.write_text(fine_completed.stdout + fine_completed.stderr, encoding="utf-8")
        _raise_if_spectre_failed(
            fine_completed,
            log_path=fine_log,
            message="Spectre refbuf Zout fine pass failed",
        )
        fine_bode = read_spectre_ac_from_netlists(logs_dir, stem=fine_stem, signal="vout")
        freq, gain_db, phase_deg = merge_refbuf_zout_sweeps(
            freq,
            gain_db,
            phase_deg,
            fine_bode["frequency_hz"],
            fine_bode["gain_db"],
            fine_bode["phase_deg"],
        )

    return zout_from_ac_bode(cfg, freq, gain_db, phase_deg)


def simulate_refbuf_kickback_spectre(
    cfg: RefBufConfig,
    output_dir: Path,
    *,
    template_name: str = "refbuf_kickback.scs",
) -> RefBufKickbackResult:
    """Run Reference Buffer SAR kickback recovery transient in Cadence Spectre."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_refbuf_kickback_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_refbuf_kickback.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir, psf_format="psfascii")
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre refbuf kickback failed",
    )
    data = read_spectre_tran_from_netlists(logs_dir, stem=stem, signal="vout")
    return kickback_from_tran(cfg, data["time_s"], data["signal_v"])


def simulate_refbuf_spectre(
    cfg: RefBufConfig,
    output_dir: Path,
) -> RefBufSimulationResult:
    """Run both Reference Buffer Zout(f) and kickback benches in Cadence Spectre."""
    return RefBufSimulationResult(
        zout=simulate_refbuf_zout_spectre(cfg, output_dir),
        kickback=simulate_refbuf_kickback_spectre(cfg, output_dir),
    )


# --- Instrumentation Amplifier / PGA (v0.5.0) ---


def _spectre_inamp_rs_block(cfg: InAmpConfig, *, noiseless: bool = False) -> str:
    """Build Spectre source-resistance or zero-ohm input-pin connection block."""
    if cfg.rsource_ohm > 0.0:
        ns = " isnoisy=no" if noiseless else ""
        rs = _format_param(cfg.rsource_ohm)
        return (
            f"RS_P (src_p inp) resistor r={rs}{ns}\n"
            f"RS_N (src_n inn) resistor r={rs}{ns}"
        )
    return "V_RSP (src_p inp) vsource dc=0\nV_RSN (src_n inn) vsource dc=0"


def _spectre_inamp_rg_block(cfg: InAmpConfig, *, noiseless: bool = False) -> str:
    """Build external RG resistor statement when ``gain_code == 0`` and ``RG < inf``."""
    if cfg.gain_code > 0:
        return f"// RG internal via GAIN_CODE={cfg.gain_code}"
    rg = cfg.effective_rg_ohm
    if math.isfinite(rg) and rg > 0.0:
        ns = " isnoisy=no" if noiseless else ""
        return f"RG (rg1 rg2) resistor r={_format_param(rg)}{ns}"
    return "// RG open (G=1)"


def _inamp_common_spectre_overrides(cfg: InAmpConfig) -> dict[str, str]:
    """Return shared Spectre ``parameters`` overrides for InAmp benches."""
    return {
        "vdd_v": _format_param(cfg.vdd_v),
        "vss_v": _format_param(cfg.vss_v),
        "vref_v": _format_param(cfg.vref_v),
        "rf_ohm": _format_param(cfg.rf_ohm),
        "gain_code": _format_param(cfg.gain_code),
        "gain_err_pct": _format_param(cfg.gain_err_pct),
        "gain_tc_ppm_per_c": _format_param(cfg.gain_tc_ppm_per_c),
        "enable_temp_drift": _format_param(1 if cfg.enable_temp_drift else 0),
        "tnom_c": _format_param(cfg.tnom_c),
        "temp_c": _format_param(cfg.temp_c),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "stage2_bw_hz": _format_param(cfg.stage2_bw_hz),
        "cmrr_g1_db": _format_param(cfg.cmrr_g1_db),
        "cmrr_max_db": _format_param(cfg.cmrr_max_db),
        "cmrr_pole_hz": _format_param(cfg.cmrr_pole_hz),
        "rin_diff_ohm": _format_param(cfg.rin_diff_ohm),
        "cin_diff_f": _format_param(cfg.cin_diff_f),
        "rcm_ohm": _format_param(cfg.rcm_ohm),
        "ccm_f": _format_param(cfg.ccm_f),
        "rcm_mismatch_pct": _format_param(cfg.rcm_mismatch_pct),
        "ccm_mismatch_pct": _format_param(cfg.ccm_mismatch_pct),
        "rout_ohm": _format_param(cfg.rout_ohm),
        "cout_f": _format_param(cfg.cout_f),
        "f_start": _format_param(cfg.sweep.f_start_hz),
        "f_stop": _format_param(cfg.sweep.f_stop_hz),
        "dec": _format_param(cfg.sweep.points_per_decade),
    }


def render_spectre_inamp_ac_netlist(
    template_path: Path,
    cfg: InAmpConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre InAmp differential or common-mode AC netlist."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    for name, value in _inamp_common_spectre_overrides(cfg).items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    text = text.replace("PLACEHOLDER_INPUT_RS_BLOCK", _spectre_inamp_rs_block(cfg, noiseless=False))
    text = text.replace("PLACEHOLDER_RG_BLOCK", _spectre_inamp_rg_block(cfg, noiseless=False))
    return _absolutize_spectre_includes(text, root)


def render_spectre_inamp_noise_netlist(
    template_path: Path,
    cfg: InAmpConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre InAmp dual-stage native VA ``.noise`` netlist."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    overrides = {
        **_inamp_common_spectre_overrides(cfg),
        "en_in_white": _format_param(cfg.en_in_white_v_per_sqrt_hz),
        "en_in_flicker_1hz": _format_param(cfg.en_in_flicker_1hz_v_per_sqrt_hz),
        "en_in_flicker_ef": _format_param(cfg.en_in_flicker_ef),
        "en_out_white": _format_param(cfg.en_out_white_v_per_sqrt_hz),
        "en_out_flicker_1hz": _format_param(cfg.en_out_flicker_1hz_v_per_sqrt_hz),
        "en_out_flicker_ef": _format_param(cfg.en_out_flicker_ef),
        "in_white": _format_param(cfg.in_white_a_per_sqrt_hz),
        "in_flicker_1hz": _format_param(cfg.in_flicker_1hz_a_per_sqrt_hz),
        "in_flicker_ef": _format_param(cfg.in_flicker_ef),
        "enable_noise": _format_param(1 if cfg.noise_enabled else 0),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    text = text.replace(
        "PLACEHOLDER_INPUT_RS_BLOCK_NOISELESS",
        _spectre_inamp_rs_block(cfg, noiseless=True),
    )
    text = text.replace(
        "PLACEHOLDER_RG_BLOCK_NOISELESS",
        _spectre_inamp_rg_block(cfg, noiseless=True),
    )
    return _absolutize_spectre_includes(text, root)


def render_spectre_inamp_switch_netlist(
    template_path: Path,
    cfg: InAmpConfig,
    *,
    repo_root: Path | None = None,
) -> str:
    """Render Spectre InAmp/PGA gain-switch transient netlist."""
    root = repo_root or package_root()
    text = template_path.read_text(encoding="utf-8")
    g_rg_init = (cfg.g_switch_init - 1.0) / (2.0 * cfg.rf_ohm)
    g_rg_final = (cfg.g_switch_final - 1.0) / (2.0 * cfg.rf_ohm)
    g_rg_delta = g_rg_final - g_rg_init
    t_pw = max(cfg.switch_duration_s * 4.0, 1.0)
    t_per = t_pw * 2.0
    overrides = {
        "vdd_v": _format_param(cfg.vdd_v),
        "vss_v": _format_param(cfg.vss_v),
        "vref_v": _format_param(cfg.vref_v),
        "vdiff_p": _format_param(cfg.vcm_v + 0.5 * cfg.vdiff_switch_v),
        "vdiff_n": _format_param(cfg.vcm_v - 0.5 * cfg.vdiff_switch_v),
        "rf_ohm": _format_param(cfg.rf_ohm),
        "gain_err_pct": _format_param(cfg.gain_err_pct),
        "gain_tc_ppm_per_c": _format_param(cfg.gain_tc_ppm_per_c),
        "enable_temp_drift": _format_param(1 if cfg.enable_temp_drift else 0),
        "tnom_c": _format_param(cfg.tnom_c),
        "temp_c": _format_param(cfg.temp_c),
        "a0_db": _format_param(cfg.a0_db),
        "gbw_hz": _format_param(cfg.gbw_hz),
        "stage2_bw_hz": _format_param(cfg.stage2_bw_hz),
        "vos_in_v": _format_param(cfg.vos_in_v),
        "vos_in_tc_v_per_c": _format_param(cfg.vos_in_tc_v_per_c),
        "vos_out_v": _format_param(cfg.vos_out_v),
        "vos_out_tc_v_per_c": _format_param(cfg.vos_out_tc_v_per_c),
        "g_rg_init": _format_param(g_rg_init),
        "g_rg_delta": _format_param(g_rg_delta),
        "t_sw": _format_param(cfg.switch_time_s),
        "t_edge": _format_param(max(cfg.switch_edge_s, 1.0e-12)),
        "t_pw": _format_param(t_pw),
        "t_per": _format_param(t_per),
        "tstep": _format_param(cfg.switch_dt_s),
        "tstop": _format_param(cfg.switch_duration_s),
        "rout_ohm": _format_param(cfg.rout_ohm),
    }
    for name, value in overrides.items():
        text = re.sub(
            rf"^parameters\s+{name}=.*$",
            f"parameters {name}={value}",
            text,
            flags=re.MULTILINE,
        )
    return _absolutize_spectre_includes(text, root)


def simulate_inamp_ac_spectre(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    template_name: str = "inamp_ac.scs",
) -> InAmpAcResult:
    """Run InAmp differential AC bench in Cadence Spectre."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_inamp_ac_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_inamp_ac.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(completed, log_path=log_path, message="Spectre inamp AC failed")
    bode = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="out")
    return inamp_ac_from_bode(cfg, bode["frequency_hz"], bode["gain_db"], bode["phase_deg"])


def simulate_inamp_cmrr_spectre(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    ac_result: InAmpAcResult | None = None,
    template_name: str = "inamp_cmrr.scs",
) -> InAmpCmrrResult:
    """Run InAmp common-mode AC bench in Cadence Spectre and compute CMRR(f)."""
    diff = ac_result if ac_result is not None else simulate_inamp_ac_spectre(cfg, output_dir)
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_inamp_ac_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_inamp_cmrr.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(completed, log_path=log_path, message="Spectre inamp CMRR failed")
    cm = read_spectre_ac_from_netlists(logs_dir, stem=stem, signal="out")
    return inamp_cmrr_from_bode(cfg, diff["frequency_hz"], diff["gain_db"], cm["gain_db"])


def simulate_inamp_noise_spectre(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    template_name: str = "inamp_noise.scs",
) -> InAmpNoiseResult:
    """Run InAmp dual-stage native VA ``.noise`` in Cadence Spectre."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_inamp_noise_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_inamp_noise.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(completed, log_path=log_path, message="Spectre inamp noise failed")
    noi = read_spectre_noise_from_netlists(logs_dir, stem=stem, signal="out")
    return build_inamp_noise_result(
        cfg,
        noi["frequency_hz"],
        noi["noise_v_per_sqrt_hz"],
        source="spectre_noise_psf",
    )


def simulate_inamp_gain_switch_spectre(
    cfg: InAmpConfig,
    output_dir: Path,
    *,
    template_name: str = "inamp_gain_switch.scs",
) -> InAmpSwitchResult:
    """Run InAmp/PGA gain-switch transient in Cadence Spectre."""
    repo = package_root()
    template = repo / "testbench" / "spectre" / template_name
    logs_dir = output_dir / "logs" / "netlists"
    logs_dir.mkdir(parents=True, exist_ok=True)
    netlist_path = logs_dir / template_name
    netlist_path.write_text(
        render_spectre_inamp_switch_netlist(template, cfg, repo_root=repo),
        encoding="utf-8",
    )
    stem = template_name.replace(".scs", "")
    log_path = output_dir / "logs" / "spectre_inamp_gain_switch.log"
    completed = run_spectre_netlist(netlist_path, cwd=logs_dir, psf_format="psfascii")
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    _raise_if_spectre_failed(
        completed,
        log_path=log_path,
        message="Spectre inamp gain-switch failed",
    )
    data = read_spectre_tran_from_netlists(logs_dir, stem=stem, signal="out")
    return inamp_switch_from_tran(cfg, data["time_s"], data["signal_v"])


def simulate_inamp_spectre(
    cfg: InAmpConfig,
    output_dir: Path,
) -> InAmpSimulationResult:
    """Run full InAmp characterization (AC, CMRR, noise, gain switch) in Spectre."""
    ac = simulate_inamp_ac_spectre(cfg, output_dir)
    cmrr = simulate_inamp_cmrr_spectre(cfg, output_dir, ac_result=ac)
    noise = simulate_inamp_noise_spectre(cfg, output_dir)
    switch = simulate_inamp_gain_switch_spectre(cfg, output_dir)
    return InAmpSimulationResult(ac=ac, cmrr=cmrr, noise=noise, gain_switch=switch)
