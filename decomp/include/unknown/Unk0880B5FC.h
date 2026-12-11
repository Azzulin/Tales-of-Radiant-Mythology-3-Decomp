#ifndef RM3_UNKNOWN_UNK0880B5FC_H
#define RM3_UNKNOWN_UNK0880B5FC_H

#include "rm3_types.h"
#include "unknown/Unk0880B5FCHandler.h"

/* func_0880B5FC: an object that calls slot 4 of a handler it holds. */
struct Unk0880B5FC {
    int m_00;
    Unk0880B5FCHandler* m_handler;
};

RM3_OFFSET(Unk0880B5FC, m_handler, 0x04);

#endif
