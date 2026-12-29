#!/bin/sh
set -eu
cd "$(dirname "$0")"
clang -std=c11 -O2 -Wall -Wextra -Werror -Wno-deprecated-declarations limat.c usb_bridge.c -framework IOKit -framework CoreFoundation -o limat
if [ "${1:-}" = test ]; then
    sim=$(mktemp "${TMPDIR:-/tmp}/limat-test.XXXXXXXX")
    trap 'rm -f "$sim"' EXIT
    clang -Wall -Wextra -Werror -fsanitize=address,undefined test.c -o "$sim"
    "$sim"
fi
