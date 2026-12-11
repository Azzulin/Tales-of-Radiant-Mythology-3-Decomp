// 0x0895136C, 112 B: the end of the file that closes block 3 of the map. A global set at startup from
// three globals of other files, so GCC emits the static initializer (0x0895136C) and _GLOBAL__I_
// (0x089513BC), whose entry is in .ctors. Block 4 ends with the same expression over three other globals.
#include "unknown.h"

int g_08D9A3D0 = D_08D46CF0 + D_08D46CF4 + D_08D46D08 * 2 + 10;
