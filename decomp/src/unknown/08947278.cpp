// 0x08947278, 24 B: sets a vector to (x, y, 0.03). Written in x, y, z order; the stores come out as
// x, z, y because the scheduler fills the delay slot with the y store.
#include "unknown.h"

extern "C" void func_08947278(Vec3f* v, float x, float y)
{
    v->x = x;
    v->y = y;
    v->z = 0.03f;
}
