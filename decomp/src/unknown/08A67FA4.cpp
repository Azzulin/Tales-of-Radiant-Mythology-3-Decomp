// 0x08A67FA4, 12 B: returns 6.0f. The constant is the one at 0x08B2B150, which an earlier file brought
// in: the original linker merged equal float constants across files (T-62).
#include "unknown.h"

extern "C" float func_08A67FA4()
{
    return 6.0f;
}
