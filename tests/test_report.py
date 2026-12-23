"""Tests for Markdown report generation."""

from __future__ import annotations

from pathlib import Path

from opamp_model.config import OpampConfig, OpampNoiseConfig
from opamp_model.impedance import plot_impedance
from opamp_model.metrics import build_metrics_report
from opamp_model.model import simulate_ac
from opamp_model.report import (
    preserve_metrics_sections,
    write_ac_report,
    write_engine_report,
    write_slew_report,
    write_stb_report,
)


def test_ac_report_embeds_figures(tmp_path: Path) -> None:
    """AC_REPORT.md references SVG plots and metric tables."""
    cfg = OpampConfig(a0_db=60.0)
    noise = OpampNoiseConfig()
    ac = simulate_ac(cfg)
    report = build_metrics_report(cfg, noise, engine="python", ac_result=ac)
    bode = tmp_path / "ac_bode.svg"
    bode.write_text("<svg></svg>", encoding="utf-8")
    zplot = plot_impedance(cfg, tmp_path / "impedance.svg")
    md = write_ac_report(
        tmp_path,
        engine="python",
        cfg=cfg,
        noise=noise,
        report=report,
        bode_svg=bode,
        impedance_svg=zplot,
    )
    text = md.read_text(encoding="utf-8")
    assert "![Open-loop Bode" in text
    assert "ac_bode.svg" in text
    assert "impedance.svg" in text
    assert "`gbw_hz`" in text
    assert "`cmrr_db`" in text


def test_engine_report_links_benches(tmp_path: Path) -> None:
    """REPORT.md links AC/STB reports when both exist."""
    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    ac = simulate_ac(cfg)
    report = build_metrics_report(cfg, noise, engine="python", ac_result=ac)
    bode = tmp_path / "ac_bode.svg"
    bode.write_text("<svg></svg>", encoding="utf-8")
    write_ac_report(
        tmp_path,
        engine="python",
        cfg=cfg,
        noise=noise,
        report=report,
        bode_svg=bode,
        impedance_svg=plot_impedance(cfg, tmp_path / "impedance.svg"),
    )
    stb_bode = tmp_path / "stb_bode.svg"
    stb_bode.write_text("<svg></svg>", encoding="utf-8")
    stb_report = build_metrics_report(cfg, noise, engine="python", stb_result=ac)
    write_stb_report(
        tmp_path,
        engine="python",
        cfg=cfg,
        report=stb_report,
        bode_svg=stb_bode,
    )
    engine_md = write_engine_report(tmp_path, engine="python")
    assert engine_md is not None
    text = engine_md.read_text(encoding="utf-8")
    assert "[AC open-loop](AC_REPORT.md)" in text
    assert "[STB loop gain](STB_REPORT.md)" in text


def test_engine_report_hides_tran_scaffold_note_for_native_engines(tmp_path: Path) -> None:
    """REPORT.md omits legacy TRAN scaffold warning when metrics are native SPICE."""
    from opamp_model.metrics import write_metrics_json

    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    report = build_metrics_report(
        cfg,
        noise,
        engine="ngspice",
        slew_pos_measured=5e6,
        slew_neg_measured=-5e6,
    )
    write_metrics_json(tmp_path / "opamp_metrics.json", report)
    slew_svg = tmp_path / "slew.svg"
    slew_svg.write_text("<svg></svg>", encoding="utf-8")
    slew_md = write_slew_report(
        tmp_path,
        engine="ngspice",
        cfg=cfg,
        report=report,
        slew_svg=slew_svg,
    )
    assert "TRAN scaffold" not in slew_md.read_text(encoding="utf-8")
    engine_md = write_engine_report(tmp_path, engine="ngspice")
    assert engine_md is not None
    text = engine_md.read_text(encoding="utf-8")
    assert "TRAN scaffold" not in text
    assert "[TRAN slew rate](SLEW_REPORT.md)" in text


def test_engine_report_shows_tran_scaffold_note_only_when_scaffold_source(tmp_path: Path) -> None:
    """REPORT.md shows TRAN scaffold note only if a metric has source=='tran_scaffold'."""
    from opamp_model.metrics import write_metrics_json

    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    report = build_metrics_report(
        cfg,
        noise,
        engine="ngspice",
        slew_pos_measured=5e6,
        slew_neg_measured=-5e6,
    )
    report["large_signal"]["slew_pos_vps"]["source"] = "tran_scaffold"
    write_metrics_json(tmp_path / "opamp_metrics.json", report)
    slew_svg = tmp_path / "slew.svg"
    slew_svg.write_text("<svg></svg>", encoding="utf-8")
    slew_md = write_slew_report(
        tmp_path,
        engine="ngspice",
        cfg=cfg,
        report=report,
        slew_svg=slew_svg,
    )
    assert "TRAN scaffold" in slew_md.read_text(encoding="utf-8")
    engine_md = write_engine_report(tmp_path, engine="ngspice")
    assert engine_md is not None
    assert "TRAN scaffold" in engine_md.read_text(encoding="utf-8")


def test_preserve_metrics_sections_keeps_ac() -> None:
    """Re-running STB alone retains prior AC metrics in the merged report."""
    cfg = OpampConfig()
    noise = OpampNoiseConfig()
    ac = simulate_ac(cfg)
    ac_report = build_metrics_report(cfg, noise, engine="python", ac_result=ac)
    stb_only = build_metrics_report(cfg, noise, engine="python", stb_result=ac)
    merged = preserve_metrics_sections(stb_only, ac_report)
    assert merged["ac"]["gbw_hz"]["value"] is not None
    assert merged["stb"]["gbw_hz"]["value"] is not None
