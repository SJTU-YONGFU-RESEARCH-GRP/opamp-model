# Changelog — `opamp-model`

Current version: **`0.4.0`**

Before committing and pushing any change to `opamp-model`:
1. Bump `Current version` below and `version` in `pyproject.toml` and `src/opamp_model/__init__.py`.
2. Update the version badge in `README.md` (and in parent `datasheet-lab/README.md` if pinned).
3. Record key macromodel, testbench, or parity changes in the table below.

| Version | Date | Commit | Summary |
| --- | --- | --- | --- |
| `0.4.0` | 2026-12-23 | — | Full 43-parameter macromodel sync across `OpampConfig`, `OpampNoiseConfig`, CLI helpers, ngspice decks, and Verilog-A (`FP3_HZ`, `CMRR_POLE_HZ`, `–PSRR`, `ZIC`, `SR_NEG_V_PER_S`, internal `ROUT`/`COUT`/`ISC`, live temp drift, current noise `IN_FLICKER_EF`). Native 3-engine parity across all 14/14 checked metrics in `compare_engines.py` (including `AC peaking`, `PSRR (HF)`, `TIA BW`, `Gm BW`): native Spectre VA TIA (`configurable_tia.va` with `iin` + `FP2_HZ`), STB (`stb_loop.{cir,scs}`), `.noise` PSF with unit-metadata detection (`spectre_noise_psf`), and ngspice native thermal `.noise` + swing-clamped slew. Exported `simulate_gm_ac` from `opamp_model`, removed dead stub/duplicate netlists (`*_stub.*`, `testbench/ngspice/gm_ac.cir`), refreshed tracked `outputs/` and all documentation. |
| `0.3.0` | 2026-12-23 | `32ef543` | Added common-mode input impedance `ZIC` (`RCM_OHM`/`CCM_F`), input offset current `IOS_A`, and negative-supply `–PSRR` (`vss` path) to `veriloga/configurable_opamp.va`. Updated READMEs with repo URL fix, netlist tables, badges, `default`/`ideal` simulation results (`outputs/{default,ideal}/COMPARE_REPORT.md`), and full-width plots. |
| `0.2.0` | 2026-12-22 | `c0ba9e0` | Enhanced `veriloga/configurable_opamp.va` with P0 (`n_noi` direct ground-referenced voltage noise), P1 (`FP3_HZ`, `VOS_V`, `IB_A`, input current noise, anti-windup slew limiting via `n_dom`, soft rail clamping `VOH_DROP_V`/`VOL_DROP_V`), P2 (`CMRR_POLE_HZ`, `IQ_A`, `THD_A2`/`THD_A3`), and proper PSRR/CMRR zeros. |
| `0.1.0` | 2026-06-04 | — | Initial release: configurable voltage op-amp, TIA, and Gm macromodels across Python, Verilog-A, ngspice, and Cadence Spectre with AC, STB, noise, PSRR, slew, THD, and cross-engine comparison scripts. |
