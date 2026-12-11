// 0x088065DC, 84 B: keep the current vector, set a new target, raise a flag, clear two fields.
#include "unknown.h"

extern "C" void func_088065DC(Unk088065DC* m, const Vec4i* v)
{
    m->target = *v;
    m->flag = 1;
    m->prev = m->cur;
    m->b = 0;
    m->a = 0;
}
