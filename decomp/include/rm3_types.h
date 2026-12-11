#ifndef RM3_TYPES_H
#define RM3_TYPES_H

/*
 * Checks for the shared types (CONVENTIONS.md, "Types").
 *
 * RM3_OFFSET(Type, field, offset) stops the build when `field` is not at `offset` in `Type`. Every field
 * whose offset is known from the binary gets one, right after the type: when two views of one type are
 * merged, or a field is added in the middle, a wrong layout fails to compile instead of changing code
 * somewhere else. It is a typedef of an array whose size is -1 when the check fails, so it emits no bytes.
 * (GCC 3.3 has no static_assert; offsetof warns on classes with a vtable, hence the cast from address 16.)
 *
 * RM3_SIZE(Type, size) does the same for the size of the whole type, when it is known (an allocation, an
 * array stride).
 */

#define RM3_CAT2(a, b) a##b
#define RM3_CAT(a, b) RM3_CAT2(a, b)
#define RM3_OFFSET(T, f, off) \
    typedef char RM3_CAT(rm3_offset_check_, __LINE__)[((unsigned long)&((T*)16)->f - 16 == (off)) ? 1 : -1]
#define RM3_SIZE(T, size) \
    typedef char RM3_CAT(rm3_size_check_, __LINE__)[(sizeof(T) == (size)) ? 1 : -1]

#endif
