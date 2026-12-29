// Camera-specific colour eligibility hooks compiled directly into S5UCORE.BIN.
// Keeps two system files on the SD card (S5U.BIN + S5UCORE.BIN) with no third adapter binary.
// Future camera models compile their own S5UCORE.BIN implementing the same COLOUR_TABLE contract.
#pragma once

#include "colour_port.h"
#include "v35_services.h"

#ifndef S5U_V35_CODE
#define S5U_V35_CODE
#endif

typedef struct {
    uint32_t bank[2];
    uint8_t type, zero;
    uint16_t extra;
    ColourTable data; // First word is table selector until borrowed for mode.
} S5ColourStage;
_Static_assert(sizeof(S5ColourStage) == 2932u, "stage size");

typedef struct {
    uint8_t selected, base, settings[41], path, grade_active;
} S5ColourSnapshot;

static inline S5U_V35_CODE int s5_camera_dispatch_colour(
    S5uHandler owner, const S5ColourSnapshot *p, S5ColourStage *stage
) {
    if (!owner || !p || !stage) return 0;
    uint8_t kind = p->settings[8];
    if (p->base != 10u || (kind != 10u && kind != 11u) || p->path > 1u ||
        p->settings[40] != 22u || stage->data.mode > 2u || p->grade_active) {
        ColourEvent veto = {p->selected, p->path, 0u, 0u};
        owner(&veto, (void *)0);
        return 0;
    }
    ColourEvent e = {p->selected, p->path, 1u, 1u};
    if (!owner(&e, &stage->data)) return 0;
    stage->type = (uint8_t)stage->data.mode;
    stage->data.mode = 7u;
    return 1;
}
