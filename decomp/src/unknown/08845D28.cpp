// 0x08845D28, 44 B: put p in the first empty slot of the 16 at +0x104.
#include "unknown.h"

extern "C" void func_08845D28(Unk08845D28* o, void* p)
{
    for (int i = 0; i < 16; i++) {
        if (o->m_slots[i] == 0) {
            o->m_slots[i] = p;
            return;
        }
    }
}
