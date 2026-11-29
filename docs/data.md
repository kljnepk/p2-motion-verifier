# Acquisition and analysis data

Each JSONL line holds `capture` and `motion` dictionaries. Optional top-level `label` is one of `reference`, `documented_mismatch`, `unlabelled`. A separate supervisor supplies labels and optionally `partner_decision` (ACCEPT, REJECT or UNVERIFIABLE). The predictors never receive labels or the partner decision. Only independently designated references enter qualification. The demo exports complete files; the small [CSV example](../examples/one_trial.csv) and [example configuration](../examples/config_synthetic.json) describe a single generated execution.

| Field | Acquisition meaning |
| --- | --- |
| session, id, seq | Trusted boot/run epoch, trial identifier and nonnegative, increasing acquisition counter. An epoch must never be recycled. Assign them before either path can choose the outcome. |
| E, X, context_id | Measured torque-producing current or another declared conversion signal, fixed pre-execution feature matrix, class for the approved command and context. X has one row per sample and features in config order. Log the real command, context source and units in the study record. |
| W, channels, mask | Full matrix of downstream samples in frozen channel order. Supply one or more physically independent channels. Version 0.7 requires all configured channels. An unavailable channel makes the trial unverifiable. |
| t_s, clock_id | Each packet supplies its own timestamps in seconds since the same authenticated start. The first slot is strictly positive. Grid, absolute window and inter-packet alignment are checked. |
| quality | Per path, complete (Boolean), saturated (Boolean), time_error_s (nonnegative upper bound). The conservative sum of both errors plus observed grid offset must fit sync_tol_s. |
| split, source_kind | In capture. train / cal / qual / test. SYNTHETIC or PHYSICAL must agree with the frozen configuration. |
| config | Read the example for names and units. Fix the grid, lag list, measured passband in Hz, minimum in-band RMS in units of E, calibration alpha, deadline and qualification policy per study. |

The JSON and CSV front ends use a pre-aligned regular grid. Record the raw clocks, electrical rotor angle or measured iq, encoder or accelerometer, instrument calibration and any filtering/decimation separately. Capture the command approval and acquisition start at the drive. The software checks consistency of those records. It cannot authenticate a timestamp invented at export. An electrical rotor angle used to derive iq must come from the local current controller independently of W. The optional `p2.acquisition.torque_current` uses calibrated phase currents and electrical radians with the documented abc polarity. Supply iq directly when its provenance is verified.

```sh
python tools/import_csv.py --config examples/config_synthetic.json --input examples/one_trial.csv --out one.jsonl
```

CSV uses one row per preassigned sample slot. Executions are contiguous. Group keys, channel metadata and split stay constant within an execution. Missing slots remain missing, and both completeness flags become false. A wholly missing execution needs a row or a native record from an independent trial manifest to count in coverage. Keep a schedule manifest and reconcile its count to the report. No resampling is performed. If clocks differ, align them before import using documented independent measurements and preserve uncertainty. Do not infer time or current from the downstream outcome.

The synthetic file uses arbitrary units and timing appropriate to the fixture only. For measured inputs supply PHYSICAL and a configuration derived from the partner's bench. Labels used for evaluation can be joined after the blinded decision run by (session,id,seq). The public records contain no raw industrial measurements.

## Fit, qualify and evaluate

Place the four disjoint session exports and the frozen configuration in your working directory. Each stage writes a new model or report. Keep the hashes printed by the first two commands with the study records.

```sh
CANDIDATE=$(python -m p2 fit --train train.jsonl --cal cal.jsonl --config config.json --out candidate.json)
PIN=$(python -m p2 qualify --model candidate.json --sha256 "$CANDIDATE" --reference qual.jsonl --out qualified.json)
python -m p2 evaluate --model qualified.json --sha256 "$PIN" --test test.jsonl --out result.json
```

The per-session counts distinguish context-only scores, P2 scores before qualification, final qualified decisions and the partner's own decision if supplied. Earlier users can review the [R006 migration notes](changes.md).
