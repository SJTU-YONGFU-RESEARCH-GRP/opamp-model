# AC open-loop bench

- **Engine:** Python behavioral model (`python`)
- **Generated:** 2026-12-25 11:47:08 UTC
- **Noise model:** enabled

### Macromodel parameters

| Parameter | Value | Unit |
| --- | --- | --- |
| A0 | 80 | dB |
| GBW (param) | 1e+07 | Hz |
| Rin | 1e+12 | Ω |
| Cin | 1e-12 | F |
| Rout | 100 | Ω |
| Cout | 2e-12 | F |
| CMRR (param) | 90 | dB |
| PSRR (param) | 80 | dB |
| loop β (STB) | 1 | — |

## Figures

![Open-loop Bode (gain and phase)](ac_bode.svg)

*Open-loop Bode (gain and phase)*

![Input and output impedance vs frequency](impedance.svg)

*Input and output impedance vs frequency*

![Common-mode gain and CMRR vs frequency](cmrr.svg)

*Common-mode gain and CMRR vs frequency*


## Metrics

### AC / open-loop (simulated)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `a0_db` | 80 | dB | reported |
| `gbw_hz` | 10 M | Hz | reported |
| `phase_margin_deg` | 90.0057 | deg | reported |
| `gain_margin_db` | — | dB | reported |
| `peak_db` | 0.0095591 | dB | reported |
| `peak_freq_hz` | 1 M | Hz | reported |

### Impedance

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `zin_ohm` | 1.57177e+11 | ohm | reported |
| `zout_ohm` | 100 | ohm | reported |
| `rin_ohm` | 1e+12 | ohm | param |
| `cin_f` | 1e-12 | F | param |
| `rout_ohm` | 100 | ohm | param |
| `cout_f` | 2e-12 | F | param |

### CMRR / PSRR

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `cmrr_db` | 90 | dB | reported |
| `psrr_db` | 79.9996 | dB | reported |
| `psrr_hf_db` | 39.9996 | dB | reported |
| `acm_db` | -10 | dB | reported |
| `psrr_vs_f` | 79.9996 | dB | reported |

### Noise

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `en_white_v_per_sqrt_hz` | 5e-09 | V/sqrt(Hz) | param |
| `en_flicker_1hz_v_per_sqrt_hz` | 5e-08 | V/sqrt(Hz) | param |
| `en_flicker_corner_hz` | 100 | Hz | param |
| `integrated_noise_rms_v` | 0.00238848 | V | reported |
| `en_in_spot_1khz_v_per_sqrt_hz` | 5.24404e-09 | V/sqrt(Hz) | reported |
| `en_out_spot_1khz_v_per_sqrt_hz` | 3.7081e-05 | V/sqrt(Hz) | reported |

### Large-signal

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `slew_pos_vps` | 9.99109e+06 | V/s | reported |
| `slew_neg_vps` | -9.03233e+06 | V/s | reported |
| `thd_db` | -46.0189 | dB | reported |
| `hd2_db` | -46.0355 | dB | reported |
| `hd3_db` | -71.007 | dB | reported |


## Artifacts

| File | Description |
| --- | --- |
| `ac_bode.svg` | Bode plot (SVG) |
| `impedance.svg` | Impedance plot (SVG) |
| `cmrr.svg` | ACM / CMRR plot (SVG) |
| `cmrr.csv` | Frequency, ACM (dB), CMRR (dB) |
| `ac_bode.csv` | Frequency, gain (dB), phase (deg) |
| `opamp_metrics.json` | Scalar metrics bundle |

> CMRR/PSRR/noise/large-signal entries marked **param** or **planned** are documented in `docs/metrics_catalog.md`.
