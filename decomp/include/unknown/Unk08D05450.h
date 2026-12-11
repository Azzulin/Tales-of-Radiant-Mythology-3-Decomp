#ifndef RM3_UNKNOWN_UNK08D05450_H
#define RM3_UNKNOWN_UNK08D05450_H

#include "rm3_types.h"
#include "unknown/Unk08D05260.h"

/* Class whose vtable slots start at 0x08D05450 (_ZTV at 0x08D05448). Constructor at 0x08A5FBC4, which
 * calls 0x08A5D4DC first (the base constructor, probably a copy of Unk08D05260's); same size, and
 * func_08A5DEB8 takes both, so it is modelled as a subclass of Unk08D05260. */
class Unk08D05450 : public Unk08D05260 {
public:
    Unk08D05450(int kind, float a, float b, float c);
};

RM3_SIZE(Unk08D05450, 0xE00);

#endif
