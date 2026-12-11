// 0x0881F1CC, 40 B: is the ratio of the object found by func_08837DA4 below 20 %? The first argument is
// unused (probably `this`).
#include "unknown.h"

extern "C" int func_0881F1CC(void* self, void* key)
{
    return func_0883B1F8(func_08837DA4(key)) < 20;
}
