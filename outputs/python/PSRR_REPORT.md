# PSRR bench

- **Engine:** Python behavioral model (`python`)
- **Generated:** 2026-12-23 08:38:20 UTC
- **PSRR pole:** 100 Hz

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

![PSRR vs frequency](psrr.svg)

*PSRR vs frequency*


## Metrics

### CMRR / PSRR

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `cmrr_db` | 90 | dB | reported |
| `psrr_db` | 79.9996 | dB | reported |
| `psrr_hf_db` | 39.9996 | dB | reported |
| `acm_db` | -10 | dB | reported |
| `psrr_vs_f` | 79.9996 | dB | reported |


## Artifacts

| File | Description |
| --- | --- |
| `psrr.svg` | PSRR plot (SVG) |
| `psrr.csv` | Frequency, PSRR (dB) |
| `opamp_metrics.json` | Scalar metrics bundle |
