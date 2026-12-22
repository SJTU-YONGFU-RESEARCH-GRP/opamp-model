# opamp-model — ngspice netlist

- **Engine:** `ngspice`
- **Generated:** 2026-12-22 17:57:53 UTC
- **Output directory:** `ngspice/`

- **TRAN scaffold:** `ngspice` runs a minimal netlist (`.op` only); waveforms and extracted metrics use the **Python behavioral TRAN** model until full SPICE macromodel TRAN netlists exist. See `docs/MODEL.md`.

## Bench reports

- [AC open-loop](AC_REPORT.md)
- [AC gain peaking](AC_COMP_REPORT.md)
- [STB loop gain](STB_REPORT.md)
- [PSRR](PSRR_REPORT.md)
- [Noise](NOISE_REPORT.md)
- [TRAN slew rate](SLEW_REPORT.md)
- [THD](THD_REPORT.md)
- [TIA AC](TIA_REPORT.md)

## Figures

![Open-loop Bode](ac_bode.svg)

*Open-loop Bode*

![Gain peaking near GBW](ac_comp.svg)

*Gain peaking near GBW*

![Impedance](impedance.svg)

*Impedance*

![ACM / CMRR](cmrr.svg)

*ACM / CMRR*

![Loop-gain Bode](stb_bode.svg)

*Loop-gain Bode*

![PSRR](psrr.svg)

*PSRR*

![Output noise spectrum](noise_spectrum.svg)

*Output noise spectrum*

![Noise white/flicker breakdown](noise_breakdown.svg)

*Noise white/flicker breakdown*

![Step response / slew](slew.svg)

*Step response / slew*

![Transient noise on step bench](slew_noise.svg)

*Transient noise on step bench*

![THD sine waveform](thd_waveform.svg)

*THD sine waveform*

![THD harmonic spectrum](thd_spectrum.svg)

*THD harmonic spectrum*

![TIA transimpedance](tia_zt.svg)

*TIA transimpedance*

## Cross-engine comparison

Peer spread across simulation modules is summarized in [COMPARE_REPORT.md](../COMPARE_REPORT.md) (default **2%** relative tolerance between modules where applicable).

## Combined metrics (CLI summary)

```text
Engine: ngspice

AC / open-loop
  a0_db: 80 dB  [reported] (ngspice_wrdata)
  gbw_hz: 1e+07 Hz  [reported] (ngspice_wrdata)
  phase_margin_deg: 90.0057 deg  [reported] (ngspice_wrdata)
  gain_margin_db: — dB  [reported] (ngspice_wrdata)
  peak_db: -0.00158447 dB  [reported] (ngspice_wrdata)
  peak_freq_hz: 501187 Hz  [reported] (ngspice_wrdata)

STB / loop gain
  a0_db: 80 dB  [reported] (ngspice_wrdata)
  gbw_hz: 1e+07 Hz  [reported] (ngspice_wrdata)
  phase_margin_deg: 90.0057 deg  [reported] (ngspice_wrdata)
  gain_margin_db: — dB  [reported] (ngspice_wrdata)

Impedance
  zin_ohm: 1.57177e+11 ohm  [reported] (python_macromodel)
  zout_ohm: 100 ohm  [reported] (python_macromodel)
  rin_ohm: 1e+12 ohm  [param] (OpampConfig)
  cin_f: 1e-12 F  [param] (OpampConfig)
  rout_ohm: 100 ohm  [param] (OpampConfig)
  cout_f: 2e-12 F  [param] (OpampConfig)

CMRR / PSRR
  cmrr_db: 90 dB  [reported] (cmrr_bench)
  psrr_db: 80.0004 dB  [reported] (ngspice_psrr)
  acm_db: -10 dB  [reported] (ngspice_wrdata)
  psrr_vs_f: 80.0004 dB  [reported] (ngspice_psrr)

Noise
  en_white_v_per_sqrt_hz: 5e-09 V/sqrt(Hz)  [param] (OpampNoiseConfig)
  en_flicker_1hz_v_per_sqrt_hz: 5e-08 V/sqrt(Hz)  [param] (OpampNoiseConfig)
  en_flicker_corner_hz: 100 Hz  [param] (OpampNoiseConfig)
  integrated_noise_rms_v: 0.00238848 V  [reported] (ngspice_noise_merge)
  en_in_spot_1khz_v_per_sqrt_hz: 5.24404e-09 V/sqrt(Hz)  [reported] (ngspice_noise_merge)
  en_out_spot_1khz_v_per_sqrt_hz: 3.7081e-05 V/sqrt(Hz)  [reported] (ngspice_noise_merge)

Large-signal
  slew_pos_vps: 1e+07 V/s  [reported] (ngspice_tran_wrdata)
  slew_neg_vps: -9.54599e+06 V/s  [reported] (ngspice_tran_wrdata)
  thd_db: -45.1847 dB  [reported] (ngspice_tran_wrdata)
  hd2_db: -45.1882 dB  [reported] (ngspice_tran_wrdata)
  hd3_db: -87.1301 dB  [reported] (ngspice_tran_wrdata)

TIA
  zt_dc_ohm: 99990 ohm  [reported] (ngspice_wrdata)
  zt_dc_db: 99.9991 dB  [reported] (ngspice_wrdata)
  bandwidth_hz: 5.54231e+06 Hz  [reported] (ngspice_wrdata)

Gm
  gm_s: 0.001 S  [reported] (ngspice_wrdata)
  rout_ohm: 1e+06 ohm  [reported] (ngspice_wrdata)
  gain_db: 60 dB  [reported] (ngspice_wrdata)
  bandwidth_hz: 317566 Hz  [reported] (ngspice_wrdata)
```

## Data files

| File | Description |
| --- | --- |
| `opamp_metrics.json` | All scalar metrics |
| `ac_bode.csv` | AC Bode data |
| `stb_bode.csv` | STB Bode data |
| `cmrr.csv` | ACM / CMRR data |
| `psrr.csv` | PSRR data |
| `noise_spectrum.csv` | Noise spectrum data |
| `noise_breakdown.csv` | White/flicker breakdown data |
| `slew_step.csv` | TRAN step data |
| `thd_waveform.csv` | THD sine waveform |
| `tia_zt.csv` | TIA transimpedance data |
| `logs/` | Simulation logs |
