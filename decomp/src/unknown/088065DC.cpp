// 0x088065DC, 84 B: keep the current vector, set a new target, raise a flag, clear two fields.
#include "unknown.h"

extern "C" void func_088065DC(Unk088065DC* m, const Vec4i* v)
{
    m->m_target = *v;
    m->m_flag = 1;
    m->m_prev = m->m_cur;
    m->m_460 = 0;
    m->m_45C = 0;
}
