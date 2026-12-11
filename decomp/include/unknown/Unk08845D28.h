#ifndef RM3_UNKNOWN_UNK08845D28_H
#define RM3_UNKNOWN_UNK08845D28_H

#include "rm3_types.h"

/* func_08845D28: owner of 16 pointer slots at +0x104. */
struct Unk08845D28 {
    char pad000[0x104];
    void* m_slots[16];
};

RM3_OFFSET(Unk08845D28, m_slots, 0x104);

#endif
