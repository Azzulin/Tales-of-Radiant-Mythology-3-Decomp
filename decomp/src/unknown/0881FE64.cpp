// 0x0881FE64, 44 B: check 3 (func_0883ACD4) on the object found by func_08837DA4 is not positive.
#include "unknown.h"

extern "C" int func_0881FE64(void* self, void* key)
{
    return func_0883ACD4(func_08837DA4(key), 3) <= 0;
}
