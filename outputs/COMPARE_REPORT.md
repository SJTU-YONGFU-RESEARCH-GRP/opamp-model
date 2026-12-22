# Cross-engine comparison

Peer spread across simulation modules (`python`, `ngspice`, `spectre`). Relative metrics use a **2%** tolerance between modules unless noted otherwise.

| Metric | python | ngspice | spectre | ref | Spread | Limit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 | 80 | 80 | 80.0001 | 80 | 0.0001373 dB | 0.1 dB | ok |
| GBW | 10 M | 10 M | 10.0002 M | 10 M | 0.001778% | 2% | ok |
| Phase margin | 90.0057 | 90.0057 | 90.0057 | 90 | 9.139e-06° | 2° | ok |
| CMRR | 90 | 90 | 90.0001 | 90 | 0.0001373 dB | — | — |
| PSRR | 80.0004 | 80.0004 | 79.9996 | 80 | 0.0008685 dB | — | — |
| Integrated noise RMS | 0.00238848 | 0.00238848 | 0.00238848 | — | 7.645e-10% | 2% | ok |
| Slew (+) | 9.99267e+06 | 1e+07 | 1e+07 | 1e+07 | 0.07331% | 2% | ok |
| Slew (−) | -9.59457e+06 | -9.54599e+06 | -9.47042e+06 | -1e+07 | 1.302% | 2% | ok |
| THD | -46.0189 | -45.1847 | -46.0512 | — | 0.8665 dB | 1 dB | ok |
| TIA Zt (DC) | 99990 | 99990 | 99999 | — | 0.009049% | 2% | ok |
| gm (DC) | 0.001 | 0.001 | 0.001 | — | 0% | 2% | ok |
| Gm gain (DC) | 60 | 60 | 60 | — | 4.286e-11 dB | — | — |

## Tolerance limits

- **A0:** 0.1 dB
- **GBW:** 2%
- **Phase margin:** 2°
- **Integrated noise RMS:** 2%
- **Slew (+):** 2%
- **Slew (−):** 2%
- **THD:** 1 dB
- **TIA Zt (DC):** 2%
- **gm (DC):** 2%

All checked spreads are within peer-engine limits (default 2% between modules where applicable).
