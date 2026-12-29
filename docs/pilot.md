# One-axis validation pilot

Can measured motor current distinguish two ordinary executions of the same command when the drive's existing diagnostics regard both load traces as plausible? A single servo axis with a known payload and an independent load-side encoder or accelerometer is enough to start.

## First conversation

Email [kolejnaepoka@proton.me](mailto:kolejnaepoka@proton.me) with a non-confidential description of the axis, available signals and the diagnostic you use today. For a public technical question, use the [one-axis pilot form](https://github.com/kljnepk/p2-motion-verifier/issues/new?template=one-axis-pilot.yml). Keep raw recordings, customer details and firmware out of public issues.

| The bench team brings | The P2 author provides |
| --- | --- |
| One repeatable command, someone familiar with the measurement chain, and a few ordinary runs, ideally at two loads | An offline verifier, an example export, a comparison with the existing monitor and a report that includes negative results |

## What to record

| Signal | Required detail |
| --- | --- |
| Command and execution | Approved trajectory, start marker, persistent session and trial ID, and a counter set at acquisition |
| Electrical measurement | Actual torque-producing current (iq), or calibrated phase currents plus a rotor electrical angle from the drive |
| Mechanical measurement | Independent load-side motion from an encoder after the gearbox or a load accelerometer, with units |
| Time and quality | Timestamps from both paths, synchronization uncertainty, sample loss, saturation and load condition |

A small first export lets both parties check units, timing, signal quality and the expected propagation delay. A setpoint substituted for measured current cannot answer the pairing question. If current variation does not measurably reach the load, the feasibility report records that finding.

## How to judge a pilot

1. Choose the movement, load range, admissible lag, comparison method, acceptable false-alarm rate and decision deadline before the evaluation sessions.
2. Use separate sessions for training, calibration, qualification and testing. An independent reviewer labels correctly paired recordings and mismatched copies from other repetitions of the same movement. All comparisons take place offline.
3. Compare P2 with the command-and-context model and the team's existing monitor at a comparable false-alarm rate. Report false alarms on genuine movements, detected mismatches, coverage, abstentions and end-to-end latency by session.

The deliverable is a per-condition report with a decision on whether a hardware trial is warranted. For a subsequent hardware trial, the two teams would also verify protected current acquisition and a one-time motion record on the actual equipment. Data access and publication of new measurements are agreed before exchange. [Data format](data.md) · [Verification method](method.md)
