# Op-amp behavioral model reference

Deep modeling reference for **opamp-model**.

## Related documentation

- [bench_spec.md](bench_spec.md) — bench definitions and outputs
- [metrics_catalog.md](metrics_catalog.md) — metric index and status
- [golden_metrics.yaml](golden_metrics.yaml) — optional reference targets
- [Flicker Noise Analysis on Chopper Amplifier (IEEE Xplore)](https://ieeexplore.ieee.org/document/9462742) — device flicker noise reference (NEWCAS 2021; local copy: [Flicker_Noise_Analysis_on_Chopper_Amplifier.pdf](Flicker_Noise_Analysis_on_Chopper_Amplifier.pdf))

## Ideal small-signal VOA

### Open-loop transfer

Unity-gain frequency ``f_ug = gbw_hz`` (Hz). Dominant pole:

\[
\omega_p = \frac{2\pi \cdot \mathrm{GBW}}{A_0}
\qquad
H(s) = \frac{A_0}{1 + s/\omega_p}
\cdot \frac{1}{1 + s/\omega_{p2}}
\cdot \frac{1}{1 + s/\omega_{p3}}
\cdot \left(1 + \frac{s}{\omega_z}\right)
\]

Optional higher-order poles ``fp2_hz``, ``fp3_hz`` and zero ``fz_hz`` (disabled when ``0.0``) are implemented identically across Python (``src/opamp_model/core.py``), ngspice (``testbench/ngspice/ac_open_loop.cir``, ``stb_loop.cir``, ``noise_open_loop.cir``), and Verilog-A ([../veriloga/configurable_opamp.va](../veriloga/configurable_opamp.va) via cascaded ``laplace_nd`` stages).

### STB / loop gain

\[
L(s) = \beta \cdot H(s)
\]

``loop_beta`` defaults to ``1.0`` (unity feedback) and is applied natively inside ``stb_loop.cir`` (ngspice), ``stb_loop.scs`` (Spectre), and ``simulate_stb`` (Python). Metrics: GBW (0 dB crossover), phase margin ``PM = 180° + \angle L(j\omega_{GBW})``, gain margin at the −180° phase crossing.

### Impedance (passive loading)

Differential input, common-mode input, and output impedances are modeled separately from ``H(s)`` (unless ``enable_internal_rout`` is enabled in Verilog-A):

\[
Z_{in}(s) = R_{in} \,\|\, \frac{1}{s C_{in}}
\qquad
Z_{ic}(s) = R_{cm} \,\|\, \frac{1}{s C_{cm}}
\qquad
Z_{out}(s) = R_{out} \,\|\, \frac{1}{s C_{out}}
\]

Implementation: ``src/opamp_model/impedance.py`` (``zin_diff``, ``zic``, ``zout``) and ``veriloga/configurable_opamp.va`` (``RIN_OHM``, ``CIN_F``, ``RCM_OHM``, ``CCM_F``, ``ROUT_OHM``, ``COUT_F``, ``ENABLE_INTERNAL_ROUT``, ``ISC_A``). ``run_ac.py`` plots ``impedance.svg`` / ``impedance_zout.svg`` and reports ``|Zin|``, ``|Zout|`` at 1 Hz in ``opamp_metrics.json``.

### CMRR and PSRR

#### Common-mode gain

\[
\mathrm{ACM}(s) = \frac{A_{\mathrm{ol}}(s)}{\mathrm{CMRR}_{\mathrm{linear}}} \cdot \frac{1 + s/\omega_{p,\mathrm{cmrr}}}{1 + s/\omega_{\mathrm{hf}}}
\qquad
\omega_{p,\mathrm{cmrr}} = 2\pi \cdot \mathrm{cmrr\_pole\_hz}
\qquad
\omega_{\mathrm{hf}} = 2\pi \cdot 10^9\;\mathrm{rad/s}
\]

``CMRR_linear = 10^{\mathrm{cmrr\_db}/20}``. When ``cmrr_pole_hz == 0``, ``\mathrm{CMRR}(f) = \mathrm{cmrr\_db}`` (dB) and ``\mathrm{ACM}(f) = A_{\mathrm{ol}}(f) - \mathrm{cmrr\_db}``. When ``cmrr_pole_hz > 0``, ``\mathrm{CMRR}(f)`` rolls off at ``-20 dB/dec`` above ``cmrr_pole_hz`` across Python (``src/opamp_model/cm_ps.py``), ngspice (``testbench/ngspice/ac_cm.cir``), and Spectre/Verilog-A (``testbench/spectre/ac_cm.scs``).

#### PSRR feedthrough

Supply ripple to output (proper zero roll-off with 1 GHz high-frequency clamp pole for strictly proper Spectre ``laplace_nd``):

\[
H_{\mathrm{ps}}(s) = \frac{1}{\mathrm{PSRR}_{\mathrm{linear}}} \cdot \frac{1 + s/\omega_{p,\mathrm{psrr}}}{1 + s/\omega_{\mathrm{hf}}}
\qquad
\omega_{p,\mathrm{psrr}} = 2\pi \cdot \mathrm{psrr\_pole\_hz}
\qquad
\omega_{\mathrm{hf}} = 2\pi \cdot 10^9\;\mathrm{rad/s}
\]

Reported PSRR in dB: ``\mathrm{PSRR}(f) = -20\log_{10}|H_{\mathrm{ps}}(j\omega)|``, which equals ``psrr_db`` at DC and rolls off at ``-20 dB/dec`` above ``psrr_pole_hz`` across Python, ngspice, and Spectre/Verilog-A. Negative-supply ``–PSRR`` (``vss`` feedthrough) follows the same transfer using ``psrr_minus_db`` and ``psrr_minus_pole_hz`` (``psrr_minus_transfer`` / ``simulate_psrr_minus`` in Python and ``PSRR_MINUS_DB`` / ``PSRR_MINUS_POLE_HZ`` in ``configurable_opamp.va``).

Implementation: ``src/opamp_model/cm_ps.py``, ``testbench/ngspice/psrr.cir``, ``testbench/spectre/psrr.scs``, ``veriloga/configurable_opamp.va``; benches ``run_ac.py`` (CMRR curve) and ``run_psrr.py`` (reports ``psrr_db`` and ``psrr_hf_db``).

### Noise

Input-referred voltage noise density (white + flicker) and optional input-referred current noise density:

\[
e_n(f) = \sqrt{e_{n,\mathrm{white}}^2 + e_{n,\mathrm{flicker}}^2(f)}
\qquad
i_n(f) = \sqrt{i_{n,\mathrm{white}}^2 + i_{n,\mathrm{flicker}}^2(f)}
\]

Output-referred open-loop voltage noise spectrum scales with open-loop magnitude: ``e_{out}(f) = e_n(f) \cdot |A_{\mathrm{ol}}(j\omega)|``.

Implementation: ``src/opamp_model/noise.py``, ``src/opamp_model/noise_analysis.py``; bench ``run_noise.py``.

Reference: [Flicker Noise Analysis on Chopper Amplifier (IEEE Xplore)](https://ieeexplore.ieee.org/document/9462742) (Zhou et al., NEWCAS 2021).

#### Flicker noise (paper-aligned)

Voltage and current flicker noise use parameters matching the paper and Spectre ``flicker_noise(pwr, EF, ...)``:

\[
e_{n,\mathrm{flicker}}(f) = \frac{e_{n,\mathrm{flicker@1Hz}}}{f^{E_F/2}}
\qquad
i_{n,\mathrm{flicker}}(f) = \frac{i_{n,\mathrm{flicker@1Hz}}}{f^{E_{F,i}/2}}
\]

| Config field | Paper / Spectre | Meaning |
| --- | --- | --- |
| ``en_flicker_1hz_v_per_sqrt_hz`` | ``pwr`` in ``flicker_noise(pwr, EF, …)`` | Input-referred voltage noise density at **1 Hz** (V/√Hz) |
| ``en_flicker_ef`` | ``EF`` | Voltage noise PSD exponent \(S_n(f) \propto 1/f^{E_F}\); default ``1.0`` |
| ``in_white_a_per_sqrt_hz`` | ``white_noise`` | Input-referred white current noise density (A/√Hz) |
| ``in_flicker_1hz_a_per_sqrt_hz`` | ``flicker_noise`` | Input-referred flicker current noise density at **1 Hz** (A/√Hz) |
| ``in_flicker_ef`` | ``EF`` | Current noise PSD exponent; default ``1.0`` |

Classic MOS flicker PSD (paper Eq. 1):

\[
V_n^2(f) = \frac{K}{C_{ox}\,W\,L\,f}
\qquad\Rightarrow\qquad
e_n(f) = \sqrt{\frac{K}{C_{ox}WL}}\cdot f^{-E_F/2}
\quad (E_F = 1)
\]

**Python API:**

```python
from opamp_model.config import OpampNoiseConfig
from opamp_model.noise import flicker_corner_frequency, input_referred_en

noise = OpampNoiseConfig(
    en_white_v_per_sqrt_hz=5.0e-9,
    en_flicker_1hz_v_per_sqrt_hz=50.0e-9,  # true 1 Hz level (paper pwr)
    en_flicker_ef=1.0,
)
f_c = flicker_corner_frequency(noise)  # exported in opamp_metrics.json as en_flicker_corner_hz
```

CLI: ``--en-flicker-1hz-nv-per-sqrt-hz``, ``--en-flicker-ef``, ``--in-white-pa-per-sqrt-hz``, ``--in-flicker-1hz-pa-per-sqrt-hz``, ``--in-flicker-ef``.

**Legacy alias (migration):** ``en_flicker_at_1hz_v_per_sqrt_hz`` + ``en_flicker_corner_hz`` implemented the equivalent shape via \(e_{n,\mathrm{flicker}}(f) = e_{\mathrm{coef}}\sqrt{f_c/f}\). When only legacy fields are set in `OpampNoiseConfig`, the constructor derives ``en_flicker_1hz_v_per_sqrt_hz`` automatically.

#### Flicker corner definition

Per the paper (ref. [23]), the **flicker corner frequency** \(f_{\mathrm{corner}}\) is the frequency where thermal and flicker noise **equally contribute to the PSD**:

\[
e_{n,\mathrm{white}}^2 = \frac{e_{n,\mathrm{flicker@1Hz}}^2}{f_{\mathrm{corner}}^{E_F}}
\qquad\Rightarrow\qquad
f_{\mathrm{corner}} = \left(\frac{e_{n,\mathrm{flicker@1Hz}}}{e_{n,\mathrm{white}}}\right)^{2/E_F}
\]

| Symbol / Key | Role |
| --- | --- |
| ``flicker_corner_frequency(noise)`` | Python helper computing \(f_{\mathrm{corner}}\) (and ``in_flicker_corner_frequency(noise)`` for current noise) |
| ``noise.en_flicker_corner_hz`` | Key written to ``opamp_metrics.json`` (``status: param``, ``source: OpampNoiseConfig``) and ``OpampNoiseConfig.en_flicker_corner_hz`` property |

Default example: ``en_white = 5 nV/√Hz``, ``en_flicker_1hz = 50 nV/√Hz``, ``EF = 1`` → ``en_flicker_corner_hz = 100 Hz``.

#### Coram KF / AF

The paper’s Verilog-AMS amplifier and switch models use the Coram-corrected compact flicker formulation (ref. [14]):

| Config field | Paper | Role |
| --- | --- | --- |
| ``kf`` | ``KF`` | Flicker strength constant |
| ``af`` | ``AF`` | Current exponent in ``Pn = KF·|I|^AF`` |
| ``bias_current_a`` | ``Ir`` | Bias current for bias-dependent ``en_flicker_1hz`` |

When ``en_flicker_1hz_v_per_sqrt_hz == 0`` and ``kf > 0``, ``en_flicker_1hz_from_kf(kf, af, bias_current_a)`` derives the 1 Hz density from bias. Explicit ``en_flicker_1hz_v_per_sqrt_hz > 0`` takes precedence over ``kf``/``af``.

#### Verilog-A ``white_noise`` and ``flicker_noise``

``configurable_opamp.va`` injects input-referred voltage noise on a ground-referenced internal node ``n_noi`` (0 V DC, avoiding dual-supply DC offset and ``RIN_OHM^2`` current-to-voltage scaling) and adds it directly inside the differential ``laplace_nd`` / slew input:

```verilog
V(n_noi) <+ white_noise(en_w_pwr, "en_white")
          + flicker_noise(en_f_pwr, EN_FLICKER_EF, "en_flicker");
v_dom_lin = laplace_nd(V(inp) - V(inn) + vos_eff + V(n_noi), numer, denom);
```

Input-referred current noise is injected symmetrically on ``inp`` and ``inn`` when ``ENABLE_NOISE != 0``:

```verilog
I(inp, vss) <+ white_noise(in_w_pwr, "in_white_p")
             + flicker_noise(in_f_pwr, IN_FLICKER_EF, "in_flicker_p");
I(inn, vss) <+ white_noise(in_w_pwr, "in_white_n")
             + flicker_noise(in_f_pwr, IN_FLICKER_EF, "in_flicker_n");
```

| VA parameter | Maps to |
| --- | --- |
| ``EN_WHITE_V_PER_SQRT_HZ`` | ``OpampNoiseConfig.en_white_v_per_sqrt_hz`` |
| ``EN_FLICKER_1HZ_V_PER_SQRT_HZ`` | ``OpampNoiseConfig.en_flicker_1hz_v_per_sqrt_hz`` |
| ``EN_FLICKER_EF`` | ``OpampNoiseConfig.en_flicker_ef`` |
| ``IN_WHITE_A_PER_SQRT_HZ`` | ``OpampNoiseConfig.in_white_a_per_sqrt_hz`` |
| ``IN_FLICKER_1HZ_A_PER_SQRT_HZ`` | ``OpampNoiseConfig.in_flicker_1hz_a_per_sqrt_hz`` |
| ``IN_FLICKER_EF`` | ``OpampNoiseConfig.in_flicker_ef`` |
| ``ENABLE_NOISE`` | ``1`` when ``noise.enabled``, else ``0`` |

### Large-signal (TRAN across Python, ngspice, and Spectre)

| Mechanism | Model | Implementation |
| --- | --- | --- |
| Slew rate (symmetric & asymmetric) | ``slew_pos_vps`` / ``slew_neg_vps`` limit on unity-gain follower step | ``src/opamp_model/tran.py``, ``testbench/ngspice/slew_follower.cir``, ``veriloga/configurable_opamp.va`` (``n_dom`` gm-C stage with ``SR_V_PER_S`` / ``SR_NEG_V_PER_S``) + ``testbench/spectre/slew_follower.scs`` |
| Weak nonlinearity | ``nl_a2``, ``nl_a3`` on sinusoidal steady state (mapped to VA ``THD_A2`` / ``THD_A3`` via ``nl_to_va_thd_coeffs``) | ``src/opamp_model/tran.py``, ``testbench/ngspice/thd_open_loop.cir``, ``testbench/spectre/thd_open_loop.scs`` |
| Supply / swing & current limit | ``vswing_high_v``, ``vswing_low_v``, ``vdd_v``, ``vss_v``, ``voh_drop_v``, ``vol_drop_v``, ``isc_a`` | ``OpampConfig``, ngspice ``slew_follower.cir`` swing clamp, ``configurable_opamp.va`` soft ``tanh`` rail and ``ISC_A`` clamps |
| DC precision & temp drift | ``vos_v``, ``ib_a``, ``ios_a``, ``iq_a``, ``enable_temp_drift``, ``tnom_c``, ``*_tc_*`` | ``OpampConfig``, ``configurable_opamp.va`` |

Benches: ``run_slew.py`` and ``run_thd.py`` run natively on **python**, **ngspice**, and **spectre**.

## Multi-engine architecture

All engines implement the **same** equations in this document; none is authoritative over the others.

```text
  docs/MODEL.md (equations)
        │
        ├── Python (src/opamp_model/)
        ├── ngspice (testbench/ngspice/*.cir)
        └── Spectre (veriloga/*.va + testbench/spectre/*.scs)
        │
        ▼
  scripts/run_*.py  →  outputs/<engine>/
```

### Engine parity (current)

| Bench | Python | ngspice | Spectre |
| --- | --- | --- | --- |
| AC open-loop & AC comp | Macromodel (`core.py`) | `ac_open_loop.cir`: VCVS + RC poles (`wp`, `fp2`, `fp3`, `fz`), `wrdata` | `ac_open_loop.scs` + `configurable_opamp.va` → PSF (`spectre_psf.py`) |
| CMRR | Macromodel (`cm_ps.py`) | `ac_cm.cir` (with optional `cmrr_pole_hz`), `wrdata` | `ac_cm.scs` + `configurable_opamp.va` → PSF |
| STB loop gain | `beta * A_open` | `stb_loop.cir` (`loop_beta` in netlist), `wrdata` | `stb_loop.scs` (`loop_beta` in netlist) → PSF |
| Noise | Macromodel (`noise.py`) | `noise_open_loop.cir` native `.noise` thermal (`Rn`) + config 1/f (`ngspice_native_noise_merge`) | `noise_open_loop.scs` native VA `.noise` → PSF (`spectre_noise_psf`) |
| PSRR | Macromodel (`cm_ps.py`) | `psrr.cir` proper-zero VDD feedthrough (`ngspice_psrr`) | `psrr.scs` + `configurable_opamp.va` (`spectre_psrr`) |
| Slew / THD | TRAN macromodel (`tran.py`) | `slew_follower.cir` & `thd_open_loop.cir` (`ngspice_tran_wrdata`) | `slew_follower.scs` & `thd_open_loop.scs` (`spectre_tran_psf`) |
| TIA AC | `simulate_tia_ac` (`tia.py`) | `run_tia_ac.cir` (`ngspice_wrdata`) | `run_tia_ac.scs` + `configurable_tia.va` (`spectre_psf`) |
| Gm AC | `simulate_gm_ac` (`gm.py`) | `run_gm_ac.cir` (`ngspice_wrdata`) | `run_gm_ac.scs` + `configurable_gm.va` (`spectre_psf`) |
| Reference Buffer | `simulate_refbuf` (`refbuf.py`) | `refbuf_zout.cir`, `refbuf_kickback.cir` (`wrdata`) | `refbuf_zout.scs`, `refbuf_kickback.scs` + `configurable_refbuf.va` (PSF) |
| InAmp / PGA | `simulate_inamp` (`inamp.py`) | `inamp_{ac,cmrr,noise,gain_switch}.cir` (`wrdata` + `.noise`) | `inamp_{ac,cmrr,noise,gain_switch}.scs` + `configurable_inamp.va` (PSF) |

### Noise engine details

| Engine | Netlist | Spectrum source | Provenance tag |
| --- | --- | --- | --- |
| **python** | — | ``noise.py`` × ``|A_open(f)|`` | ``python_macromodel`` |
| **ngspice** | ``testbench/ngspice/noise_open_loop.cir`` | Native ngspice ``.noise`` thermal output (isolated ``Rn`` amplified through multi-pole core) RSS-merged with config 1/f flicker × ngspice AC gain | ``ngspice_native_noise_merge`` |
| **spectre** | ``testbench/spectre/noise_open_loop.scs`` | Native Spectre ``.noise`` PSF output from VA ``n_noi`` ``white_noise`` + ``flicker_noise`` (with PSF type-registry metadata unit detection between ``V/sqrt(Hz)`` and ``V^2/Hz``) | ``spectre_noise_psf`` |

``docs/golden_metrics.yaml`` holds optional transistor-level reference targets for ``compare_engines.py`` (reference column only); it is **not** an engine truth file.

## Verilog-A modules

| Module | Path | Capabilities |
| --- | --- | --- |
| Voltage op-amp | [../veriloga/configurable_opamp.va](../veriloga/configurable_opamp.va) | 43-parameter macromodel: 3-pole + zero AC, CMRR + pole, +PSRR / −PSRR, `ZID` + `ZIC`, `VOS`/`IB`/`IOS`/`IQ`, `n_noi` voltage & input current noise, asymmetric anti-windup slew (`SR_V_PER_S`/`SR_NEG_V_PER_S`), soft rail clamp, internal `ROUT`/`COUT`/`ISC`, weak `THD_A2`/`THD_A3`, live temp drift |
| TIA | [../veriloga/configurable_tia.va](../veriloga/configurable_tia.va) | Inverting transimpedance amplifier with `iin` shorted to `inn`, feedback `RF_OHM \|\| CF_F`, input shunt `RIN_OHM \|\| (CIN_F + CS_F)`, and multi-pole `A0`/`GBW`/`FP2`/`FP3`/`FZ` core |
| Gm / OTA | [../veriloga/configurable_gm.va](../veriloga/configurable_gm.va) | Transconductance VCCS (`GM_S`) with optional `tanh` saturation (`IMAX_A`), DC bias (`IBIAS_A`), and selectable internal `ROUT_OHM \|\| COUT_F` (`INCLUDE_PARASITICS`) |
| Reference Buffer | [../veriloga/configurable_refbuf.va](../veriloga/configurable_refbuf.va) | Unity-gain SAR ADC reference buffer (`vref_in`, `vout`, `vdd`, `vss`): dominant + optional 2nd pole, open-loop series `ROUT_OL_OHM` producing inductive closed-loop `Zout(f) = ROUT_OL / (1 + A(s))` peaking under `Cload`/`ESR`, SAR kickback droop & N-bit recovery, optional slew/`ISC`/temp drift/noise |
| InAmp / PGA | [../veriloga/configurable_inamp.va](../veriloga/configurable_inamp.va) | 3-opamp InAmp/PGA (`inp`, `inn`, `ref`, `rg1`, `rg2`, `out`, `vdd`, `vss`): AD620 gain equation `G = 1 + 2*RF/RG` or programmable `GAIN_CODE` (1..8), gain error & temp drift, CMRR scaling `+20 dB/dec` with `G` up to optional ceiling and rolling off above `CMRR_POLE_HZ`, input impedance mismatch (`RCM`/`CCM`), dual-stage input+output voltage & current noise, and PGA gain-switch transient |

## Python package

| Area | Module |
| --- | --- |
| Configuration | ``src/opamp_model/config.py`` — ``OpampConfig``, ``OpampNoiseConfig``, ``BenchSweepConfig``, ``TiaConfig``, ``GmConfig``, ``RefBufConfig``, ``InAmpConfig`` |
| Open-loop / loop | ``src/opamp_model/core.py``, ``src/opamp_model/model.py`` |
| CMRR / PSRR | ``src/opamp_model/cm_ps.py`` |
| Impedance | ``src/opamp_model/impedance.py`` |
| Noise | ``src/opamp_model/noise.py``, ``src/opamp_model/noise_analysis.py``, ``src/opamp_model/noise_tran.py`` |
| TRAN | ``src/opamp_model/tran.py`` |
| TIA / Gm / RefBuf / InAmp | ``src/opamp_model/tia.py``, ``src/opamp_model/gm.py``, ``src/opamp_model/refbuf.py``, ``src/opamp_model/inamp.py`` |
| Metrics / compare / reports | ``src/opamp_model/metrics.py``, ``src/opamp_model/compare.py``, ``src/opamp_model/report.py`` |
| ngspice / Spectre | ``src/opamp_model/ngspice_engine.py``, ``src/opamp_model/spectre_engine.py``, ``src/opamp_model/spectre_psf.py`` |

### API quick reference

```python
from opamp_model import (
    GmConfig,
    OpampConfig,
    OpampNoiseConfig,
    TiaConfig,
    simulate_ac,
    simulate_cmrr,
    simulate_gm_ac,
    simulate_noise,
    simulate_psrr,
    simulate_stb,
    simulate_tia_ac,
)
from opamp_model.noise import flicker_corner_frequency

cfg = OpampConfig(a0_db=80.0, gbw_hz=10e6)
noise = OpampNoiseConfig(
    en_flicker_1hz_v_per_sqrt_hz=50.0e-9,
    en_flicker_ef=1.0,
    kf=0.0,  # set kf/af/bias_current_a to derive en_flicker_1hz from bias
)

ac = simulate_ac(cfg, noise)
stb = simulate_stb(cfg, noise)
cmrr = simulate_cmrr(cfg)
psrr = simulate_psrr(cfg)
n = simulate_noise(cfg, noise)
tia = simulate_tia_ac(cfg, TiaConfig())
gm = simulate_gm_ac(GmConfig())
f_c = flicker_corner_frequency(noise)
```

Default frequency sweep: ``BenchSweepConfig`` — 1 Hz–100 MHz, 10 points/decade (see [bench_spec.md](bench_spec.md)).

## TIA / Gm

| Model | Target equation | Multi-engine status |
| --- | --- | --- |
| TIA closed-loop | ``Z_t(s) = V_{out} / I_{in}`` from ``OpampConfig`` + ``TiaConfig`` | Python (`simulate_tia_ac`), ngspice (`run_tia_ac.cir`), Spectre (`run_tia_ac.scs` + `configurable_tia.va`); `run_tia_ac.py` |
| Gm | ``I_{out} = g_m V_{diff}``, ``H(s) = g_m \cdot (R_{out} \parallel C_{out})`` | Python (`simulate_gm_ac`), ngspice (`run_gm_ac.cir`), Spectre (`run_gm_ac.scs` + `configurable_gm.va`); `run_gm_ac.py` |

See [bench_spec.md](bench_spec.md) for bench stimuli and artifacts.
