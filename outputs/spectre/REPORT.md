# opamp-model — Cadence Spectre

- **Engine:** `spectre`
- **Generated:** 2026-12-22 18:03:03 UTC
- **Output directory:** `spectre/`

- **TRAN scaffold:** `spectre` runs a minimal netlist (`.op` only); waveforms and extracted metrics use the **Python behavioral TRAN** model until full SPICE macromodel TRAN netlists exist. See `docs/MODEL.md`.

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
Engine: spectre

AC / open-loop
  a0_db: 80.0001 dB  [reported] (spectre_psf)
  gbw_hz: 1.00002e+07 Hz  [reported] (spectre_psf)
  phase_margin_deg: 90.0057 deg  [reported] (spectre_psf)
  gain_margin_db: — dB  [reported] (spectre_psf)
  peak_db: 0.00957389 dB  [reported] (spectre_psf)
  peak_freq_hz: 1e+06 Hz  [reported] (spectre_psf)

STB / loop gain
  a0_db: 80.0001 dB  [reported] (spectre_psf)
  gbw_hz: 1.00002e+07 Hz  [reported] (spectre_psf)
  phase_margin_deg: 90.0057 deg  [reported] (spectre_psf)
  gain_margin_db: — dB  [reported] (spectre_psf)

Impedance
  zin_ohm: 1.57177e+11 ohm  [reported] (python_macromodel)
  zout_ohm: 100 ohm  [reported] (python_macromodel)
  rin_ohm: 1e+12 ohm  [param] (OpampConfig)
  cin_f: 1e-12 F  [param] (OpampConfig)
  rout_ohm: 100 ohm  [param] (OpampConfig)
  cout_f: 2e-12 F  [param] (OpampConfig)

CMRR / PSRR
  cmrr_db: 90.0001 dB  [reported] (cmrr_bench)
  psrr_db: 79.9996 dB  [reported] (spectre_psrr)
  acm_db: -10 dB  [reported] (spectre_psf)
  psrr_vs_f: 79.9996 dB  [reported] (spectre_psrr)

Noise
  en_white_v_per_sqrt_hz: 5e-09 V/sqrt(Hz)  [param] (OpampNoiseConfig)
  en_flicker_1hz_v_per_sqrt_hz: 5e-08 V/sqrt(Hz)  [param] (OpampNoiseConfig)
  en_flicker_corner_hz: 100 Hz  [param] (OpampNoiseConfig)
  en_in_spot_1khz_v_per_sqrt_hz: 5.24404e-09 V/sqrt(Hz)  [reported] (spectre_noise_merge)
  en_out_spot_1khz_v_per_sqrt_hz: 3.7081e-05 V/sqrt(Hz)  [reported] (spectre_noise_merge)
  integrated_noise_rms_v: 0.00238848 V  [reported] (spectre_noise_merge)

Large-signal
  slew_pos_vps: 1e+07 V/s  [reported] (spectre_tran_psf)
  slew_neg_vps: -9.47042e+06 V/s  [reported] (spectre_tran_psf)
  thd_db: -46.0512 dB  [reported] (spectre_tran_psf)
  hd2_db: -46.071 dB  [reported] (spectre_tran_psf)
  hd3_db: -70.3682 dB  [reported] (spectre_tran_psf)

TIA
  zt_dc_ohm: 99999 ohm  [reported] (spectre_psf)
  zt_dc_db: 99.9999 dB  [reported] (spectre_psf)
  bandwidth_hz: 1097.48 Hz  [reported] (spectre_psf)

Gm
  gm_s: 0.001 S  [reported] (spectre_psf)
  rout_ohm: 1e+06 ohm  [reported] (spectre_psf)
  gain_db: 60 dB  [reported] (spectre_psf)
  bandwidth_hz: 317566 Hz  [reported] (spectre_psf)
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
