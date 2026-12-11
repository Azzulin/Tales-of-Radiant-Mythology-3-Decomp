#ifndef RM3_UNKNOWN_UNK0883B1F8_H
#define RM3_UNKNOWN_UNK0883B1F8_H

#include "rm3_types.h"

/* func_0883B1F8: a value and a total (the function returns value * 100 / total). */
struct Unk0883B1F8 {
    char pad000[0x1C];
    int m_value;
    int m_total;
};

RM3_OFFSET(Unk0883B1F8, m_value, 0x1C);
RM3_OFFSET(Unk0883B1F8, m_total, 0x20);

#endif
