#ifndef RM3_UNKNOWN_UNK08D05550_H
#define RM3_UNKNOWN_UNK08D05550_H

#include "rm3_types.h"

/* Abstract class whose vtable slots start at 0x08D05550 (_ZTV at 0x08D05548): an inline virtual
 * destructor and three pure virtuals. Every virtual is inline, so it has no key function: each file that
 * needs it emits the vtable and the destructors as COMDAT copies (.gnu.linkonce). The copies the linker
 * kept are in block 35 (D1 at 0x08A603F4, D0 at 0x08A60404). */
class Unk08D05550 {
public:
    virtual ~Unk08D05550() {}
    virtual void v2(void* p) = 0;
    virtual void v3(void* p) = 0;
    virtual void v4() = 0;
};

#endif
