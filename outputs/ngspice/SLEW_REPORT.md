# TRAN slew-rate bench

- **Engine:** ngspice netlist (`ngspice`)
- **Generated:** 2026-12-25 11:48:32 UTC
- **Extraction:** 10–90 % output swing (see `tran.extract_slew_rate`)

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

## Transient noise

White input density: **5 nV/√Hz**; flicker @ 1 Hz: **50 nV/√Hz** (ef=1); flicker corner: **100 Hz**; seed=1.
Input-referred noise RMS on the step window: **0.0001127 V**. Dashed curves show the noise-free step; solid curves include noise (clipped to the output swing).

## Figures

![Unity-gain step response (SR+ / SR−)](slew.svg)

*Unity-gain step response (SR+ / SR−)*

![Input-referred noise samples](slew_noise.svg)

*Input-referred noise samples*


## Metrics

### Large-signal / slew (measured)

| Metric | Value | Unit | Status |
| --- | --- | --- | --- |
| `slew_pos_vps` | 9.99832e+06 | V/s | reported |
| `slew_neg_vps` | -8.98462e+06 | V/s | reported |
| `thd_db` | -46.0221 | dB | reported |
| `hd2_db` | -46.0382 | dB | reported |
| `hd3_db` | -71.1309 | dB | reported |


## Artifacts

| File | Description |
| --- | --- |
| `slew.svg` | Step response plot (SVG) |
| `slew_noise.svg` | Transient noise trace (SVG) |
| `slew_step.csv` | Time, Vout (positive step), Vout (negative step) |
| `opamp_metrics.json` | Scalar metrics bundle |
