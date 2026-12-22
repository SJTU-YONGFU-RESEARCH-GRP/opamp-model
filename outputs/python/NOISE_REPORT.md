# Noise bench

- **Engine:** Python behavioral model (`python`)
- **Generated:** 2026-12-22 17:57:03 UTC
- **Noise model:** enabled
- **Analysis band:** 1 Hz – 1e+08 Hz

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

## Noise model

White input density: **5 nV/√Hz**; flicker @ 1 Hz: **50 nV/√Hz** (ef=1); flicker corner: **100 Hz**; seed=1.

The breakdown plot separates **white** and **flicker** contributions at the input and output. Total density follows RSS combination; the vertical marker shows the flicker corner (**100 Hz**) where white and flicker intersect.

## Figures

![Output-referred noise spectrum](noise_spectrum.svg)

*Output-referred noise spectrum*

![White / flicker / total noise density (input and output)](noise_breakdown.svg)

*White / flicker / total noise density (input and output)*


## Metrics

### Noise (simulated)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `en_white_v_per_sqrt_hz` | 5e-09 | V/sqrt(Hz) | param |
| `en_flicker_1hz_v_per_sqrt_hz` | 5e-08 | V/sqrt(Hz) | param |
| `en_flicker_corner_hz` | 100 | Hz | param |
| `en_in_spot_1khz_v_per_sqrt_hz` | 5.24404e-09 | V/sqrt(Hz) | reported |
| `en_out_spot_1khz_v_per_sqrt_hz` | 3.7081e-05 | V/sqrt(Hz) | reported |
| `integrated_noise_rms_v` | 0.00238848 | V | reported |


## Artifacts

| File | Description |
| --- | --- |
| `noise_spectrum.svg` | Noise spectrum plot (SVG) |
| `noise_breakdown.svg` | White/flicker breakdown plot (SVG) |
| `noise_breakdown.csv` | Per-frequency white/flicker/total densities |
| `noise_spectrum.csv` | Frequency, output noise density (V/√Hz) |
| `opamp_metrics.json` | Scalar metrics bundle |
