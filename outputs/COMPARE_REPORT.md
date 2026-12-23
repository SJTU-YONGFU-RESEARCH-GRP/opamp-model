# Cross-engine comparison

Peer spread across simulation modules (`python`, `ngspice`, `spectre`). Relative metrics use a **2%** tolerance between modules unless noted otherwise.

| Metric | python | ngspice | spectre | ref | Spread | Limit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 | 80 | 80 | 80.0001 | 80 | 0.0001373 dB | 0.1 dB | ok |
| GBW | 10 M | 10 M | 10.0002 M | 10 M | 0.001778% | 2% | ok |
| AC peaking | 0.0095591 | 0.00955912 | 0.00957389 | — | 1.479e-05 dB | 0.5 dB | ok |
| Phase margin | 90.0057 | 90.0057 | 90.0057 | 90 | 9.139e-06° | 2° | ok |
| CMRR | 90 | 90 | 90.0001 | 90 | 0.0001373 dB | — | — |
| PSRR | 79.9996 | 79.9996 | 79.9996 | 80 | 1.086e-08 dB | 1 dB | ok |
| PSRR (HF) | 39.9996 | 39.9996 | 39.9996 | — | 1.129e-08 dB | 1 dB | ok |
| Integrated noise RMS | 0.00238848 | 0.00238848 | 0.00238848 | — | 1.209e-05% | 2% | ok |
| Slew (+) | 9.99109e+06 | 9.99832e+06 | 9.99234e+06 | 1e+07 | 0.07233% | 2% | ok |
| Slew (−) | -9.03233e+06 | -8.98462e+06 | -8.98464e+06 | -1e+07 | 0.5296% | 2% | ok |
| THD | -46.0189 | -45.1847 | -46.0669 | — | 0.8822 dB | 1 dB | ok |
| TIA Zt (DC) | 99990 | 99990 | 99990 | — | 5.253e-07% | 2% | ok |
| TIA BW (−3 dB) | 5.54231 M | 5.54231 M | 5.54231 M | — | 1.472e-07% | 2% | ok |
| gm (DC) | 0.001 | 0.001 | 0.001 | — | 4.935e-10% | 2% | ok |
| Gm gain (DC) | 60 | 60 | 60 | — | 4.286e-11 dB | — | — |
| Gm BW (−3 dB) | 317.566 k | 317.566 k | 317.566 k | — | 1.065e-07% | 2% | ok |

## Tolerance limits

- **A0:** 0.1 dB
- **GBW:** 2%
- **AC peaking:** 0.5 dB
- **Phase margin:** 2°
- **PSRR:** 1 dB
- **PSRR (HF):** 1 dB
- **Integrated noise RMS:** 2%
- **Slew (+):** 2%
- **Slew (−):** 2%
- **THD:** 1 dB
- **TIA Zt (DC):** 2%
- **TIA BW (−3 dB):** 2%
- **gm (DC):** 2%
- **Gm BW (−3 dB):** 2%

All checked spreads are within peer-engine limits (default 2% between modules where applicable).
