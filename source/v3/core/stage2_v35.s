.section __S5U,__text,regular,pure_instructions
.thumb

/* v3.5 ISP_BACK 3D LUT builder post-hook trampolines (caves 0x070DD1B0 / 0x070DD1B8).
 * Reached via BL from 0x06753920 (photo) and 0x0651E8DA (view/video).
 * Preserves r0-r3, r12, lr (24 B, 8-byte SP aligned) across
 * _cam_v35_lut_stage_hook(r0=settings, r1=out, r2=path). */
.align 2
.globl _cam_v35_lut_photo_hook_asm
_cam_v35_lut_photo_hook_asm:
    push {r0, r1, r2, r3, r12, lr}
    movs r2, #0
    bl _cam_v35_lut_stage_hook
    pop {r0, r1, r2, r3, r12, lr}
    bx lr

.align 2
.globl _cam_v35_lut_view_hook_asm
_cam_v35_lut_view_hook_asm:
    push {r0, r1, r2, r3, r12, lr}
    movs r2, #1
    bl _cam_v35_lut_stage_hook
    pop {r0, r1, r2, r3, r12, lr}
    bx lr
