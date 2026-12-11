#ifndef RM3_UNKNOWN_UNK08B2E8D0_H
#define RM3_UNKNOWN_UNK08B2E8D0_H

#include "rm3_types.h"

/* Class whose vtable slots start at 0x08B2E8D0 (_ZTV at 0x08B2E8C8; it is the variable alfa_947CEE69
 * that EXP_ALFASYSTEM exports). Its two constructor copies are at 0x0882C2C4 (C2) and 0x0882C2EC (C1). */
class Unk08B2E8D0 {
public:
    Unk08B2E8D0(int owner);
    virtual ~Unk08B2E8D0();
    int m_owner;
    int m_08;
    int m_0C;
    int m_kind;
    int m_14;
};

RM3_OFFSET(Unk08B2E8D0, m_owner, 0x04);
RM3_OFFSET(Unk08B2E8D0, m_08, 0x08);
RM3_OFFSET(Unk08B2E8D0, m_0C, 0x0C);
RM3_OFFSET(Unk08B2E8D0, m_kind, 0x10);
RM3_OFFSET(Unk08B2E8D0, m_14, 0x14);

#endif
