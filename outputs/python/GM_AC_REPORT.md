# Gm AC bench

- **Engine:** Python behavioral model (`python`)

## Macromodel

| Parameter | Value | Unit |
| --- | --- | --- |
| gm | 0.001 | S |
| Rout | 1e+06 | Ω |
| Cout | 5e-13 | F |

Loaded transfer: ``V_out / V_diff = -gm · (Rout || Cout)``.

## Metrics

| Metric | Value | Unit |
| --- | --- | --- |
| gm | 0.001 | S |
| Rout | 1e+06 | Ω |
| Gain (DC) | 60 | dB |
| Bandwidth (−3 dB) | 317566 | Hz |

## Figures

![Loaded Bode](gm_ac_bode.svg)

![gm vs f](gm_vs_f.svg)

## Artifacts

| File | Description |
| --- | --- |
| `gm_ac_bode.csv` | frequency, gain_db, phase_deg, gm_s |
| `gm_ac_bode.svg` | Loaded transfer Bode |
| `gm_vs_f.svg` | gm vs frequency |
