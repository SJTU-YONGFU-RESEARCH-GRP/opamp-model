# Noise bench

- **Engine:** Python behavioral model (`python`)
- **Generated:** 2026-12-22 16:12:59 UTC
- **Noise model:** disabled (--ideal)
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

Noise disabled (`--ideal` or zero density parameters).

## Figures

![Output-referred noise spectrum](noise_spectrum.svg)

*Output-referred noise spectrum*

![White / flicker / total noise density (input and output)](noise_breakdown.svg)

*White / flicker / total noise density (input and output)*


## Metrics

### Noise (simulated)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `en_white_v_per_sqrt_hz` | 0 | V/sqrt(Hz) | ideal |
| `en_flicker_1hz_v_per_sqrt_hz` | — | V/sqrt(Hz) | ideal |
| `en_flicker_corner_hz` | — | Hz | ideal |
| `en_in_spot_1khz_v_per_sqrt_hz` | 0 | V/sqrt(Hz) | reported |
| `en_out_spot_1khz_v_per_sqrt_hz` | 0 | V/sqrt(Hz) | reported |
| `integrated_noise_rms_v` | 0 | V | reported |


## Artifacts

| File | Description |
| --- | --- |
| `noise_spectrum.svg` | Noise spectrum plot (SVG) |
| `noise_breakdown.svg` | White/flicker breakdown plot (SVG) |
| `noise_breakdown.csv` | Per-frequency white/flicker/total densities |
| `noise_spectrum.csv` | Frequency, output noise density (V/√Hz) |
| `opamp_metrics.json` | Scalar metrics bundle |
