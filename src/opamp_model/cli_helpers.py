"""Shared CLI helpers for opamp-model testbench scripts."""

from __future__ import annotations

import argparse

from opamp_model.config import (
    GmConfig,
    InAmpConfig,
    OpampConfig,
    OpampNoiseConfig,
    RefBufConfig,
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


def add_noise_args(
    parser: argparse.ArgumentParser,
    *,
    default_en_white_nv: float = 5.0,
    default_en_flicker_1hz_nv: float | None = None,
    default_in_white_pa: float = 0.0,
    default_in_flicker_1hz_pa: float = 0.0,
) -> None:
    """Register noise and nonlinearity arguments."""
    parser.add_argument(
        "--ideal",
        action="store_true",
        help="Disable noise and weak nonlinearity (linear small-signal only).",
    )
    parser.add_argument(
        "--en-white-nv-per-sqrt-hz",
        type=float,
        default=default_en_white_nv,
        dest="en_white_nv",
        help="Input-referred white noise (nV/sqrt(Hz)).",
    )
    parser.add_argument(
        "--en-flicker-1hz-nv-per-sqrt-hz",
        type=float,
        default=default_en_flicker_1hz_nv,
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
        default=default_in_white_pa,
        dest="in_white_pa",
        help="Input-referred white current noise (pA/sqrt(Hz)).",
    )
    parser.add_argument(
        "--in-flicker-1hz-pa-per-sqrt-hz",
        type=float,
        default=default_in_flicker_1hz_pa,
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


def add_refbuf_args(parser: argparse.ArgumentParser) -> None:
    """Register SAR ADC Reference Buffer macromodel arguments."""
    parser.add_argument("--vref-v", type=float, default=2.5, help="Reference voltage (V).")
    parser.add_argument("--a0-db", type=float, default=80.0, help="Open-loop DC gain (dB).")
    parser.add_argument("--gbw-hz", type=float, default=10.0e6, help="Open-loop GBW (Hz).")
    parser.add_argument("--fp2-hz", type=float, default=0.0, help="Second pole (Hz; 0 disables).")
    parser.add_argument(
        "--rout-ol-ohm",
        type=float,
        default=50.0,
        help="Open-loop series output resistance (ohm).",
    )
    parser.add_argument("--cload-f", type=float, default=100.0e-9, help="Decoupling cap (F).")
    parser.add_argument("--esr-ohm", type=float, default=1.0, help="Decoupling cap ESR (ohm).")
    parser.add_argument("--slew-vps", type=float, default=0.0, help="Slew rate limit (V/s; 0=off).")
    parser.add_argument("--isc-a", type=float, default=0.0, help="Output current limit (A; 0=off).")
    parser.add_argument("--q-kick-c", type=float, default=20.0e-12, help="SAR kickback charge (C).")
    parser.add_argument("--t-kick-s", type=float, default=20.0e-9, help="Kickback pulse width (s).")
    parser.add_argument(
        "--kick-mode",
        choices=("pulse", "step"),
        default="pulse",
        help="Kickback stimulus type (pulse charge injection or load step).",
    )
    parser.add_argument("--kick-step-a", type=float, default=1.0e-3, help="Step load current (A).")
    parser.add_argument("--adc-bits", type=int, default=16, help="SAR ADC resolution (bits).")
    parser.add_argument("--lsb-tol", type=float, default=0.5, help="Settling tolerance (LSBs).")
    parser.add_argument("--duration-s", type=float, default=15.0e-6, help="TRAN duration (s).")
    parser.add_argument("--dt-s", type=float, default=5.0e-9, help="TRAN timestep (s).")


def build_refbuf_config(args: argparse.Namespace) -> RefBufConfig:
    """Build ``RefBufConfig`` from parsed CLI arguments."""
    return RefBufConfig(
        vref_v=args.vref_v,
        a0_db=args.a0_db,
        gbw_hz=args.gbw_hz,
        fp2_hz=args.fp2_hz,
        rout_ol_ohm=args.rout_ol_ohm,
        cload_f=args.cload_f,
        esr_ohm=args.esr_ohm,
        slew_vps=args.slew_vps,
        isc_a=args.isc_a,
        q_kick_c=args.q_kick_c,
        t_kick_s=args.t_kick_s,
        kick_mode=args.kick_mode,
        kick_step_a=args.kick_step_a,
        adc_bits=args.adc_bits,
        lsb_tol=args.lsb_tol,
        duration_s=args.duration_s,
        dt_s=args.dt_s,
    )


def add_inamp_args(parser: argparse.ArgumentParser) -> None:
    """Register 3-opamp Instrumentation Amplifier / PGA arguments."""
    parser.add_argument(
        "--rf-ohm",
        type=float,
        default=24.7e3,
        help="Internal RF (ohm; AD620=24.7k).",
    )
    parser.add_argument(
        "--rg-ohm",
        type=float,
        default=49.4e3 / 9.0,
        help="External gain resistor RG (ohm; G=1+2*RF/RG).",
    )
    parser.add_argument(
        "--gain-code",
        type=int,
        default=0,
        help="Programmable PGA code (0=external RG, 1..8=G of 1/2/5/10/20/50/100/1000).",
    )
    parser.add_argument("--gain-err-pct", type=float, default=0.0, help="Gain error (%%).")
    parser.add_argument(
        "--gain-tc-ppm-per-c",
        type=float,
        default=0.0,
        help="Gain temp drift (ppm/C).",
    )
    parser.add_argument("--enable-temp-drift", action="store_true", help="Enable temp drift.")
    parser.add_argument("--temp-c", type=float, default=25.0, help="Simulation temperature (C).")
    parser.add_argument("--a0-db", type=float, default=100.0, help="Stage-1 opamp A0 (dB).")
    parser.add_argument("--gbw-hz", type=float, default=10.0e6, help="Stage-1 opamp GBW (Hz).")
    parser.add_argument("--stage2-bw-hz", type=float, default=5.0e6, help="Stage-2 pole (Hz).")
    parser.add_argument("--cmrr-g1-db", type=float, default=80.0, help="CMRR at G=1 (dB).")
    parser.add_argument("--cmrr-max-db", type=float, default=0.0, help="CMRR ceiling (dB; 0=off).")
    parser.add_argument("--cmrr-pole-hz", type=float, default=1.0e3, help="CMRR corner pole (Hz).")
    parser.add_argument("--rsource-ohm", type=float, default=0.0, help="Source R per pin (ohm).")
    parser.add_argument("--rcm-mismatch-pct", type=float, default=0.0, help="CM R mismatch (%%).")
    parser.add_argument("--ccm-mismatch-pct", type=float, default=0.0, help="CM C mismatch (%%).")
    parser.add_argument(
        "--en-out-white-nv-per-sqrt-hz",
        type=float,
        default=70.0,
        dest="en_out_white_nv",
        help="Stage-2 output-referred white noise (nV/sqrt(Hz)).",
    )
    parser.add_argument(
        "--en-out-flicker-1hz-nv-per-sqrt-hz",
        type=float,
        default=200.0,
        dest="en_out_flicker_1hz_nv",
        help="Stage-2 output-referred flicker density at 1 Hz (nV/sqrt(Hz)).",
    )
    parser.add_argument(
        "--en-out-flicker-ef",
        type=float,
        default=1.0,
        help="Stage-2 output flicker exponent EF.",
    )
    parser.add_argument("--g-switch-init", type=float, default=10.0, help="Initial PGA gain.")
    parser.add_argument("--g-switch-final", type=float, default=100.0, help="Final PGA gain.")


def build_inamp_config(args: argparse.Namespace) -> InAmpConfig:
    """Build ``InAmpConfig`` from parsed CLI arguments."""
    ideal = bool(getattr(args, "ideal", False))
    en_in_white_nv = getattr(args, "en_white_nv", None)
    en_in_white = (
        0.0
        if ideal
        else (9.0e-9 if en_in_white_nv is None else float(en_in_white_nv) * 1.0e-9)
    )
    en_in_flicker_ef = float(getattr(args, "en_flicker_ef", 1.0))
    en_in_flicker_1hz_nv = getattr(args, "en_flicker_1hz_nv", None)
    en_flicker_corner_hz = getattr(args, "en_flicker_corner_hz", None)
    if ideal:
        en_in_flicker_1hz = 0.0
    elif en_in_flicker_1hz_nv is not None:
        en_in_flicker_1hz = float(en_in_flicker_1hz_nv) * 1.0e-9
    elif en_flicker_corner_hz is not None:
        en_in_flicker_1hz = en_in_white * float(en_flicker_corner_hz) ** (
            0.5 * en_in_flicker_ef
        )
    else:
        en_in_flicker_1hz = 30.0e-9

    en_out_white = (
        0.0 if ideal else float(getattr(args, "en_out_white_nv", 70.0)) * 1.0e-9
    )
    en_out_flicker_1hz = (
        0.0 if ideal else float(getattr(args, "en_out_flicker_1hz_nv", 200.0)) * 1.0e-9
    )
    en_out_flicker_ef = float(getattr(args, "en_out_flicker_ef", 1.0))

    in_white_pa = getattr(args, "in_white_pa", None)
    in_white = (
        0.0
        if ideal
        else (0.1e-12 if in_white_pa is None else float(in_white_pa) * 1.0e-12)
    )
    in_flicker_1hz_pa = getattr(args, "in_flicker_1hz_pa", None)
    in_flicker_1hz = (
        0.0
        if ideal
        else (
            0.5e-12
            if in_flicker_1hz_pa is None
            else float(in_flicker_1hz_pa) * 1.0e-12
        )
    )
    in_flicker_ef = float(getattr(args, "in_flicker_ef", 1.0))

    return InAmpConfig(
        rf_ohm=args.rf_ohm,
        rg_ohm=args.rg_ohm,
        gain_code=args.gain_code,
        gain_err_pct=0.0 if ideal else args.gain_err_pct,
        gain_tc_ppm_per_c=0.0 if ideal else args.gain_tc_ppm_per_c,
        enable_temp_drift=bool(args.enable_temp_drift) and not ideal,
        temp_c=args.temp_c,
        a0_db=args.a0_db,
        gbw_hz=args.gbw_hz,
        stage2_bw_hz=args.stage2_bw_hz,
        cmrr_g1_db=args.cmrr_g1_db,
        cmrr_max_db=args.cmrr_max_db,
        cmrr_pole_hz=args.cmrr_pole_hz,
        rsource_ohm=args.rsource_ohm,
        rcm_mismatch_pct=0.0 if ideal else args.rcm_mismatch_pct,
        ccm_mismatch_pct=0.0 if ideal else args.ccm_mismatch_pct,
        en_in_white_v_per_sqrt_hz=en_in_white,
        en_in_flicker_1hz_v_per_sqrt_hz=en_in_flicker_1hz,
        en_in_flicker_ef=en_in_flicker_ef,
        en_out_white_v_per_sqrt_hz=en_out_white,
        en_out_flicker_1hz_v_per_sqrt_hz=en_out_flicker_1hz,
        en_out_flicker_ef=en_out_flicker_ef,
        in_white_a_per_sqrt_hz=in_white,
        in_flicker_1hz_a_per_sqrt_hz=in_flicker_1hz,
        in_flicker_ef=in_flicker_ef,
        g_switch_init=args.g_switch_init,
        g_switch_final=args.g_switch_final,
    )

