// 0x088386B0, 40 B: is bit n of the bit array at +0x144 clear?
#include "unknown.h"

extern "C" int func_088386B0(Unk088386B0* o, int n)
{
    return (o->m_bits[n >> 5] & (1 << (n & 31))) == 0;
}
