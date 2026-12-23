"""Shared CLI helpers for opamp-model testbench scripts."""

from __future__ import annotations

import argparse

from opamp_model.config import (
    GmConfig,
    OpampConfig,
    OpampNoiseConfig,
    TiaConfig,
)


def add_opamp_args(parser: argparse.ArgumentParser) -> None:
    """Register core and enhanced op-amp macromodel arguments."""
    parser.add_argument("--a0-db", type=float, default=80.0, help="DC open-loop gain (dB).")
    parser.add_argument("--gbw-hz", type=float, default=10.0e6, help="Gain-bandwidth (Hz).")
    parser.add_argument("--fp2-hz", type=float, default=0.0, help="Second pole frequency (Hz; 0 disables).")
    parser.add_argument("--fp3-hz", type=float, default=0.0, help="Third pole frequency (Hz; 0 disables).")
    parser.add_argument("--fz-hz", type=float, default=0.0, help="Zero frequency (Hz; 0 disables).")
    parser.add_argument("--cmrr-db", type=float, default=90.0, help="CMRR (dB).")
    parser.add_argument("--cmrr-pole-hz", type=float, default=0.0, help="CMRR roll-off corner (Hz; 0 disables).")
    parser.add_argument("--psrr-db", type=float, default=80.0, help="Positive PSRR at DC (dB).")
    parser.add_argument(
        "--psrr-pole-hz",
        type=float,
        default=100.0,
        help="Positive PSRR feedthrough corner (Hz).",
    )
    parser.add_argument("--psrr-minus-db", type=float, default=0.0, help="Negative PSRR at DC (dB; 0 disables).")
    parser.add_argument(
        "--psrr-minus-pole-hz",
        type=float,
        default=0.0,
        help="Negative PSRR feedthrough corner (Hz; 0 disables).",
    )
    parser.add_argument("--rin-ohm", type=float, default=1.0e12, help="Differential input R (ohm).")
    parser.add_argument("--cin-f", type=float, default=1.0e-12, help="Differential input C (F).")
    parser.add_argument("--rcm-ohm", type=float, default=0.0, help="Common-mode input R per pin (ohm; 0 disables).")
    parser.add_argument("--ccm-f", type=float, default=0.0, help="Common-mode input C per pin (F; 0 disables).")
    parser.add_argument("--rout-ohm", type=float, default=100.0, help="Output R (ohm).")
    parser.add_argument("--cout-f", type=float, default=2.0e-12, help="Output C (F).")
    parser.add_argument("--vos-v", type=float, default=0.0, help="Input offset voltage (V).")
    parser.add_argument("--ib-a", type=float, default=0.0, help="Input bias current (A).")
    parser.add_argument("--ios-a", type=float, default=0.0, help="Input offset current (A).")
    parser.add_argument("--iq-a", type=float, default=0.0, help="Quiescent supply current (A).")
    parser.add_argument("--isc-a", type=float, default=0.0, help="Short-circuit output current limit (A).")
    parser.add_argument(
        "--enable-internal-rout",
        action="store_true",
        help="Enable internal series ROUT/COUT/ISC output stage in VA.",
    )
    parser.add_argument("--voh-drop-v", type=float, default=0.0, help="Positive rail headroom drop (V).")
    parser.add_argument("--vol-drop-v", type=float, default=0.0, help="Negative rail headroom drop (V).")
    parser.add_argument(
        "--enable-temp-drift",
        action="store_true",
        help="Enable temperature drift terms in VA.",
    )
    parser.add_argument("--tnom-c", type=float, default=25.0, help="Nominal temperature for drift (C).")
    parser.add_argument("--vos-tc-v-per-c", type=float, default=0.0, help="VOS temperature coefficient (V/C).")
    parser.add_argument("--sr-tc-per-c", type=float, default=0.0, help="Slew-rate fractional tempco (1/C).")
    parser.add_argument("--isc-tc-per-c", type=float, default=0.0, help="ISC fractional tempco (1/C).")
    parser.add_argument("--cmrr-tc-db-per-c", type=float, default=0.0, help="CMRR tempco (dB/C).")
    parser.add_argument("--psrr-tc-db-per-c", type=float, default=0.0, help="PSRR tempco (dB/C).")
    parser.add_argument(
        "--loop-beta",
        type=float,
        default=1.0,
        help="Feedback factor for STB loop gain (default: unity).",
    )


def add_noise_args(parser: argparse.ArgumentParser) -> None:
    """Register noise and nonlinearity arguments."""
    parser.add_argument(
        "--ideal",
        action="store_true",
        help="Disable noise and weak nonlinearity (linear small-signal only).",
    )
    parser.add_argument(
        "--en-white-nv-per-sqrt-hz",
        type=float,
        default=5.0,
        dest="en_white_nv",
        help="Input-referred white noise (nV/sqrt(Hz)).",
    )
    parser.add_argument(
        "--en-flicker-1hz-nv-per-sqrt-hz",
        type=float,
        default=None,
        dest="en_flicker_1hz_nv",
        help="Input-referred flicker density at 1 Hz (nV/sqrt(Hz)).",
    )
    parser.add_argument(
        "--en-flicker-ef",
        type=float,
        default=1.0,
        help="Flicker exponent EF (density scales as 1/f^(EF/2)).",
    )
    parser.add_argument(
        "--en-flicker-corner-hz",
        type=float,
        default=None,
        dest="en_flicker_corner_hz",
        help="Legacy: derive flicker @1 Hz from white and corner when 1 Hz not set.",
    )
    parser.add_argument(
        "--in-white-pa-per-sqrt-hz",
        type=float,
        default=0.0,
        dest="in_white_pa",
        help="Input-referred white current noise (pA/sqrt(Hz)).",
    )
    parser.add_argument(
        "--in-flicker-1hz-pa-per-sqrt-hz",
        type=float,
        default=0.0,
        dest="in_flicker_1hz_pa",
        help="Input-referred flicker current density at 1 Hz (pA/sqrt(Hz)).",
    )
    parser.add_argument(
        "--in-flicker-ef",
        type=float,
        default=1.0,
        help="Current-noise flicker exponent EF (density scales as 1/f^(EF/2)).",
    )
    parser.add_argument(
        "--kf",
        type=float,
        default=0.0,
        help="Coram flicker coefficient (power at 1 Hz = KF * |I|^AF when > 0).",
    )
    parser.add_argument(
        "--af",
        type=float,
        default=1.0,
        help="Coram flicker current exponent AF.",
    )
    parser.add_argument(
        "--bias-current-a",
        type=float,
        default=0.0,
        help="Bias current (A) for Coram flicker model.",
    )
    parser.add_argument(
        "--nl-a2",
        type=float,
        default=0.0,
        help="Second-order nonlinearity coefficient.",
    )
    parser.add_argument("--nl-a3", type=float, default=0.0)
    parser.add_argument("--noise-seed", type=int, default=1)


def add_simulator_args(parser: argparse.ArgumentParser) -> None:
    """Register mutually exclusive simulator selection arguments."""
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--simulator",
        choices=("python", "spectre", "ngspice"),
        default="python",
        help="Simulation engine (default: python).",
    )
    group.add_argument(
        "--spectre",
        action="store_const",
        const="spectre",
        dest="simulator",
        help="Use Cadence Spectre.",
    )
    group.add_argument(
        "--ngspice",
        action="store_const",
        const="ngspice",
        dest="simulator",
        help="Use ngspice netlists.",
    )


def add_output_args(parser: argparse.ArgumentParser) -> None:
    """Register common output directory argument."""
    parser.add_argument(
        "--output-dir",
        type=str,
        default="outputs/python",
        help="Directory for CSV, SVG, and logs.",
    )


def resolve_engine_label(simulator: str) -> str:
    """Return a human-readable simulator label."""
    labels = {
        "python": "Python behavioral model",
        "spectre": "Cadence Spectre",
        "ngspice": "ngspice netlist",
    }
    return labels.get(simulator, simulator)


def build_opamp_config(args: argparse.Namespace) -> OpampConfig:
    """Build ``OpampConfig`` from parsed CLI arguments."""
    nl_a2 = 0.0 if args.ideal else args.nl_a2
    nl_a3 = 0.0 if args.ideal else args.nl_a3
    return OpampConfig(
        a0_db=args.a0_db,
        gbw_hz=args.gbw_hz,
        fp2_hz=getattr(args, "fp2_hz", 0.0),
        fp3_hz=getattr(args, "fp3_hz", 0.0),
        fz_hz=getattr(args, "fz_hz", 0.0),
        cmrr_db=args.cmrr_db,
        cmrr_pole_hz=getattr(args, "cmrr_pole_hz", 0.0),
        psrr_db=args.psrr_db,
        psrr_pole_hz=args.psrr_pole_hz,
        psrr_minus_db=getattr(args, "psrr_minus_db", 0.0),
        psrr_minus_pole_hz=getattr(args, "psrr_minus_pole_hz", 0.0),
        rin_ohm=args.rin_ohm,
        cin_f=getattr(args, "cin_f", 1.0e-12),
        rcm_ohm=getattr(args, "rcm_ohm", 0.0),
        ccm_f=getattr(args, "ccm_f", 0.0),
        rout_ohm=args.rout_ohm,
        cout_f=getattr(args, "cout_f", 2.0e-12),
        vos_v=getattr(args, "vos_v", 0.0),
        ib_a=getattr(args, "ib_a", 0.0),
        ios_a=getattr(args, "ios_a", 0.0),
        iq_a=getattr(args, "iq_a", 0.0),
        isc_a=getattr(args, "isc_a", 0.0),
        enable_internal_rout=bool(getattr(args, "enable_internal_rout", False)),
        voh_drop_v=getattr(args, "voh_drop_v", 0.0),
        vol_drop_v=getattr(args, "vol_drop_v", 0.0),
        enable_temp_drift=bool(getattr(args, "enable_temp_drift", False)),
        tnom_c=getattr(args, "tnom_c", 25.0),
        vos_tc_v_per_c=getattr(args, "vos_tc_v_per_c", 0.0),
        sr_tc_per_c=getattr(args, "sr_tc_per_c", 0.0),
        isc_tc_per_c=getattr(args, "isc_tc_per_c", 0.0),
        cmrr_tc_db_per_c=getattr(args, "cmrr_tc_db_per_c", 0.0),
        psrr_tc_db_per_c=getattr(args, "psrr_tc_db_per_c", 0.0),
        loop_beta=args.loop_beta,
        nl_a2=nl_a2,
        nl_a3=nl_a3,
    )


def build_noise_config(args: argparse.Namespace) -> OpampNoiseConfig:
    """Build ``OpampNoiseConfig`` from parsed CLI arguments."""
    if args.ideal:
        return OpampNoiseConfig(
            en_white_v_per_sqrt_hz=0.0,
            en_flicker_1hz_v_per_sqrt_hz=0.0,
            in_white_a_per_sqrt_hz=0.0,
            in_flicker_1hz_a_per_sqrt_hz=0.0,
            noise_seed=args.noise_seed,
        )
    kwargs: dict[str, float | int] = {
        "en_white_v_per_sqrt_hz": args.en_white_nv * 1.0e-9,
        "en_flicker_ef": args.en_flicker_ef,
        "in_white_a_per_sqrt_hz": getattr(args, "in_white_pa", 0.0) * 1.0e-12,
        "in_flicker_1hz_a_per_sqrt_hz": getattr(args, "in_flicker_1hz_pa", 0.0) * 1.0e-12,
        "in_flicker_ef": getattr(args, "in_flicker_ef", 1.0),
        "kf": args.kf,
        "af": args.af,
        "bias_current_a": args.bias_current_a,
        "noise_seed": args.noise_seed,
    }
    if args.en_flicker_1hz_nv is not None:
        kwargs["en_flicker_1hz_v_per_sqrt_hz"] = args.en_flicker_1hz_nv * 1.0e-9
    if args.en_flicker_corner_hz is not None:
        kwargs["en_flicker_corner_hz"] = args.en_flicker_corner_hz
    return OpampNoiseConfig(**kwargs)


def add_tia_args(parser: argparse.ArgumentParser) -> None:
    """Register TIA feedback network arguments."""
    parser.add_argument("--rf-ohm", type=float, default=100.0e3, help="Feedback R (ohm).")
    parser.add_argument("--cf-f", type=float, default=100.0e-15, help="Feedback C (F).")
    parser.add_argument("--cs-f", type=float, default=0.0, help="Sensor/input shunt C (F).")
    parser.add_argument(
        "--voltage-input",
        action="store_true",
        help="Voltage-input TIA (Vout/Vin) instead of current input.",
    )


def build_tia_config(args: argparse.Namespace) -> TiaConfig:
    """Build ``TiaConfig`` when TIA-specific args are present."""
    return TiaConfig(
        rf_ohm=args.rf_ohm,
        cf_f=args.cf_f,
        cs_f=args.cs_f,
        current_input=not getattr(args, "voltage_input", False),
    )


def build_gm_config(args: argparse.Namespace) -> GmConfig:
    """Build ``GmConfig`` when Gm-specific args are present."""
    return GmConfig(
        gm_s=getattr(args, "gm_s", 1.0e-3),
        rout_ohm=getattr(args, "gm_rout_ohm", 1.0e6),
        cout_f=getattr(args, "gm_cout_f", 500.0e-15),
    )

