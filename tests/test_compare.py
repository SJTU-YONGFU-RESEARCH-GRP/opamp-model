"""Tests for cross-engine metrics comparison."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opamp_model.cm_ps import simulate_psrr
from opamp_model.compare import (
    TOLERANCE_A0_DB,
    TOLERANCE_GBW_REL,
    TOLERANCE_MODULE_REL,
    TOLERANCE_NOISE_REL,
    TOLERANCE_PM_DEG,
    TOLERANCE_THD_DB,
    compare_engines,
    compute_spread,
    format_compare_markdown,
    format_compare_table,
    load_engine_metrics,
    write_compare_report,
)
from opamp_model.config import OpampConfig, OpampNoiseConfig
from opamp_model.io import package_root
from opamp_model.metrics import build_metrics_report
from opamp_model.model import simulate_ac, simulate_noise


def _write_metrics(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def _minimal_report(
    *,
    engine: str,
    a0_db: float = 80.0,
    gbw_hz: float = 10e6,
    phase_margin_deg: float = 60.0,
    cmrr_db: float = 90.0,
    psrr_db: float = 80.0,
    integrated_noise_rms_v: float = 0.01,
    slew_pos_vps: float | None = 10e6,
) -> dict:
    cfg = OpampConfig(a0_db=a0_db, gbw_hz=gbw_hz, cmrr_db=cmrr_db, psrr_db=psrr_db)
    noise = OpampNoiseConfig()
    ac = simulate_ac(cfg)
    stb = simulate_ac(cfg)
    noise_result = simulate_noise(cfg, noise)
    psrr_result = simulate_psrr(cfg)
    report = build_metrics_report(
        cfg,
        noise,
        engine=engine,
        ac_result=ac,
        stb_result=stb,
        noise_result=noise_result,
        psrr_result=psrr_result,
        slew_pos_measured=slew_pos_vps,
        slew_neg_measured=-slew_pos_vps if slew_pos_vps is not None else None,
    )
    report["ac"]["a0_db"]["value"] = a0_db
    report["ac"]["gbw_hz"]["value"] = gbw_hz
    report["stb"]["phase_margin_deg"]["value"] = phase_margin_deg
    report["cmrr_psrr"]["cmrr_db"]["value"] = cmrr_db
    report["cmrr_psrr"]["psrr_db"]["value"] = psrr_db
    report["noise"]["integrated_noise_rms_v"]["value"] = integrated_noise_rms_v
    if slew_pos_vps is None:
        report["large_signal"]["slew_pos_vps"]["value"] = None
    return report


def test_compute_spread_relative() -> None:
    """Relative spread uses midpoint normalization."""
    assert compute_spread([9.5e6, 10.0e6], kind="relative") == pytest.approx(0.5e6 / 9.75e6)


def test_compare_passes_when_engines_agree(tmp_path: Path) -> None:
    """Identical metrics across engines stay within MODEL.md tolerances."""
    for engine in ("python", "ngspice", "spectre"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path, golden_path=tmp_path / "missing.yaml")
    assert result.passed
    assert result.failures == []
    text = format_compare_table(result)
    assert "python" in text
    assert "ok" in text


def test_compare_fails_a0_spread(tmp_path: Path) -> None:
    """A0 spread above 0.1 dB fails the check."""
    _write_metrics(tmp_path / "python" / "opamp_metrics.json", _minimal_report(engine="python"))
    _write_metrics(
        tmp_path / "ngspice" / "opamp_metrics.json",
        _minimal_report(engine="ngspice", a0_db=80.0 + TOLERANCE_A0_DB + 0.05),
    )
    _write_metrics(tmp_path / "spectre" / "opamp_metrics.json", _minimal_report(engine="spectre"))
    result = compare_engines(tmp_path, engines=("python", "ngspice", "spectre"))
    assert not result.passed
    assert any("A0" in f for f in result.failures)


def test_compare_fails_gbw_spread(tmp_path: Path) -> None:
    """GBW relative spread above 2% fails."""
    base = 10e6
    high = base * (1.0 + TOLERANCE_GBW_REL + 0.01)
    _write_metrics(tmp_path / "python" / "opamp_metrics.json", _minimal_report(engine="python"))
    _write_metrics(
        tmp_path / "ngspice" / "opamp_metrics.json",
        _minimal_report(engine="ngspice", gbw_hz=high),
    )
    _write_metrics(tmp_path / "spectre" / "opamp_metrics.json", _minimal_report(engine="spectre"))
    result = compare_engines(tmp_path)
    assert not result.passed
    assert any("GBW" in f for f in result.failures)


def test_compare_fails_pm_spread(tmp_path: Path) -> None:
    """Phase-margin spread above 2° fails."""
    _write_metrics(tmp_path / "python" / "opamp_metrics.json", _minimal_report(engine="python"))
    _write_metrics(
        tmp_path / "ngspice" / "opamp_metrics.json",
        _minimal_report(engine="ngspice", phase_margin_deg=60.0 + TOLERANCE_PM_DEG + 1.0),
    )
    _write_metrics(tmp_path / "spectre" / "opamp_metrics.json", _minimal_report(engine="spectre"))
    result = compare_engines(tmp_path)
    assert not result.passed
    assert any("Phase margin" in f for f in result.failures)


def test_compare_fails_noise_spread(tmp_path: Path) -> None:
    """Integrated noise spread above tolerance fails peer parity."""
    base = 0.01
    high = base * (1.0 + TOLERANCE_NOISE_REL + 0.02)
    _write_metrics(tmp_path / "python" / "opamp_metrics.json", _minimal_report(engine="python"))
    _write_metrics(
        tmp_path / "ngspice" / "opamp_metrics.json",
        _minimal_report(engine="ngspice", integrated_noise_rms_v=high),
    )
    _write_metrics(tmp_path / "spectre" / "opamp_metrics.json", _minimal_report(engine="spectre"))
    result = compare_engines(tmp_path)
    noise_row = next(r for r in result.rows if r.spec.key == "integrated_noise_rms_v")
    assert not noise_row.parity_skipped
    assert noise_row.within_tolerance is False
    assert not result.passed


def test_golden_column_optional(tmp_path: Path) -> None:
    """Golden YAML adds a reference column without affecting pass/fail."""
    for engine in ("python", "ngspice"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    golden = package_root() / "docs" / "golden_metrics.yaml"
    result = compare_engines(tmp_path, engines=("python", "ngspice"), golden_path=golden)
    assert result.golden_path == golden
    text = format_compare_table(result)
    assert "ref" in text


def test_load_engine_metrics_missing(tmp_path: Path) -> None:
    """Missing metrics file returns None."""
    assert load_engine_metrics(tmp_path, "python") is None


def test_compare_table_includes_limit_column(tmp_path: Path) -> None:
    """Plain-text table shows per-metric spread limits."""
    for engine in ("python", "ngspice"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path, engines=("python", "ngspice"))
    text = format_compare_table(result)
    assert "Limit" in text
    assert f"{TOLERANCE_MODULE_REL * 100:.0g}%" in text
    assert f"{TOLERANCE_A0_DB:g} dB" in text


def test_compare_checks_slew_parity(tmp_path: Path) -> None:
    """Slew spread is checked when engines report native TRAN metrics."""
    for engine in ("python", "ngspice", "spectre"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path)
    slew_rows = [r for r in result.rows if r.spec.key in ("slew_pos_vps", "slew_neg_vps")]
    assert slew_rows
    assert all(not r.parity_skipped for r in slew_rows)
    assert all(r.within_tolerance for r in slew_rows)


def test_compare_skips_slew_when_tran_scaffold(tmp_path: Path) -> None:
    """Legacy TRAN-scaffold sources skip slew peer parity."""
    for engine in ("python", "ngspice", "spectre"):
        report = _minimal_report(engine=engine)
        report["large_signal"]["slew_pos_vps"]["source"] = "tran_scaffold"
        report["large_signal"]["slew_neg_vps"]["source"] = "tran_scaffold"
        _write_metrics(tmp_path / engine / "opamp_metrics.json", report)
    result = compare_engines(tmp_path)
    slew_rows = [r for r in result.rows if r.spec.key in ("slew_pos_vps", "slew_neg_vps")]
    assert all(r.parity_skipped for r in slew_rows)


def test_compare_checks_psrr_dc_and_hf_parity(tmp_path: Path) -> None:
    """PSRR DC and high-frequency checkpoints are verified across native PSRR benches."""
    for engine in ("python", "ngspice", "spectre"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path, engines=("python", "ngspice", "spectre"))
    psrr_row = next(r for r in result.rows if r.spec.key == "psrr_db")
    psrr_hf_row = next(r for r in result.rows if r.spec.key == "psrr_hf_db")
    assert not psrr_row.parity_skipped
    assert psrr_row.within_tolerance is True
    assert not psrr_hf_row.parity_skipped
    assert psrr_hf_row.within_tolerance is True


def test_compare_skips_psrr_when_hybrid(tmp_path: Path) -> None:
    """Hybrid / config-only PSRR sources still skip peer tolerance."""
    for engine in ("python", "ngspice"):
        report = _minimal_report(engine=engine)
        report["cmrr_psrr"]["psrr_db"]["source"] = "hybrid_psrr"
        report["cmrr_psrr"]["psrr_hf_db"]["source"] = "hybrid_psrr"
        _write_metrics(tmp_path / engine / "opamp_metrics.json", report)
    result = compare_engines(tmp_path, engines=("python", "ngspice"))
    psrr_row = next(r for r in result.rows if r.spec.key == "psrr_db")
    psrr_hf_row = next(r for r in result.rows if r.spec.key == "psrr_hf_db")
    assert psrr_row.parity_skipped
    assert psrr_hf_row.parity_skipped


def test_compare_fails_psrr_hf_spread(tmp_path: Path) -> None:
    """High-frequency PSRR mismatch (e.g. pole vs zero roll-off) fails comparison."""
    _write_metrics(tmp_path / "python" / "opamp_metrics.json", _minimal_report(engine="python"))
    bad = _minimal_report(engine="ngspice")
    bad["cmrr_psrr"]["psrr_hf_db"]["value"] = 120.0
    _write_metrics(tmp_path / "ngspice" / "opamp_metrics.json", bad)
    result = compare_engines(tmp_path, engines=("python", "ngspice"))
    psrr_hf_row = next(r for r in result.rows if r.spec.key == "psrr_hf_db")
    assert not psrr_hf_row.parity_skipped
    assert psrr_hf_row.within_tolerance is False
    assert not result.passed
    assert any("PSRR (HF)" in f for f in result.failures)


def test_compare_checks_noise_when_engines_agree(tmp_path: Path) -> None:
    """Integrated noise parity is checked across python/ngspice/spectre."""
    for engine in ("python", "ngspice", "spectre"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path)
    noise_row = next(r for r in result.rows if r.spec.key == "integrated_noise_rms_v")
    assert not noise_row.parity_skipped
    assert noise_row.within_tolerance


def test_compare_skips_thd_when_ideal(tmp_path: Path) -> None:
    """THD parity is n/a when all engines report ideal (null) THD."""
    for engine in ("python", "ngspice", "spectre"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path)
    thd_row = next(r for r in result.rows if r.spec.key == "thd_db")
    assert thd_row.parity_skipped


def test_compare_checks_thd_parity(tmp_path: Path) -> None:
    """THD spread is checked when engines report finite distortion."""
    thd_db = -42.5
    for engine in ("python", "ngspice", "spectre"):
        report = _minimal_report(engine=engine)
        report["large_signal"]["thd_db"]["value"] = thd_db
        report["large_signal"]["thd_db"]["status"] = "reported"
        report["large_signal"]["thd_db"]["source"] = (
            "python_macromodel"
            if engine == "python"
            else f"{engine}_tran_wrdata"
            if engine == "ngspice"
            else "spectre_tran_psf"
        )
        _write_metrics(tmp_path / engine / "opamp_metrics.json", report)
    result = compare_engines(tmp_path)
    thd_row = next(r for r in result.rows if r.spec.key == "thd_db")
    assert not thd_row.parity_skipped
    assert thd_row.within_tolerance


def test_compare_fails_thd_spread(tmp_path: Path) -> None:
    """THD spread above 1 dB fails peer parity."""
    for engine, value in (("python", -40.0), ("ngspice", -40.0), ("spectre", -42.5)):
        report = _minimal_report(engine=engine)
        report["large_signal"]["thd_db"]["value"] = value
        report["large_signal"]["thd_db"]["status"] = "reported"
        report["large_signal"]["thd_db"]["source"] = "ngspice_tran_wrdata"
        _write_metrics(tmp_path / engine / "opamp_metrics.json", report)
    result = compare_engines(tmp_path)
    thd_row = next(r for r in result.rows if r.spec.key == "thd_db")
    assert not thd_row.parity_skipped
    assert thd_row.within_tolerance is False
    assert not result.passed
    assert TOLERANCE_THD_DB == 1.0


def test_write_compare_report_markdown(tmp_path: Path) -> None:
    """COMPARE_REPORT.md includes spread table and 2% module tolerance note."""
    for engine in ("python", "ngspice"):
        _write_metrics(
            tmp_path / engine / "opamp_metrics.json",
            _minimal_report(engine=engine),
        )
    result = compare_engines(tmp_path, engines=("python", "ngspice"))
    path = write_compare_report(tmp_path, result)
    text = path.read_text(encoding="utf-8")
    assert path.name == "COMPARE_REPORT.md"
    assert "Cross-engine comparison" in text
    assert f"{TOLERANCE_GBW_REL * 100:.0g}%" in text
    assert format_compare_markdown(result) == text
