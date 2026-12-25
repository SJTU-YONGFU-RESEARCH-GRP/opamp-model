#!/usr/bin/env python3
"""3-Opamp Instrumentation Amplifier / PGA testbench (AC, CMRR, noise, gain-switch)."""

from __future__ import annotations

import argparse
from pathlib import Path

from opamp_model.cli_helpers import (
    add_inamp_args,
    add_noise_args,
    add_output_args,
    add_simulator_args,
    build_inamp_config,
    resolve_engine_label,
)
from opamp_model.config import OpampConfig, OpampNoiseConfig
from opamp_model.inamp import (
    plot_inamp_bode,
    plot_inamp_cmrr,
    plot_inamp_noise,
    plot_inamp_switch,
    simulate_inamp,
    write_inamp_ac_csv,
    write_inamp_cmrr_csv,
    write_inamp_noise_csv,
    write_inamp_report,
    write_inamp_switch_csv,
)
from opamp_model.io import package_root
from opamp_model.metrics import build_metrics_report, format_metrics_table, write_metrics_json
from opamp_model.ngspice_engine import NgspiceNotFoundError, simulate_inamp_ngspice
from opamp_model.report import (
    preserve_metrics_sections,
    read_metrics_json,
    write_engine_report,
)
from opamp_model.simulation_log import SimulationLog, archive_veriloga_artifacts, log_run_context
from opamp_model.spectre_engine import (
    SpectreLicenseError,
    SpectreNotFoundError,
    simulate_inamp_spectre,
)


def main() -> None:
    """Run InAmp AC, CMRR, dual-stage noise, and PGA gain-switch benches."""
    parser = argparse.ArgumentParser(description="3-Opamp Instrumentation Amplifier / PGA bench.")
    add_inamp_args(parser)
    add_noise_args(
        parser,
        default_en_white_nv=9.0,
        default_en_flicker_1hz_nv=None,
        default_in_white_pa=0.1,
        default_in_flicker_1hz_pa=0.5,
    )
    add_simulator_args(parser)
    add_output_args(parser)
    args = parser.parse_args()

    ia_cfg = build_inamp_config(args)
    opamp_cfg = OpampConfig()
    noise = (
        OpampNoiseConfig(
            en_white_v_per_sqrt_hz=0.0,
            en_flicker_1hz_v_per_sqrt_hz=0.0,
            in_white_a_per_sqrt_hz=0.0,
            in_flicker_1hz_a_per_sqrt_hz=0.0,
            noise_seed=args.noise_seed,
        )
        if args.ideal
        else OpampNoiseConfig(noise_seed=args.noise_seed)
    )
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    log_name = f"{args.simulator}_inamp.log"
    log = SimulationLog(out_dir / "logs" / log_name)
    log.write(
        f"# bench=inamp engine={resolve_engine_label(args.simulator)} "
        f"rf_ohm={ia_cfg.rf_ohm} rg_ohm={ia_cfg.effective_rg_ohm} gain_code={ia_cfg.gain_code} "
        f"ideal_gain={ia_cfg.ideal_gain}"
    )
    log_run_context(log)

    try:
        if args.simulator == "python":
            result = simulate_inamp(ia_cfg)
        elif args.simulator == "ngspice":
            result = simulate_inamp_ngspice(ia_cfg, out_dir)
        elif args.simulator == "spectre":
            result = simulate_inamp_spectre(ia_cfg, out_dir)
        else:
            raise ValueError(f"Unknown simulator: {args.simulator}")
    except (NgspiceNotFoundError, SpectreNotFoundError, SpectreLicenseError) as exc:
        log.write(str(exc))
        log.close()
        raise SystemExit(str(exc)) from exc

    ac_csv = out_dir / "inamp_ac_bode.csv"
    cmrr_csv = out_dir / "inamp_cmrr.csv"
    noise_csv = out_dir / "inamp_noise.csv"
    switch_csv = out_dir / "inamp_gain_switch.csv"
    write_inamp_ac_csv(ac_csv, result["ac"])
    write_inamp_cmrr_csv(cmrr_csv, result["cmrr"])
    write_inamp_noise_csv(noise_csv, result["noise"])
    write_inamp_switch_csv(switch_csv, result["gain_switch"])

    bode_svg = out_dir / "inamp_ac_bode.svg"
    cmrr_svg = out_dir / "inamp_cmrr.svg"
    noise_svg = out_dir / "inamp_noise.svg"
    switch_svg = out_dir / "inamp_gain_switch.svg"
    plot_inamp_bode(result["ac"], bode_svg)
    plot_inamp_cmrr(ia_cfg, result["cmrr"], cmrr_svg)
    plot_inamp_noise(ia_cfg, result["noise"], noise_svg)
    plot_inamp_switch(ia_cfg, result["gain_switch"], switch_svg)

    report_md = write_inamp_report(
        out_dir,
        engine=args.simulator,
        cfg=ia_cfg,
        result=result,
        bode_svg=bode_svg,
        cmrr_svg=cmrr_svg,
        noise_svg=noise_svg,
        switch_svg=switch_svg,
    )

    metrics_report = build_metrics_report(
        opamp_cfg,
        noise,
        engine=args.simulator,
        inamp_result=result,
    )
    metrics_report = preserve_metrics_sections(
        metrics_report,
        read_metrics_json(out_dir / "opamp_metrics.json"),
    )
    write_metrics_json(out_dir / "opamp_metrics.json", metrics_report)
    engine_md = write_engine_report(out_dir, engine=args.simulator)
    archive_veriloga_artifacts(package_root(), out_dir)

    for artifact in (
        ac_csv,
        cmrr_csv,
        noise_csv,
        switch_csv,
        bode_svg,
        cmrr_svg,
        noise_svg,
        switch_svg,
        report_md,
        out_dir / "opamp_metrics.json",
    ):
        log.write(f"wrote {artifact}")
    if engine_md is not None:
        log.write(f"wrote {engine_md}")
    log.close()

    print(f"Wrote {ac_csv}")
    print(f"Wrote {cmrr_csv}")
    print(f"Wrote {noise_csv}")
    print(f"Wrote {switch_csv}")
    print(f"Wrote {report_md}")
    print(format_metrics_table(metrics_report))


if __name__ == "__main__":
    main()
