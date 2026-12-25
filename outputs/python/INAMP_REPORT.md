# Instrumentation Amplifier / PGA bench

- **Engine:** Python behavioral model (`python`)

## Macromodel parameters

| Parameter | Value | Unit |
| --- | --- | --- |
| RF | 24700 | Ω |
| RG (effective) | 5488.89 | Ω |
| GAIN_CODE | 0 | — |
| Ideal Gain (`1 + 2*RF/RG`) | 10 | V/V |
| Gain error | 0 | % |
| Gain tempco | 0 | ppm/°C |
| Stage-1 GBW | 1e+07 | Hz |
| Stage-2 BW | 5e+06 | Hz |
| CMRR (G=1) / Pole | 80 dB / 1000 Hz | — |
| Input noise (`en_in` / `en_out`) | 9 / 70 | nV/√Hz |
| PGA switch | 10 → 100 | V/V |

## Metrics

| Metric | Value | Unit |
| --- | --- | --- |
| `gain_dc_v_per_v` | 9.999 | V/V |
| `gain_dc_db` | 20 | dB |
| `bandwidth_hz` | 960899 | Hz |
| `cmrr_dc_db` | 100 | dB |
| `cmrr_hf_db` | 59.96 | dB |
| `en_rti_1khz_v_per_sqrt_hz` | 1.14591e-08 | V/√Hz |
| `integrated_noise_rms_v` | 0.000219696 | V |
| `switch_settling_time_s` | 1.46812e-05 | s |

## Figures

![InAmp Differential Bode](inamp_ac_bode.svg)

![InAmp CMRR](inamp_cmrr.svg)

![InAmp Dual-Stage Noise](inamp_noise.svg)

![InAmp Gain-Switch Transient](inamp_gain_switch.svg)

## Artifacts

| File | Description |
| --- | --- |
| `inamp_ac_bode.csv` | Frequency, gain_db, phase_deg |
| `inamp_cmrr.csv` | Frequency, acm_db, cmrr_db |
| `inamp_noise.csv` | Frequency, en_in, en_out_stage, en_rto, en_rti |
| `inamp_gain_switch.csv` | Time, Vout, ideal gain |
| `inamp_ac_bode.svg` | Differential gain Bode |
| `inamp_cmrr.svg` | CMRR vs frequency and gain |
| `inamp_noise.svg` | Dual-stage RTI noise breakdown |
| `inamp_gain_switch.svg` | PGA gain-switch settling transient |
