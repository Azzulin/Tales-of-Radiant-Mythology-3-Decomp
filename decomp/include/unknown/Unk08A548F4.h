#ifndef RM3_UNKNOWN_UNK08A548F4_H
#define RM3_UNKNOWN_UNK08A548F4_H

#include "rm3_types.h"

/* The object func_08A548F4 returns (a global, by its use: no argument). Block 29 reads two flags at
 * +0x7B2/+0x7B3 that pick a float range, and writes a state at +0x7AC and a flag at +0x7B0. */
struct Unk08A548F4 {
    char pad000[0x7AC];
    int m_7AC;
    unsigned char m_7B0;
    char pad7B1[1];
    unsigned char m_7B2;
    unsigned char m_7B3;
};

RM3_OFFSET(Unk08A548F4, m_7AC, 0x7AC);
RM3_OFFSET(Unk08A548F4, m_7B0, 0x7B0);
RM3_OFFSET(Unk08A548F4, m_7B2, 0x7B2);
RM3_OFFSET(Unk08A548F4, m_7B3, 0x7B3);

#endif
