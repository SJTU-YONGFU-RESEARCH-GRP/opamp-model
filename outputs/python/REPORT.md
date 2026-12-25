# opamp-model — Python behavioral model

- **Engine:** `python`
- **Generated:** 2026-12-25 11:47:46 UTC
- **Output directory:** `python/`

## Bench reports

- [AC open-loop](AC_REPORT.md)
- [AC gain peaking](AC_COMP_REPORT.md)
- [STB loop gain](STB_REPORT.md)
- [PSRR](PSRR_REPORT.md)
- [Noise](NOISE_REPORT.md)
- [TRAN slew rate](SLEW_REPORT.md)
- [THD](THD_REPORT.md)
- [TIA AC](TIA_REPORT.md)
- [Gm AC](GM_AC_REPORT.md)
- [Reference Buffer (Zout + Kickback)](REFBUF_REPORT.md)
- [Instrumentation Amplifier / PGA](INAMP_REPORT.md)

## Figures

![Open-loop Bode (gain)](ac_bode.svg)

*Open-loop Bode (gain)*

![Open-loop Bode (phase)](ac_bode_phase.svg)

*Open-loop Bode (phase)*

![Gain peaking near GBW (gain)](ac_comp.svg)

*Gain peaking near GBW (gain)*

![Gain peaking near GBW (phase)](ac_comp_phase.svg)

*Gain peaking near GBW (phase)*

![Input impedance |Zin|](impedance.svg)

*Input impedance |Zin|*

![Output impedance |Zout|](impedance_zout.svg)

*Output impedance |Zout|*

![Common-mode gain (ACM)](cmrr.svg)

*Common-mode gain (ACM)*

![CMRR rejection](cmrr_rejection.svg)

*CMRR rejection*

![Loop-gain Bode (gain)](stb_bode.svg)

*Loop-gain Bode (gain)*

![Loop-gain Bode (phase)](stb_bode_phase.svg)

*Loop-gain Bode (phase)*

![PSRR](psrr.svg)

*PSRR*

![Output noise spectrum](noise_spectrum.svg)

*Output noise spectrum*

![Noise white/flicker breakdown (input)](noise_breakdown.svg)

*Noise white/flicker breakdown (input)*

![Noise white/flicker breakdown (output)](noise_breakdown_out.svg)

*Noise white/flicker breakdown (output)*

![Step response / slew](slew.svg)

*Step response / slew*

![Transient noise on step bench](slew_noise.svg)

*Transient noise on step bench*

![THD sine waveform](thd_waveform.svg)

*THD sine waveform*

![THD harmonic spectrum](thd_spectrum.svg)

*THD harmonic spectrum*

![TIA transimpedance (magnitude)](tia_zt.svg)

*TIA transimpedance (magnitude)*

![TIA transimpedance (phase)](tia_zt_phase.svg)

*TIA transimpedance (phase)*

![Gm loaded AC Bode (gain)](gm_ac_bode.svg)

*Gm loaded AC Bode (gain)*

![Gm loaded AC Bode (phase)](gm_ac_bode_phase.svg)

*Gm loaded AC Bode (phase)*

![Gm transconductance vs frequency](gm_vs_f.svg)

*Gm transconductance vs frequency*

![Reference Buffer closed-loop Zout(f)](refbuf_zout.svg)

*Reference Buffer closed-loop Zout(f)*

![Reference Buffer Zout(f) phase](refbuf_zout_phase.svg)

*Reference Buffer Zout(f) phase*

![Reference Buffer SAR kickback recovery](refbuf_kickback.svg)

*Reference Buffer SAR kickback recovery*

![InAmp closed-loop differential Bode (gain)](inamp_ac_bode.svg)

*InAmp closed-loop differential Bode (gain)*

![InAmp closed-loop differential Bode (phase)](inamp_ac_bode_phase.svg)

*InAmp closed-loop differential Bode (phase)*

![InAmp CMRR vs frequency & gain](inamp_cmrr.svg)

*InAmp CMRR vs frequency & gain*

![InAmp dual-stage RTI noise spectrum](inamp_noise.svg)

*InAmp dual-stage RTI noise spectrum*

![InAmp / PGA gain-switch settling transient](inamp_gain_switch.svg)

*InAmp / PGA gain-switch settling transient*

## Cross-engine comparison

Peer spread across simulation modules is summarized in [COMPARE_REPORT.md](../COMPARE_REPORT.md) (default **2%** relative tolerance between modules where applicable).

## Combined metrics (CLI summary)

```text
Engine: python

AC / open-loop
  a0_db: 80 dB  [reported] (python_macromodel)
  gbw_hz: 1e+07 Hz  [reported] (python_macromodel)
  phase_margin_deg: 90.0057 deg  [reported] (python_macromodel)
  gain_margin_db: — dB  [reported] (python_macromodel)
  peak_db: 0.0095591 dB  [reported] (python_macromodel)
  peak_freq_hz: 1e+06 Hz  [reported] (python_macromodel)

STB / loop gain
  a0_db: 80 dB  [reported] (python_macromodel)
  gbw_hz: 1e+07 Hz  [reported] (python_macromodel)
  phase_margin_deg: 90.0057 deg  [reported] (python_macromodel)
  gain_margin_db: — dB  [reported] (python_macromodel)

Impedance
  zin_ohm: 1.57177e+11 ohm  [reported] (python_macromodel)
  zout_ohm: 100 ohm  [reported] (python_macromodel)
  rin_ohm: 1e+12 ohm  [param] (OpampConfig)
  cin_f: 1e-12 F  [param] (OpampConfig)
  rout_ohm: 100 ohm  [param] (OpampConfig)
  cout_f: 2e-12 F  [param] (OpampConfig)

CMRR / PSRR
  cmrr_db: 90 dB  [reported] (macromodel)
  psrr_db: 79.9996 dB  [reported] (psrr_macromodel)
  psrr_hf_db: 39.9996 dB  [reported] (psrr_macromodel)
  acm_db: -10 dB  [reported] (python_macromodel)
  psrr_vs_f: 79.9996 dB  [reported] (psrr_macromodel)

Noise
  en_white_v_per_sqrt_hz: 5e-09 V/sqrt(Hz)  [param] (OpampNoiseConfig)
  en_flicker_1hz_v_per_sqrt_hz: 5e-08 V/sqrt(Hz)  [param] (OpampNoiseConfig)
  en_flicker_corner_hz: 100 Hz  [param] (OpampNoiseConfig)
  integrated_noise_rms_v: 0.00238848 V  [reported] (python_macromodel)
  en_in_spot_1khz_v_per_sqrt_hz: 5.24404e-09 V/sqrt(Hz)  [reported] (python_macromodel)
  en_out_spot_1khz_v_per_sqrt_hz: 3.7081e-05 V/sqrt(Hz)  [reported] (python_macromodel)

Large-signal
  slew_pos_vps: 9.99109e+06 V/s  [reported] (python_macromodel)
  slew_neg_vps: -9.03233e+06 V/s  [reported] (python_macromodel)
  thd_db: -46.0189 dB  [reported] (python_macromodel)
  hd2_db: -46.0355 dB  [reported] (python_macromodel)
  hd3_db: -71.007 dB  [reported] (python_macromodel)

TIA
  zt_dc_ohm: 99990 ohm  [reported] (python_macromodel)
  zt_dc_db: 99.9991 dB  [reported] (python_macromodel)
  bandwidth_hz: 5.54231e+06 Hz  [reported] (python_macromodel)

Gm
  gm_s: 0.001 S  [reported] (python_macromodel)
  rout_ohm: 1e+06 ohm  [reported] (python_macromodel)
  gain_db: 60 dB  [reported] (python_macromodel)
  bandwidth_hz: 317566 Hz  [reported] (python_macromodel)

RefBuf
  zout_dc_ohm: 0.0049995 ohm  [reported] (python_macromodel)
  zout_peak_ohm: 6.32542 ohm  [reported] (python_macromodel)
  zout_peak_freq_hz: 501187 Hz  [reported] (python_macromodel)
  peaking_db: 16.1924 dB  [reported] (python_macromodel)
  droop_peak_v: 0.0011396 V  [reported] (python_macromodel)
  settling_time_s: 2.81453e-06 s  [reported] (python_macromodel)
  lsb_error_band_v: 1.90735e-05 V  [param] (RefBufConfig)

InAmp / PGA
  gain_dc_v_per_v: 9.999 V/V  [reported] (python_macromodel)
  gain_dc_db: 19.9991 dB  [reported] (python_macromodel)
  bandwidth_hz: 960899 Hz  [reported] (python_macromodel)
  cmrr_dc_db: 99.9991 dB  [reported] (python_macromodel)
  cmrr_hf_db: 59.9555 dB  [reported] (python_macromodel)
  en_rti_1khz_v_per_sqrt_hz: 1.14591e-08 V/sqrt(Hz)  [reported] (python_macromodel)
  integrated_noise_rms_v: 0.000219696 V  [reported] (python_macromodel)
  switch_settling_time_s: 1.46812e-05 s  [reported] (python_macromodel)
```

## Data files

| File | Description |
| --- | --- |
| `opamp_metrics.json` | All scalar metrics |
| `ac_bode.csv` | AC Bode data |
| `ac_comp_bode.csv` | AC peaking Bode data |
| `stb_bode.csv` | STB Bode data |
| `cmrr.csv` | ACM / CMRR data |
| `psrr.csv` | PSRR data |
| `noise_spectrum.csv` | Noise spectrum data |
| `noise_breakdown.csv` | White/flicker breakdown data |
| `slew_step.csv` | TRAN step data |
| `thd_waveform.csv` | THD sine waveform |
| `tia_zt.csv` | TIA transimpedance data |
| `gm_ac_bode.csv` | Gm AC Bode & gm data |
| `refbuf_zout.csv` | Reference Buffer Zout(f) data |
| `refbuf_kickback.csv` | Reference Buffer SAR kickback waveform |
| `inamp_ac_bode.csv` | InAmp differential AC Bode data |
| `inamp_cmrr.csv` | InAmp CMRR vs frequency data |
| `inamp_noise.csv` | InAmp dual-stage noise spectrum |
| `inamp_gain_switch.csv` | InAmp / PGA gain-switch transient |
| `logs/` | Simulation logs |
