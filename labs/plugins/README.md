# Plugin studies

[Temperature](temp.c) draws a reading using the released SDK health interface and compiles into a temporary `.S5P` during `verify.py --mac`.

[CINENAME](cinename/cinename.h) is a C11 parser and validation study for custom camera letter / reel number prefixes (`CINENAME.TXT`). It is **not** compiled into a `.S5P` plugin because the stable 3.1.1 runtime does not expose a file-naming prefix service; any future camera plugin would need a reviewed experimental service and hardware tests.

All Labs studies are excluded from the stable installer pack. Use [the released SDK](../../sdk/SDK_3_1.md) for compatible 3.1.1 plugins.
