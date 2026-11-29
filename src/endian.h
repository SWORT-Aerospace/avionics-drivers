/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * Private byte-order helpers. Every conversion from wire bytes to a signed
 * integer goes through here, so none of the drivers depends on
 * implementation-defined unsigned-to-signed conversion.
 */
#ifndef SWORT_ENDIAN_H
#define SWORT_ENDIAN_H

#include <stdint.h>

static inline uint16_t swort_be16u(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[0] << 8) | (uint16_t)p[1]);
}

static inline uint16_t swort_le16u(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[1] << 8) | (uint16_t)p[0]);
}

static inline uint32_t swort_le32u(const uint8_t *p)
{
    return ((uint32_t)p[3] << 24) | ((uint32_t)p[2] << 16) | ((uint32_t)p[1] << 8) |
           (uint32_t)p[0];
}

static inline uint32_t swort_le24u(const uint8_t *p)
{
    return ((uint32_t)p[2] << 16) | ((uint32_t)p[1] << 8) | (uint32_t)p[0];
}

static inline int16_t swort_u16_to_s16(uint16_t u)
{
    int32_t v = (int32_t)u - (((u & 0x8000u) != 0u) ? 65536 : 0);
    return (int16_t)v;
}

static inline int32_t swort_u32_to_s32(uint32_t u)
{
    int64_t v = (int64_t)u - (((u & 0x80000000u) != 0u) ? 4294967296LL : 0);
    return (int32_t)v;
}

static inline int8_t swort_u8_to_s8(uint8_t u)
{
    int16_t v = (int16_t)((int16_t)u - (((u & 0x80u) != 0u) ? 256 : 0));
    return (int8_t)v;
}

static inline int16_t swort_be16s(const uint8_t *p)
{
    return swort_u16_to_s16(swort_be16u(p));
}

static inline int16_t swort_le16s(const uint8_t *p)
{
    return swort_u16_to_s16(swort_le16u(p));
}

static inline int32_t swort_le32s(const uint8_t *p)
{
    return swort_u32_to_s32(swort_le32u(p));
}

#endif /* SWORT_ENDIAN_H */
