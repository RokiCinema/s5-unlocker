#pragma once
#include <stdint.h>
#define COLOUR_TABLE 0x334c5554u
#define COLOUR_VERSION 1u
typedef struct {
    uint8_t style;      // selected style, e.g. 32
    uint8_t path;       // 0 photo, 1 view/movie
    uint8_t vlog;       // adapter confirmed compatible base and stage
    uint8_t available;  // adapter ruled out filters or an active conflicting grade
} ColourEvent;
typedef struct {
    uint32_t mode;
    uint32_t node[729];
} ColourTable;
