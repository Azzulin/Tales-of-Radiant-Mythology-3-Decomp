// 0x0882C2C4, 80 B: constructor of the class with the vtable at 0x08B2E8D0. GCC 3.3 emits it twice: the
// base-object copy (C2) at 0x0882C2C4, then the complete-object copy (C1) at 0x0882C2EC.
// It matches only as an initializer list in declaration order.
#include "unknown.h"

Unk08B2E8D0::Unk08B2E8D0(int owner) : m_owner(owner), m_08(0), m_0C(0), m_kind(8), m_14(0) {}
