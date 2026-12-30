# P2 Motion Verifier

A robot repeats the same move twice. Both encoder traces look plausible. **Does the reported trace belong to this particular move?** P2 tests whether small variations in the measured motor current help identify the later motion of the load.

![One servo axis. The drive measures current E and an independent encoder measures load motion W. The verifier binds W once, then compares it with E from the same execution.](docs/figures/one-axis.png)

The drive runs its ordinary command. P2 keeps the current trace private, binds one motion record to the execution, then scores the pair with a model fixed in advance. Each operating condition must first show a pairing advantage on separate sessions. A condition that fails this check yields **unable to verify**.

I’m looking for a robot or a single-axis bench where we can record motor current and measure the load’s motion independently. I want to compare P2 with the check you already use. I haven’t yet shown a benefit on a robot. [One-axis pilot](docs/pilot.md) · [Po polsku](README_PL.md)

## Try the reference implementation

From the repository root, use Python 3.12 and NumPy 2.3.5. The demo generates its own measurements and runs offline.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m p2 demo --out outputs/demo
python tools/verify_demo.py outputs/demo/summary.json
```

Use a new output directory for each run. To run the regression suite, use `python -m unittest discover -s tests -v`. The local and two-role protocols can also be tried with `python examples/roles.py`. [Recorded demo output](examples/expected_demo.json)

## What the evidence shows

![Synthetic test with 72 genuine movements per condition. With coupling, 65 were accepted and seven rejected. With independent signals, all 72 were unverifiable.](docs/figures/qualification.png)

In the simulation, all 72 movements were genuine. P2 accepted 65 and rejected seven. **All seven rejections were false alarms.** When the two signals were independent, P2 withheld all 72 decisions because the model failed its initial check.

The next two comparisons use archived measurements from test rigs.

| Physical archive | Observation |
| --- | --- |
| **K001 motor and bearing rig** · 20 test files per endpoint | Adding current features increased mean normalized prediction error by **4.36% for shaft torque** and **374.13% for speed change**. Neither endpoint improved. |
| **UCI hydraulic rig** · 441 test cycles | Prediction error fell **4.75%**. Among 435 cycles eligible for matching, **847 of 1,000** within-condition shuffles equalled or exceeded the observed gain (*p* = 0.847). |

Run `python tools/evidence.py` to recompute the aggregates from the included error tables. [Data, figure and provenance](examples/evidence/README.md) · [Related work](docs/related.md)

## Use your own recordings

Provide the approved command and context, measured current, independently measured load motion, and timestamps for both channels. Training, calibration, qualification and testing use separate sessions. The software reports a decision for each identified execution. Hardware isolation and timing at the physical drive require bench validation. [CSV example and data contract](docs/data.md) · [Measurement protocol](docs/method.md)

## Provenance and license

Piotr Wyszyński filed Polish patent application **P.457073** on 22 September 2026. Offline reference implementation, version 0.7.0. [Citation](CITATION.cff)

**This checkout.** The covered software is free for noncommercial use under the [software license](LICENSE). Commercial use requires a separate paid agreement negotiated and signed with Piotr Wyszyński in advance. The software license grants no patent rights.

**Archived package.** [P2 v0.7.0](https://github.com/kljnepk/p2-motion-verifier/releases/tag/v0.7.0) ships under [PolyForm Noncommercial 1.0.0](https://github.com/kljnepk/p2-motion-verifier/blob/v0.7.0/LICENSE), which includes a patent license provision. Check the license in the copy you received, even when the software version is the same.

For research or licensing inquiries, email [kolejnaepoka@proton.me](mailto:kolejnaepoka@proton.me). Please describe the signals you can measure without sending recordings or confidential details.
