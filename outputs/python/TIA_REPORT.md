# TIA AC bench

- **Engine:** Python behavioral model (`python`)
- **Generated:** 2026-12-22 17:57:12 UTC
- **Transfer:** Vout / Iin (Ω)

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

### TIA feedback

| Parameter | Value | Unit |
| --- | --- | --- |
| Rf | 100000 | Ω |
| Cf | 1e-13 | F |
| Cs | 0 | F |
| Input | current | — |

## Figures

![Closed-loop transimpedance |Zt| (Ω)](tia_zt.svg)

*Closed-loop transimpedance |Zt| (Ω)*


## Metrics

### TIA (simulated)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `zt_dc_ohm` | 99990 | ohm | reported |
| `zt_dc_db` | 99.9991 | dB | reported |
| `bandwidth_hz` | 5.54231 M | Hz | reported |


## Artifacts

| File | Description |
| --- | --- |
| `tia_zt.svg` | Transimpedance plot (SVG) |
| `tia_zt.csv` | Frequency, |Zt|, Zt (dB), phase |
| `opamp_metrics.json` | Scalar metrics bundle |
