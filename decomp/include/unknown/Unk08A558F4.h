#ifndef RM3_UNKNOWN_UNK08A558F4_H
#define RM3_UNKNOWN_UNK08A558F4_H

#include "rm3_types.h"

/* One entry of the table that func_08A558F4 takes (block 29 builds one at 0x08D82E28): a label, the
 * function to run, an argument and a second text. Both texts come from string pointers of another file
 * (0x08D65830...). */
struct Unk08A558F4 {
    const char* m_label;
    int (*m_func)();
    int m_arg;
    const char* m_help;
};

RM3_OFFSET(Unk08A558F4, m_func, 0x04);
RM3_OFFSET(Unk08A558F4, m_arg, 0x08);
RM3_OFFSET(Unk08A558F4, m_help, 0x0C);
RM3_SIZE(Unk08A558F4, 0x10);

#endif
