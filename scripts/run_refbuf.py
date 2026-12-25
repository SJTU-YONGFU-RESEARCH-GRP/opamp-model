#!/usr/bin/env python3
"""SAR ADC Reference Buffer bench: closed-loop Zout(f) peaking & kickback recovery."""

from __future__ import annotations

import argparse
from pathlib import Path

from opamp_model.cli_helpers import (
    add_noise_args,
    add_output_args,
    add_refbuf_args,
    add_simulator_args,
    build_noise_config,
    build_refbuf_config,
    resolve_engine_label,
)
from opamp_model.config import OpampConfig
from opamp_model.io import package_root
from opamp_model.metrics import build_metrics_report, format_metrics_table, write_metrics_json
from opamp_model.ngspice_engine import NgspiceNotFoundError, simulate_refbuf_ngspice
from opamp_model.refbuf import (
    plot_refbuf_kickback,
    plot_refbuf_zout,
    simulate_refbuf,
    write_refbuf_kickback_csv,
    write_refbuf_report,
    write_refbuf_zout_csv,
)
from opamp_model.report import (
    preserve_metrics_sections,
    read_metrics_json,
    write_engine_report,
)
from opamp_model.simulation_log import SimulationLog, archive_veriloga_artifacts, log_run_context
from opamp_model.spectre_engine import (
    SpectreLicenseError,
    SpectreNotFoundError,
    simulate_refbuf_spectre,
)


def main() -> None:
    """Run Reference Buffer Zout(f) and SAR kickback recovery benches."""
    parser = argparse.ArgumentParser(description="SAR ADC Reference Buffer testbench.")
    add_refbuf_args(parser)
    add_noise_args(parser)
    add_simulator_args(parser)
    add_output_args(parser)
    args = parser.parse_args()

    rb_cfg = build_refbuf_config(args)
    opamp_cfg = OpampConfig()
    noise = build_noise_config(args)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    log_name = f"{args.simulator}_refbuf.log"
    log = SimulationLog(out_dir / "logs" / log_name)
    log.write(
        f"# bench=refbuf engine={resolve_engine_label(args.simulator)} "
        f"vref_v={rb_cfg.vref_v} gbw_hz={rb_cfg.gbw_hz} rout_ol_ohm={rb_cfg.rout_ol_ohm} "
        f"cload_f={rb_cfg.cload_f} esr_ohm={rb_cfg.esr_ohm}"
    )
    log_run_context(log)

    try:
        if args.simulator == "python":
            result = simulate_refbuf(rb_cfg)
        elif args.simulator == "ngspice":
            result = simulate_refbuf_ngspice(rb_cfg, out_dir)
        elif args.simulator == "spectre":
            result = simulate_refbuf_spectre(rb_cfg, out_dir)
        else:
            raise ValueError(f"Unknown simulator: {args.simulator}")
    except (NgspiceNotFoundError, SpectreNotFoundError, SpectreLicenseError) as exc:
        log.write(str(exc))
        log.close()
        raise SystemExit(str(exc)) from exc

    zout_csv = out_dir / "refbuf_zout.csv"
    kick_csv = out_dir / "refbuf_kickback.csv"
    write_refbuf_zout_csv(zout_csv, result["zout"])
    write_refbuf_kickback_csv(kick_csv, result["kickback"])

    zout_svg = out_dir / "refbuf_zout.svg"
    kick_svg = out_dir / "refbuf_kickback.svg"
    plot_refbuf_zout(result["zout"], zout_svg)
    plot_refbuf_kickback(rb_cfg, result["kickback"], kick_svg)

    report_md = write_refbuf_report(
        out_dir,
        engine=args.simulator,
        cfg=rb_cfg,
        result=result,
        zout_svg=zout_svg,
        kickback_svg=kick_svg,
    )

    metrics_report = build_metrics_report(
        opamp_cfg,
        noise,
        engine=args.simulator,
        refbuf_result=result,
    )
    metrics_report = preserve_metrics_sections(
        metrics_report,
        read_metrics_json(out_dir / "opamp_metrics.json"),
    )
    write_metrics_json(out_dir / "opamp_metrics.json", metrics_report)
    engine_md = write_engine_report(out_dir, engine=args.simulator)
    archive_veriloga_artifacts(package_root(), out_dir)

    for artifact in (
        zout_csv,
        kick_csv,
        zout_svg,
        kick_svg,
        report_md,
        out_dir / "opamp_metrics.json",
    ):
        log.write(f"wrote {artifact}")
    if engine_md is not None:
        log.write(f"wrote {engine_md}")
    log.close()

    print(f"Wrote {zout_csv}")
    print(f"Wrote {kick_csv}")
    print(f"Wrote {zout_svg}")
    print(f"Wrote {kick_svg}")
    print(f"Wrote {report_md}")
    print(format_metrics_table(metrics_report))


if __name__ == "__main__":
    main()
