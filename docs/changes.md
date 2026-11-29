# Migration from R006

R006 remains a historical experiment. Version 0.7 introduces explicit acquisition packets and independent qualification. Old fitted models must be refit because the scoring slots, energy criterion, per-arm calibration and digest format changed.

| R006 behavior | Version 0.7 behavior |
| --- | --- |
| A full row including W was required at current capture. | Current and motion are independent inputs with separate clocks, quality flags and sample arrays. |
| Repeating capture assigned a new token to the same physical trial. State lived only in one process. | A persistent ledger rejects reused trial IDs and nonincreasing counters within an acquisition epoch. |
| A first submission could grant permission before a later duplicate changed the state. | Binding and finalization are distinct. Duplicate before final closes the trial. A final result cannot be reissued. |
| Total residual RMS qualified an energetic trace, including unused frequencies. | In-band RMS is tested on samples that can contribute to the scored window. Qualification requires demonstrated session-held-out pairing advantage. |
| The context-only evaluation inherited the private-current eligibility filter. | Independent training eligibility, calibration and counts for each arm. Matched comparisons report their own denominator. |
| The evaluation harness needed a donor before recording an unknown context. | Unseen, ineligible or malformed motion packets are tallied. A valid trial identity and split are required to enumerate records. |
| One scalar motion channel and a model carrying its own digest. | Fixed channel vectors and ordering, external model pin, independent qualification and a ciphertext-free two-role demonstration. |

For a historical R006 synthetic export, use `tools/import_r006_fixture.py --input old.jsonl --config migrated.json --out new.jsonl`. Set the new configuration to the original synthetic clock, sample width and feature order, and freeze the new band, first slot and qualification parameters. The adapter shifts the known synthetic clock origin by first_sample_s. R006 physical rows lack an independent W clock and trusted acquisition counter. Re-export these from acquisition records. Reusing an old model hash or deriving missing physical evidence from W would change the experiment.

The offline evaluation accepts independently documented outcome labels. Its controls are paired-record statistics on stored data. A new pilot must also compare with the drive manufacturer's own observer, including tracking error and measured latency.
