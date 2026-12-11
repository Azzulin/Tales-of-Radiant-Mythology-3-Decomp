#ifndef RM3_UNKNOWN_UNK08D05260_H
#define RM3_UNKNOWN_UNK08D05260_H

#include "rm3_types.h"

/* Class whose vtable slots start at 0x08D05260 (_ZTV at 0x08D05258). Constructor at 0x08A5D778, 0xE00
 * bytes (block 29 allocates it with new). Block 29 calls slots 9 (+0x24), 17 (+0x44) and 18 (+0x48), and
 * deletes it through the virtual destructor (slot 1).
 *
 * It has its own operator new (0x08AAF780, not the global one), declared throw(): the original tests for
 * null right after allocating, before evaluating the constructor's arguments, which GCC does only for an
 * operator new that cannot throw. Its delete counterpart is probably 0x08AAF7DC (D0 destructors call it). */
class Unk08D05260 {
public:
    static void* operator new(unsigned int size) throw();
    Unk08D05260(int kind, float a, float b, float c);
    virtual ~Unk08D05260();
    virtual void v2();
    virtual void v3();
    virtual void v4();
    virtual void v5();
    virtual void v6();
    virtual void v7();
    virtual void v8();
    virtual void v9(int x, int y);
    virtual void v10();
    virtual void v11();
    virtual void v12();
    virtual void v13();
    virtual void v14();
    virtual void v15();
    virtual void v16();
    virtual void v17();
    virtual void v18();
    char pad004[0xE00 - 4];
};

RM3_SIZE(Unk08D05260, 0xE00);

#endif
