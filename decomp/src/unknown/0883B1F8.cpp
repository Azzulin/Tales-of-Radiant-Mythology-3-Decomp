// 0x0883B1F8, 52 B: a * 100 / b, or 0 when a is 0 (signed division with the zero check).
#include "unknown.h"

extern "C" int func_0883B1F8(Unk0883B1F8* r)
{
    if (r->m_value == 0)
        return 0;
    return r->m_value * 100 / r->m_total;
}
