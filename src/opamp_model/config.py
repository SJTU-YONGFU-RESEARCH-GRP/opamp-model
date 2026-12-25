"""Configuration dataclasses for op-amp, TIA, Gm, RefBuf, and InAmp macromodels."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

_UNSET: object = object()


@dataclass(frozen=True)
class BenchSweepConfig:
    """Log-spaced frequency sweep defaults (AC, STB, noise, PSRR)."""

    f_start_hz: float = 1.0
    f_stop_hz: float = 100.0e6
    points_per_decade: int = 10

    @property
    def num_decades(self) -> float:
        """Return number of frequency decades in the sweep."""
        if self.f_start_hz <= 0.0 or self.f_stop_hz <= 0.0:
            return 0.0
        return math.log10(self.f_stop_hz / self.f_start_hz)


@dataclass(frozen=True)
class OpampConfig:
    """Small- and large-signal parameters for the voltage op-amp core."""

    a0_db: float = 80.0
    gbw_hz: float = 10.0e6
    fp2_hz: float = 0.0
    fp3_hz: float = 0.0
    fz_hz: float = 0.0
    cmrr_db: float = 90.0
    cmrr_pole_hz: float = 0.0
    psrr_db: float = 80.0
    psrr_pole_hz: float = 100.0
    psrr_minus_db: float = 0.0
    psrr_minus_pole_hz: float = 0.0
    rin_ohm: float = 1.0e12
    cin_f: float = 1.0e-12
    rcm_ohm: float = 0.0
    ccm_f: float = 0.0
    rout_ohm: float = 100.0
    cout_f: float = 2.0e-12
    vos_v: float = 0.0
    ib_a: float = 0.0
    ios_a: float = 0.0
    iq_a: float = 0.0
    isc_a: float = 0.0
    enable_internal_rout: bool = False
    voh_drop_v: float = 0.0
    vol_drop_v: float = 0.0
    enable_temp_drift: bool = False
    tnom_c: float = 25.0
    vos_tc_v_per_c: float = 0.0
    sr_tc_per_c: float = 0.0
    isc_tc_per_c: float = 0.0
    cmrr_tc_db_per_c: float = 0.0
    psrr_tc_db_per_c: float = 0.0
    vswing_high_v: float = 1.0
    vswing_low_v: float = -1.0
    icl_max_a: float = 10.0e-3
    slew_pos_vps: float = 10.0e6
    slew_neg_vps: float = -10.0e6
    nl_a2: float = 0.0
    nl_a3: float = 0.0
    vdd_v: float = 1.8
    vss_v: float = 0.0
    vcm_v: float = 0.9
    loop_beta: float = 1.0
    sweep: BenchSweepConfig = field(default_factory=BenchSweepConfig)

    @property
    def a0_linear(self) -> float:
        """Return open-loop voltage gain (V/V)."""
        return 10.0 ** (self.a0_db / 20.0)

    @property
    def cmrr_linear(self) -> float:
        """Return common-mode rejection ratio (V/V)."""
        return 10.0 ** (self.cmrr_db / 20.0)

    @property
    def psrr_linear(self) -> float:
        """Return positive power-supply rejection ratio (V/V)."""
        return 10.0 ** (self.psrr_db / 20.0)

    @property
    def psrr_minus_linear(self) -> float:
        """Return negative power-supply rejection ratio (V/V); 1e30 when disabled."""
        if self.psrr_minus_db <= 0.0:
            return 1.0e30
        return 10.0 ** (self.psrr_minus_db / 20.0)


@dataclass(frozen=True)
class OpampNoiseConfig:
    """Input- and output-referred noise parameters."""

    en_white_v_per_sqrt_hz: float = 5.0e-9
    en_flicker_1hz_v_per_sqrt_hz: float = 50.0e-9
    en_flicker_ef: float = 1.0
    kf: float = 0.0
    af: float = 1.0
    bias_current_a: float = 0.0
    in_white_a_per_sqrt_hz: float = 0.0
    in_flicker_1hz_a_per_sqrt_hz: float = 0.0
    in_flicker_ef: float = 1.0
    noise_seed: int = 1

    def __init__(
        self,
        *,
        en_white_v_per_sqrt_hz: float = 5.0e-9,
        en_flicker_1hz_v_per_sqrt_hz: float | object = _UNSET,
        en_flicker_ef: float = 1.0,
        kf: float = 0.0,
        af: float = 1.0,
        bias_current_a: float = 0.0,
        in_white_a_per_sqrt_hz: float = 0.0,
        in_flicker_1hz_a_per_sqrt_hz: float | object = _UNSET,
        in_flicker_ef: float = 1.0,
        noise_seed: int = 1,
        en_flicker_at_1hz_v_per_sqrt_hz: float | object = _UNSET,
        en_flicker_corner_hz: float | object = _UNSET,
        in_flicker_at_1hz_a_per_sqrt_hz: float | object = _UNSET,
        in_flicker_corner_hz: float | object = _UNSET,
    ) -> None:
        """Build noise config; legacy flicker kwargs preserve prior spectra."""
        ef = float(en_flicker_ef)
        in_ef = float(in_flicker_ef)
        if en_flicker_1hz_v_per_sqrt_hz is not _UNSET:
            en_1hz = float(en_flicker_1hz_v_per_sqrt_hz)
        elif en_flicker_at_1hz_v_per_sqrt_hz is not _UNSET:
            at_1hz = float(en_flicker_at_1hz_v_per_sqrt_hz)
            corner = (
                100.0
                if en_flicker_corner_hz is _UNSET
                else float(en_flicker_corner_hz)
            )
            en_1hz = at_1hz * corner ** (ef / 2.0)
        elif en_flicker_corner_hz is not _UNSET:
            corner = float(en_flicker_corner_hz)
            en_1hz = en_white_v_per_sqrt_hz * corner ** (ef / 2.0)
        elif kf > 0.0:
            en_1hz = 0.0
        else:
            en_1hz = 50.0e-9

        if in_flicker_1hz_a_per_sqrt_hz is not _UNSET:
            in_1hz = float(in_flicker_1hz_a_per_sqrt_hz)
        elif in_flicker_at_1hz_a_per_sqrt_hz is not _UNSET:
            at_1hz = float(in_flicker_at_1hz_a_per_sqrt_hz)
            corner = (
                100.0
                if in_flicker_corner_hz is _UNSET
                else float(in_flicker_corner_hz)
            )
            in_1hz = at_1hz * corner ** (in_ef / 2.0)
        else:
            in_1hz = 0.0

        object.__setattr__(self, "en_white_v_per_sqrt_hz", en_white_v_per_sqrt_hz)
        object.__setattr__(self, "en_flicker_1hz_v_per_sqrt_hz", en_1hz)
        object.__setattr__(self, "en_flicker_ef", ef)
        object.__setattr__(self, "kf", kf)
        object.__setattr__(self, "af", af)
        object.__setattr__(self, "bias_current_a", bias_current_a)
        object.__setattr__(self, "in_white_a_per_sqrt_hz", in_white_a_per_sqrt_hz)
        object.__setattr__(self, "in_flicker_1hz_a_per_sqrt_hz", in_1hz)
        object.__setattr__(self, "in_flicker_ef", in_ef)
        object.__setattr__(self, "noise_seed", noise_seed)

    @property
    def en_flicker_at_1hz_v_per_sqrt_hz(self) -> float:
        """Deprecated alias for ``en_flicker_1hz_v_per_sqrt_hz``."""
        return self.en_flicker_1hz_v_per_sqrt_hz

    @property
    def en_flicker_corner_hz(self) -> float:
        """Flicker corner (Hz) where white and flicker densities intersect."""
        from opamp_model.noise import flicker_corner_frequency

        return flicker_corner_frequency(self)

    @property
    def in_flicker_at_1hz_a_per_sqrt_hz(self) -> float:
        """Deprecated alias for ``in_flicker_1hz_a_per_sqrt_hz``."""
        return self.in_flicker_1hz_a_per_sqrt_hz

    @property
    def in_flicker_corner_hz(self) -> float:
        """Input-current flicker corner (Hz)."""
        from opamp_model.noise import in_flicker_corner_frequency

        return in_flicker_corner_frequency(self)

    @property
    def enabled(self) -> bool:
        """Return True when any noise mechanism is active."""
        return (
            self.en_white_v_per_sqrt_hz > 0.0
            or self.en_flicker_1hz_v_per_sqrt_hz > 0.0
            or self.kf > 0.0
            or self.in_white_a_per_sqrt_hz > 0.0
            or self.in_flicker_1hz_a_per_sqrt_hz > 0.0
        )


@dataclass(frozen=True)
class TiaConfig:
    """Transimpedance amplifier feedback network."""

    rf_ohm: float = 100.0e3
    cf_f: float = 100.0e-15
    cs_f: float = 0.0
    current_input: bool = True


@dataclass(frozen=True)
class GmConfig:
    """Transconductance stage parameters."""

    gm_s: float = 1.0e-3
    rout_ohm: float = 1.0e6
    cout_f: float = 500.0e-15


# Programmable PGA gain-code lookup table (GAIN_CODE=0 uses external RG across rg1/rg2).
INAMP_GAIN_CODE_TABLE: dict[int, float] = {
    1: 1.0,
    2: 2.0,
    3: 5.0,
    4: 10.0,
    5: 20.0,
    6: 50.0,
    7: 100.0,
    8: 1000.0,
}


@dataclass(frozen=True)
class RefBufConfig:
    """SAR ADC reference buffer macromodel and kickback bench parameters."""

    vref_v: float = 2.5
    a0_db: float = 80.0
    gbw_hz: float = 10.0e6
    fp2_hz: float = 0.0
    rout_ol_ohm: float = 50.0
    cload_f: float = 100.0e-9
    esr_ohm: float = 1.0
    vdd_v: float = 5.0
    vss_v: float = 0.0
    vos_v: float = 0.0
    vos_tc_v_per_c: float = 0.0
    enable_temp_drift: bool = False
    tnom_c: float = 25.0
    temp_c: float = 25.0
    slew_vps: float = 0.0
    isc_a: float = 0.0
    iq_a: float = 0.0
    psrr_db: float = 0.0
    psrr_pole_hz: float = 100.0
    # SAR capacitive-DAC kickback stimulus & N-bit settling parameters
    q_kick_c: float = 20.0e-12
    t_kick_s: float = 20.0e-9
    t_edge_s: float = 1.0e-9
    t_delay_s: float = 100.0e-9
    kick_mode: str = "pulse"  # "pulse" (charge injection) or "step" (load step)
    kick_step_a: float = 1.0e-3
    adc_bits: int = 16
    lsb_tol: float = 0.5
    duration_s: float = 15.0e-6
    dt_s: float = 5.0e-9
    sweep: BenchSweepConfig = field(default_factory=BenchSweepConfig)

    @property
    def a0_linear(self) -> float:
        """Return open-loop DC gain (V/V)."""
        return 10.0 ** (self.a0_db / 20.0)

    @property
    def lsb_v(self) -> float:
        """Return 1 LSB voltage for ``adc_bits`` at full-scale ``vref_v``."""
        return self.vref_v / float(1 << self.adc_bits)

    @property
    def settling_band_v(self) -> float:
        """Return target settling error half-band (e.g. 0.5 LSB @ 16-bit)."""
        return self.lsb_tol * self.lsb_v

    @property
    def i_kick_peak_a(self) -> float:
        """Return peak kickback current (A) delivering ``q_kick_c`` over ``t_kick_s``."""
        if self.kick_mode == "step":
            return self.kick_step_a
        return self.q_kick_c / max(self.t_kick_s, 1.0e-15)


@dataclass(frozen=True)
class InAmpConfig:
    """3-opamp Instrumentation Amplifier / PGA macromodel parameters (AD620-compatible)."""

    # Gain equation: G = 1 + 2*RF/RG (or programmable GAIN_CODE in 1..8)
    rf_ohm: float = 24.7e3
    rg_ohm: float = 49.4e3 / 9.0  # exact G = 10 with AD620 RF = 24.7 kOhm
    gain_code: int = 0
    gain_err_pct: float = 0.0
    gain_tc_ppm_per_c: float = 0.0
    enable_temp_drift: bool = False
    tnom_c: float = 25.0
    temp_c: float = 25.0
    # Stage-1 & Stage-2 dynamics
    a0_db: float = 100.0
    gbw_hz: float = 10.0e6
    stage2_bw_hz: float = 5.0e6
    # CMRR vs gain and frequency (scales +20 dB/dec with G up to optional cmrr_max_db)
    cmrr_g1_db: float = 80.0
    cmrr_max_db: float = 0.0
    cmrr_pole_hz: float = 1.0e3
    # Input impedance & mismatch
    rin_diff_ohm: float = 10.0e9
    cin_diff_f: float = 2.0e-12
    rcm_ohm: float = 10.0e9
    ccm_f: float = 2.0e-12
    rcm_mismatch_pct: float = 0.0
    ccm_mismatch_pct: float = 0.0
    rsource_ohm: float = 0.0
    # DC precision
    vos_in_v: float = 0.0
    vos_in_tc_v_per_c: float = 0.0
    vos_out_v: float = 0.0
    vos_out_tc_v_per_c: float = 0.0
    ib_a: float = 0.0
    ios_a: float = 0.0
    # Dual-stage voltage & current noise
    en_in_white_v_per_sqrt_hz: float = 9.0e-9
    en_in_flicker_1hz_v_per_sqrt_hz: float = 30.0e-9
    en_in_flicker_ef: float = 1.0
    en_out_white_v_per_sqrt_hz: float = 70.0e-9
    en_out_flicker_1hz_v_per_sqrt_hz: float = 200.0e-9
    en_out_flicker_ef: float = 1.0
    in_white_a_per_sqrt_hz: float = 0.1e-12
    in_flicker_1hz_a_per_sqrt_hz: float = 0.5e-12
    in_flicker_ef: float = 1.0
    # Output stage & supplies
    rout_ohm: float = 50.0
    cout_f: float = 2.0e-12
    vdd_v: float = 5.0
    vss_v: float = -5.0
    vref_v: float = 0.0
    vcm_v: float = 0.0
    iq_a: float = 0.0
    # PGA gain-switch settling transient parameters
    g_switch_init: float = 10.0
    g_switch_final: float = 100.0
    vdiff_switch_v: float = 10.0e-3
    switch_time_s: float = 1.0e-6
    switch_edge_s: float = 10.0e-9
    switch_duration_s: float = 20.0e-6
    switch_dt_s: float = 10.0e-9
    settle_tol_pct: float = 0.01
    sweep: BenchSweepConfig = field(default_factory=BenchSweepConfig)

    @property
    def ideal_gain(self) -> float:
        """Return ideal closed-loop gain ``1 + 2*RF/RG`` (or PGA code gain)."""
        if self.gain_code > 0:
            if self.gain_code not in INAMP_GAIN_CODE_TABLE:
                msg = f"Unsupported InAmp gain_code={self.gain_code}; expected 0 or 1..8."
                raise ValueError(msg)
            return INAMP_GAIN_CODE_TABLE[self.gain_code]
        if self.rg_ohm <= 0.0 or math.isinf(self.rg_ohm):
            return 1.0
        return 1.0 + 2.0 * self.rf_ohm / self.rg_ohm

    @property
    def effective_rg_ohm(self) -> float:
        """Return effective gain resistor RG (inf when G == 1)."""
        g = self.ideal_gain
        if g <= 1.0:
            return math.inf
        return 2.0 * self.rf_ohm / (g - 1.0)

    @property
    def gain_error_fraction(self) -> float:
        """Return fractional gain error including temperature drift."""
        dt = (self.temp_c - self.tnom_c) if self.enable_temp_drift else 0.0
        return (self.gain_err_pct * 1.0e-2) + (self.gain_tc_ppm_per_c * 1.0e-6 * dt)

    @property
    def nominal_gain(self) -> float:
        """Return nominal gain including gain error and temperature drift."""
        return self.ideal_gain * (1.0 + self.gain_error_fraction)

    @property
    def a0_linear(self) -> float:
        """Return stage-1 op-amp DC open-loop gain (V/V)."""
        return 10.0 ** (self.a0_db / 20.0)

    @property
    def cmrr_g1_linear(self) -> float:
        """Return stage-2 G=1 CMRR (V/V)."""
        return 10.0 ** (self.cmrr_g1_db / 20.0)

    @property
    def cmrr_max_linear(self) -> float:
        """Return input-stage CMRR ceiling (V/V); inf when disabled (0)."""
        if self.cmrr_max_db <= 0.0:
            return math.inf
        return 10.0 ** (self.cmrr_max_db / 20.0)

    @property
    def rcm_p_ohm(self) -> float:
        """Return non-inverting input common-mode resistance with mismatch."""
        delta = 0.5 * self.rcm_mismatch_pct * 1.0e-2
        return self.rcm_ohm * max(1.0 + delta, 1.0e-6)

    @property
    def rcm_n_ohm(self) -> float:
        """Return inverting input common-mode resistance with mismatch."""
        delta = 0.5 * self.rcm_mismatch_pct * 1.0e-2
        return self.rcm_ohm * max(1.0 - delta, 1.0e-6)

    @property
    def ccm_p_f(self) -> float:
        """Return non-inverting input common-mode capacitance with mismatch."""
        delta = 0.5 * self.ccm_mismatch_pct * 1.0e-2
        return self.ccm_f * max(1.0 + delta, 0.0)

    @property
    def ccm_n_f(self) -> float:
        """Return inverting input common-mode capacitance with mismatch."""
        delta = 0.5 * self.ccm_mismatch_pct * 1.0e-2
        return self.ccm_f * max(1.0 - delta, 0.0)

    @property
    def noise_enabled(self) -> bool:
        """Return True when any InAmp noise term is active."""
        return (
            self.en_in_white_v_per_sqrt_hz > 0.0
            or self.en_in_flicker_1hz_v_per_sqrt_hz > 0.0
            or self.en_out_white_v_per_sqrt_hz > 0.0
            or self.en_out_flicker_1hz_v_per_sqrt_hz > 0.0
            or self.in_white_a_per_sqrt_hz > 0.0
            or self.in_flicker_1hz_a_per_sqrt_hz > 0.0
        )
