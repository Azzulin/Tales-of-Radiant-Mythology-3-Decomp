#ifndef RM3_COMMON_VEC_H
#define RM3_COMMON_VEC_H

/* Small vectors that many areas pass around. Their real names are not known yet; the code shows only
 * their shape. */

struct Vec3f {
    float x, y, z;
};

struct Vec4i {
    int x, y, z, w;
};

#endif
