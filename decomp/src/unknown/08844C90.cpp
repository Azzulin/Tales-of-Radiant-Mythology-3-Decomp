// 0x08844C90, 8 B: returns a pointer 0x120 bytes past its argument.
// Written by the local LLM loop (docs/LOCAL_LLM.md).
#include "unknown.h"

extern "C" void* func_08844C90(void* p)
{
    return (char*)p + 0x120;
}
