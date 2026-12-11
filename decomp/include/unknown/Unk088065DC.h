#ifndef RM3_UNKNOWN_UNK088065DC_H
#define RM3_UNKNOWN_UNK088065DC_H

#include "rm3_types.h"
#include "common/vec.h"

/* func_088065DC: something that moves towards a target vector. */
struct Unk088065DC {
    char pad000[0x420];
    Vec4i m_cur;
    Vec4i m_target;
    char pad440[0x45C - 0x440];
    int m_45C;
    int m_460;
    char pad464[0x470 - 0x464];
    Vec4i m_prev;
    char m_flag;
};

RM3_OFFSET(Unk088065DC, m_cur, 0x420);
RM3_OFFSET(Unk088065DC, m_target, 0x430);
RM3_OFFSET(Unk088065DC, m_45C, 0x45C);
RM3_OFFSET(Unk088065DC, m_460, 0x460);
RM3_OFFSET(Unk088065DC, m_prev, 0x470);
RM3_OFFSET(Unk088065DC, m_flag, 0x480);

#endif
