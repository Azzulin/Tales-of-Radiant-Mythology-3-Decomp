#ifndef RM3_UNKNOWN_UNK08D33868_H
#define RM3_UNKNOWN_UNK08D33868_H

#include "rm3_types.h"
#include "unknown/Unk08D05550.h"
#include "unknown/functions.h"

/* Subclass of Unk08D05550 with vtable slots at 0x08D33868 (_ZTV at 0x08D33860). All inline too: the
 * kept copies of its destructors and virtuals are inside the file that ends block 36
 * (0x08A98A78-0x08A98AF0). One global object of it lives at 0x0991F610. */
class Unk08D33868 : public Unk08D05550 {
public:
    Unk08D33868() {}
    virtual ~Unk08D33868() {}
    virtual void v2(void* p) { func_08AAF5D0(p); }
    virtual void v3(void* p) { func_08AAF62C(p); }
    virtual void v4() {}
};

#endif
