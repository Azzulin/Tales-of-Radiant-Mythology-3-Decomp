#ifndef RM3_UNKNOWN_UNK088386B0_H
#define RM3_UNKNOWN_UNK088386B0_H

#include "rm3_types.h"

/* func_088386B0: owner of a bit array at +0x144. */
struct Unk088386B0 {
    char pad000[0x144];
    unsigned int m_bits[8];
};

RM3_OFFSET(Unk088386B0, m_bits, 0x144);

#endif
