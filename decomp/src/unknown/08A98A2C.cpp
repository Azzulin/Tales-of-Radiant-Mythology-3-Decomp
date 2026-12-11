// 0x08A98A2C, 260 B: the end of the file that closes block 36 of the map. One global object of a class whose
// destructors and virtuals are all inline (unknown.h). GCC emits the static initializer (0x08A98A2C), the
// out-of-line copies (COMDAT) of the subclass's destructors D1 and D0 and of its three virtuals
// (0x08A98A78-0x08A98AF0), then _GLOBAL__I_ (0x08A98AF0) and _GLOBAL__D_ (0x08A98B10). It also emits copies
// of the base class's destructors and of both vtables, but the linker kept those from earlier files: only
// with -ffunction-sections do the copies land between the static initializer and _GLOBAL__I_ (T-63).
#include "unknown.h"

Unk08D33868 g_0991F610;
