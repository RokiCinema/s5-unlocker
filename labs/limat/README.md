# LIMAT · DC-S5 USB bench

**Like709 and V-Log standby, plus V-Log recording.** Original DC-S5 MC801 2.9, 3.1.1 Always On left installed. No plugin, firmware patch, file transfer, flash or direct hardware register writes. The same SD card stays inserted. Only the operator starts and stops recording.

**Experimental source for the original DC-S5 on firmware 2.9.** Active modes change live camera state. Keep cameras and cards disconnected for builds and simulations. No physical tests are part of the public checks. A 12-slot chart sweep has not been run.

From this directory, `sh build.sh test` on macOS builds the bench and runs a separate simulator against mock exchanges. It never launches the device tool. [limat.py](limat.py) models packing and table blending on any computer with Python 3. The [measurement notes](MATRIX.md) distinguish the traces, hypotheses and observations.

## Offline findings

[All 12 slots and the linear-light evidence](MATRIX.md) · [Offline verifier](offline_matrix.py). The packing is verified. The likely four-channel model and individual colour labels remain hypotheses. Routing and the main V-Log curve strongly support a pre-gamma position. The old Movie exclusion is superseded by the playback result.

## V-Log recording

**Confirmed on playback.** Enabling LIMAT with coefficient index 2 at +224 changed the internally recorded V-Log image. Quantitative chart measurements are deferred. Channel order, scaling and the exact processing stage remain open.

[Take 1](vlog-recording-01.txt) began with style 10, VCL 3, recording flag 1 and gamma path 0x11100. The log shows 23 bypassed, 46 active and 22 of 23 planned return samples at +224. The probe stopped early with exit 1. The precise guard that stopped it was not logged. Both baseline checks passed. Riley confirmed the red shift in the recorded file on playback. No frame values were measured.

Only use `./limat --vlog-recording` with approval during a manually started, stable V-Log take. Lock the shot, exposure and WB. Keep rolling through restoration. This comparison holds secondary log-gamma skipped for both masks and toggles LIMAT bypass alone. The other modes still require standby. If restoration is unconfirmed, stop recording normally and wait for card activity to finish before powering down.

## Current result · Movie standby

**Riley observed a red shift on the LCD in both Like709 and V-Log during the +224 LIMAT test.**

The read-only V-Log check (`./limat vlog-check`) confirmed style 10 and path 0x11100. The [V-Log comparison](vlog-paired-long.txt) (`./limat --vlog-long`) repeated the Like709 +224 test on coefficient index 2. All 46 B samples showed bypass mask 8, control 0x11 and coefficient +224. Both restoration checks passed. Riley reported “yep it got red”. The relative strength across styles was not measured.

The compact configuration builder sets skip at `0x86704862` even when calibration enables LIMAT. The compact and expanded skip flags stayed at 1 and the shadow word stayed at 4. We have not identified the precise instant of the earlier rewrite.

The normal commit copies that word, then checks a later RAM override at `0x06318966` (`0x867868F4..FE`). Zero leaves normal routing in charge. Both test masks temporarily skip secondary log-gamma. Only bit 2 changes between them. The Movie path read `0x11100`. We have not proved that skipping secondary log-gamma is visually neutral. This is a diagnostic, not a stock-equivalent setting.

- [Paired routing](like709-paired-route.txt) with local enable off showed hardware 4 → 12 → 8 → 12 → 4. All four samples at 8 cleared LIMAT bypass.
- [Colour comparison](like709-paired-colour.txt) repeated the gate and checked enabled zero. Hardware control then held 0x11 and coefficient index 2 held +32 across A (12, four samples), B (8, eight samples), A (12, four samples). Both runs restored baseline twice. No frames were sampled or recorded.

Riley saw no LCD change during the +32 repeat. The [longer comparison](like709-paired-long.txt) via `./limat --paired-long` used +224 on the same coefficient with 10/46/10 samples. All 46 B samples matched and restoration passed twice. Riley reported “image got more red”. This is a visual observation. The log covers register checks only. The exact channel mapping and magnitude remain unknown. A future locked chart comparison could quantify the shift and its reversal.

## Earlier shadow tests

The first route trial returned 4/4 at the delayed check. The [single --timing trial](like709-timing-01.txt) sampled hardware first with LIMAT disabled. Shadow read 0 before and just after the update request, then 4. All 76 post-request hardware reads returned 4. A flag read occupied 3.337–8.608 ms after RAM acknowledgement, leaving a gap during the transition. A shorter change cannot be excluded. Restoration matched twice. No colour trial. The printed timestamps bound sequential host transactions. The trace prints after cleanup.

## Standby reference for later approved sessions

After explicit approval for the intended camera and scope, use a fresh boot in USB Service Mode (Playback + AF-ON at power-on). Avoid Rec Quality, which can start card plugins. Use Creative Video standby, Like709 or V-Log, manual exposure and WB, a locked shot of coloured objects plus grey. Close other USB clients. Leave camera controls alone during a run.

From this directory use `./limat status` first. It only reads camera state. No argument opens no connection. The tool checks MC801 firmware signatures, three known runtime conflicts, standby and matching idle shadow/hardware samples. It cannot independently certify Always On, card contents or every possible plugin. Stop on any unexpected state.

- `./limat --paired-route` checks the two masks with local enable off on the tested Like709 path.
- `./limat --paired-colour` repeats that gate before the zero and +32 comparison. Watch for a change during B that reverses on return to A. Channel order, zero behaviour and arithmetic are unconfirmed.
- `./limat --paired-long` (Like709) and `./limat --vlog-long` (V-Log) are the +224 standby comparisons. `./limat vlog-check` is the read-only V-Log preflight.
- Earlier shadow and compact modes are historical probes.

Active modes write volatile settings and request a normal refresh. They can alter the preview. Use only within the approved scope. Stop on failure. Ctrl-C requests cleanup while connected. A timeout, mode change, unplug or shutdown can leave restoration unconfirmed. Do not retry writes or start recording. Power down completely, then recheck the baseline after a fresh start. The service history includes a reset during a different read.

## Routing finding

[Like709 native calibration trial 2](like709-native-02.txt) ran the corrected probe. Local enable reached 0x11. At the first sample after requesting compact skip zero and refreshing, compact and expanded skip both read 1, and RAM and hardware bypass both read 4. No immediate readback before refresh, so the trial cannot distinguish a rejected change from an overwritten or transient one. No colour coefficient was applied. Two restoration checks matched.

[Like709 native calibration trial 1](like709-native-01.txt) confirmed calibration reached the active descriptor and changed the local hardware control from 0x10 to 0x11. Both routing flags remained 1 and RAM/hardware bypass remained 4/4. The intermediate byte labelled built stayed zero. The probe incorrectly required it to be one, so it stopped before the compact routing or colour phases. Both restoration checks passed. The revised --native mode logs this byte and checks the downstream enable instead. Trial 2 above used the corrected check.

[Live Like709 upstream check](like709-upstream-01.txt) via `./limat upstream` (read-only, no refresh). All five samples showed selector 0x10, calibration and active flags 0, compact and expanded skip 1, shadow and hardware bypass 4, hardware control 0x10. Baseline unchanged. This matches the compact path. With calibration off both builders predict bypass, so the samples alone cannot distinguish execution or identify the writer during the previous timing trial.

### FW 2.9 trace after the timing trial

Offline disassembly of the archived RTOS shows two routes in the same dispatcher. Earlier attribution of the overwrite to the refresh itself is unproven.

- 86704C70 → 8670498E builds a configuration. Its tail calls 867047A6. Both branches at 8670485C end at 86704862 with skip set. The compact field is at configuration + 15C + 36. The final store also advances the working pointer used for subsequent flags.
- At 86704D46, 86704D9A and 86704DD0, bit 4 selects between two consumers. The selector comes from the literal at 867050E4 **minus C8**. The archived data has 10 hex there, favouring the compact path. This is a different session from the bench run.
- Set branch → 86703D58 → 86703ADC copies 48 hex bytes at 86703BBA. When the setup gate permits, 8673822A calls 86737F94 to expand the compact flag into request + 6C. Clear branch → 86704602 can call 86704466 → 86704368. This builder honours the calibration enable at 86704450 and submits its result at 86704548. A second call at 86704690 only uses other output fields. Do not assume the conditional builder is specific to stills or change the global selector.
- Both routes can reach 86775548 → 86566172 → 86595BD8. The request mirror is populated from incoming data, then the packer builds the shadow word. The independent coefficient builder also sets the availability flag. In both batch 6 captures the flag is off, compact and expanded skip are one, and shadow bypass is zero. These records cannot identify a runtime writer.
- 86703FBA calls 86781638 to queue a refresh after setup. The flag consumer at 8678688C calls 86738340 → 8676ACEA → 86595E24 on the pending path. The final copy reads the packed word. Consuming a refresh is not evidence that the configuration builder ran again.

The paired test leaves the compact builder unchanged. The PP1 prototype and the Movie routing trace explain the earlier zero-mask approach. Readbacks are sequential and cannot establish frame timing.

The standalone program uses PP1 halfword framing and the existing Mac IOKit transport. The AREA 14 client and its mailbox permissions are unchanged. Writes are restricted to fixed calibration, routing, shadow and refresh fields. No arbitrary address or value input.

## Optional evidence analysis

Run `python3 -B check.py` for synthetic inventory tests. To analyze existing captures with [check.py](check.py) or [offline_matrix.py](offline_matrix.py), set `LIMAT_EVIDENCE` to a local directory matching the original capture layout. The latter also needs Capstone 5. The expected inputs are listed in those scripts under `dumps/` and `s5-unlocker-exp/.build/`. We include the experiment logs here. Vendor firmware and memory captures are excluded. The default tests use neither.

| Captures | What they establish |
| --- | --- |
| Like709 ISP4, V-Log ISP4 and ISP5 | Paired hardware and shadow snapshots agree. Bypass on, local enable off, all 12 coefficients zero. |
| Batch 6 V-Log and Like709 | Shadow bypass clear, local enable off, all coefficients zero. No simultaneous physical register sample. This does not identify what cleared bypass. |
| Earlier Like709 trial | Separately reported armed shadow state with 2048 and no visible response. No paired active hardware capture or recorded pixel measurement. |

The stills writer retains nine bits per coefficient. The front end packs 16-bit fields and its effective precision is unknown. If the multiplier takes the low nine bits, 2048 and 1024 both become zero. A zero coefficient only implies pass-through under some models. The signed truncation table is a simulation.
