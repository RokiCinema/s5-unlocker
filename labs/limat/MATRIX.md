# DC-S5 LIMAT · what MC801 2.9 establishes

**The S5 can change recorded colour through LIMAT. The strongest interpretation is a correction on four channels before the main gamma curve.** The evidence for linear input at gamma is strong. The exact operation inside LIMAT is still unobserved. Treat the 12 controls as numbered slots until their effects are measured.

Riley saw a red shift at slot 2, +224, in Like709 and V-Log standby and confirmed the shift in the saved V-Log [take](vlog-recording-01.txt). The probe held bit 3 (secondary log-gamma bypass) set in both conditions and changed only bit 2 across the comparison. It sampled 23 bypassed, 46 active and 22 return states, then stopped one sample early. Both restoration checks matched. This is a qualitative observation. No MOV was analysed for this study.

## Exact slot map and candidate interpretation

The normal Movie packer sends 12 halfwords to six successive words, without a permutation or software gain adjustment. The reduced branch masks exactly six. The rightmost column is **one possible assignment**, using destination first, no explicit diagonal, and channel order R, Gr, Gb, B. An arrow identifies a possible influence, without specifying its sign. Transposing every arrow leaves the reduction pattern unchanged.

| Slot | Movie register | Half | Reduced branch | Candidate influence |
|---:|---|---|---|---|
| 0 | 0x7B1980B0 | low | kept | Gr → R |
| 1 | 0x7B1980B0 | high | cleared | Gb → R |
| 2 | 0x7B1980B4 | low | kept | B → R |
| 3 | 0x7B1980B4 | high | kept | R → Gr |
| 4 | 0x7B1980B8 | low | cleared | Gb → Gr |
| 5 | 0x7B1980B8 | high | kept | B → Gr |
| 6 | 0x7B1980BC | low | cleared | R → Gb |
| 7 | 0x7B1980BC | high | cleared | Gr → Gb |
| 8 | 0x7B1980C0 | low | cleared | B → Gb |
| 9 | 0x7B1980C0 | high | kept | R → B |
| 10 | 0x7B1980C4 | low | kept | Gr → B |
| 11 | 0x7B1980C4 | high | cleared | Gb → B |

- At `0x8676AC8E` the wrapper passes the test for mode 3 and a separate flag to `0x865964F0`. The test for mode 3 controls slot reduction. Bit 4 of the control word clears only in mode 3 with the other flag zero. Both archived batch 6 captures show mode 2, flag 0. The mode is separate from the Photo Style. The commit copies the six words in order at `0x86595E94..AA`. A separate control after the words holds a one-bit switch and a 14-bit field. Its role in pixel processing is unknown.
- Removing every edge touching channel 2 (zero based) from four channels with three directed neighbours each precisely reproduces the mask. No other channel does so under this ordering. A contiguous 3×4 or 4×3 array losing one row and one column fails this check. Arbitrary layouts remain possible.
- The same mode-3 selector also forces the third element of each of two four-element PP1 pedestal groups to zero at `0x86595896`. This independently supports a four-lane design with a redundant third lane. Yet WB1 at `0x86594F92` substitutes unity for the **fourth** gain in its first group in this mode. Block-specific packing matters.
- At `0x8652FAC0` WB explicitly expands three input gains A, B, C to CBBA, BCAB, BACB or ABBC depending on phase. The two batch 6 captures match BCAB. The PP1 observations report a phase change going into recording. There is no corresponding phase permutation in the traced LIMAT interpolation and packing. Copying the WB raster order onto LIMAT would be unjustified. The red shift is compatible with the slot 2 hypothesis but cannot identify the donor channel or distinguish adding red from reducing its complement.

## How the values reach the block

The Movie builder `0x8652E9CA` and stills builder `0x867CA088` both interpolate two 12-element signed arrays, using `0x866658B4`. For each slot the first endpoint wins at weight ≤256, the second at ≥512. In between, the result is A plus the rounded fraction (B−A) × (weight−256) / 256. The signed division path adds 128 for positive products and subtracts 127 for negative products before truncation toward zero, giving ties toward positive infinity. These constants describe **table blending**, not the silicon multiplier scale.

A traced context builder takes the fifth WB descriptor halfword at input +0xA08 and copies it to context +0x24A (`0x865277B4..BC`). The archived profile reconstruction independently reproduced the adjacent YC controls across 20 WB and 16 style observations. It did not measure live LIMAT weights. Setting both endpoints equal makes the coefficient independent of the blend. The two tables are not separate standby and recording matrices.

The Movie and stills slices are all zero across 20 factory records in both archived copies. No populated example anchors the signs or axes. The stills writer `0x865174AC` retains nine bits of each halfword. Movie passes the full halfwords. Shared calibration makes a nine-bit design plausible. Signed width, divisor, diagonal compensation, black subtraction, internal clamping and rounding of **pixels** remain unresolved. +224 survives many formats. The old +2048 would become zero under a nine-bit mask, but Movie truncation has not been demonstrated.

## Placement and linearity

1. **Routing.** The margin and selector analysis remains useful despite its superseded conclusion about activation. The two margin gates at `0x86568522` and `0x86568994` account for the combined MDF/LIMAT neighbourhood upstream of the main gamma path. Movie selector 0x11100 takes the direct path. The margin evidence groups MDF and LIMAT and cannot establish every operation within that group. Register address order alone does not establish pixel order.
2. **Which curve is log?** In all three register snapshots the secondary curve at offset 0xD0 is a straight 1/16 ramp with a one-code adjustment at the last endpoint. In the two V-Log captures the main 48-segment curve at offset 0x170 is identical. Its output at input 4096 is 512 (12-bit). The Like709 curve gives 128 there. A linear secondary table does not guarantee that bypassing its whole block is visually neutral.
3. **Independent numerical check.** Decode the packed widths and cumulative rises. Use the WB1 black convention of 512 × 8 = 4096. Use one point (6912, 1973) to set the input scale of the project V-Log equation. This gives L = (input − 4096) / 8785.058. For the 40 remaining above-black knots inside the 17-bit domain, 4096 × (0.241514 log10(L + 0.00873) + 0.598206) predicts output with **1.105 codes RMS and 2.984 maximum absolute error** on a 12-bit scale. All tested knots are in the log branch. The same model misses Like709 by about 566 codes RMS. V-Log input doublings above black from 4096 to 65536 give 296.50, 297.81, 298.12 and 296.44 output codes per step. The expected high-end slope is 297.79.
4. **Limit.** This checks the shape of a programmed curve, not exposure measurements. It strongly supports linear-domain values arriving at the main V-Log encoder. It cannot establish that LIMAT itself is a constant matrix, that its input is proportional to photons, or that there is no intervening nonlinear operation. For example, both a direct addition and a channel-difference term could cause a red shift. Only the latter necessarily preserves equal-channel neutrals. The separate Kelvin-dependent 3×3 metadata calculation does not supply missing LIMAT labels.

## Reproduce offline

See [optional capture analysis](README.md#optional-evidence-analysis) for file requirements. The verifier traces selected routines and checks table layout and gamma curves. It does not simulate silicon. The portable model uses synthetic data.
