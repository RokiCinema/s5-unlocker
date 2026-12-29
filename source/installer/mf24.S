// 3K 24p MF Assist crop-height preview fix (0x008D case only).
// CASE_OFFSET and FREE_OFFSET are supplied per layout variant when assembling
// the 76 embedded hook patches used by Pb2Builder in docs/index.html.
// No stores, calls, stack changes, or persistent state.
// r1 holds incoming APSR for the original epilogue; keep it untouched.
// r0 is scratch restored by the caller; r2 is the divisor/output.
// The incoming cmp r7, #1 selects which consumer runs after the epilogue.
.syntax unified
.thumb
.cpu cortex-a7
.text
.balign 4
.org CASE_OFFSET
    b.w trial
resume:
.org FREE_OFFSET
trial:
    cmp r7, #1
    bne original
    ldr r0, =0x06fb2eb4      // full 3:2 row
    cmp r6, r0
    bne original
    // Validate the caller chain in order before looking further up the stack.
    // Existing wrapper saves 12 bytes. Frame sizes 104, 48, 72, 56.
.macro caller off, pcval
    ldr r0, [sp, #(12+\off-4)]
    ldr r2, =\pcval
    cmp r0, r2
    bne original
.endm
    caller 104, 0x0653de79
    caller 152, 0x0653d787
    caller 224, 0x065c243f
    caller 280, 0x06786b87
    ldr r0, [sp, #(12+0x34)]
    ldr r2, =0x08f5ba50
    cmp r0, r2
    bne original
    ldr r0, [r2, #0x20]     // local mode index passed to descriptor lookup
    cmp r0, #8
    bne original
    ldr r2, =0x08f5ba20
    ldr r0, [r2, #0x1c]
    cmp.w r0, #0x22c
    bne original
    ldrh r0, [r2, #0x28]
    cmp r0, #2
    bne original
    ldr r0, [r2, #0x2c]
    cmp r0, #30
    bne original
.macro expect op, addr, val
    ldr r0, =\addr
    \op r0, [r0]
    movw r2, #\val
    cmp r0, r2
    bne original
.endm
    expect ldrb, 0x08cc4b76, 6
    expect ldrb, 0x08cc59ec, 0
    expect ldrb, 0x08cc59e6, 0
    expect ldrh, 0x08cc553a, 0x8d
    expect ldrb, 0x08cc84dd, 3
    expect ldrh, 0x08cc1d2c, 0x100
    expect ldrh, 0x08a9288c, 0x1001
    expect ldr, 0x0b3c9510, 0
    ldr r0, =0x08af70d8
    ldrh r0, [r0]
    tst.w r0, #6
    bne original
    // Use the smaller 3:2 row only for the local scale operation.
    // r6 is restored by the enclosing geometry routine before it returns.
    ldr r0, [r6]
    movw r2, #6000
    cmp r0, r2
    bne original
    ldr r0, [r6,#4]
    movw r2, #4000
    cmp r0, r2
    bne original
    ldr r0, [r6,#0x118]
    movw r2, #3984
    cmp r0, r2
    bne original
    ldr r0, [r6,#0x11c]
    movw r2, #2656
    cmp r0, r2
    bne original
    addw r6, r6, #0x118
    movw r2, #3168
    b.w resume
original:
    movw r2, #4000
    b.w resume
.ltorg
