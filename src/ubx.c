/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * u-blox UBX protocol parser, encoder and decoders. Message layouts and
 * sources are in docs/devices/UBX.md.
 */
#include "swort/ubx.h"

#include <string.h>

#include "endian.h"

void ubx_parser_init(ubx_parser_t *p)
{
    if (p == NULL) {
        return;
    }
    p->head = 0;
    p->tail = 0;
    memset(&p->stats, 0, sizeof(p->stats));
}

size_t ubx_parser_write(ubx_parser_t *p, const uint8_t *data, size_t len)
{
    if (p == NULL || data == NULL || len == 0u) {
        return 0;
    }
    if (p->tail + len > sizeof(p->buf) && p->head > 0u) {
        size_t pending = p->tail - p->head;
        memmove(p->buf, &p->buf[p->head], pending);
        p->head = 0;
        p->tail = pending;
    }
    size_t space = sizeof(p->buf) - p->tail;
    size_t n = (len < space) ? len : space;
    memcpy(&p->buf[p->tail], data, n);
    p->tail += n;
    return n;
}

const ubx_stats_t *ubx_parser_stats(const ubx_parser_t *p)
{
    return (p == NULL) ? NULL : &p->stats;
}

size_t ubx_parser_pending(const ubx_parser_t *p)
{
    return (p == NULL) ? 0u : p->tail - p->head;
}

size_t ubx_parser_sizeof(void)
{
    return sizeof(ubx_parser_t);
}

void ubx_checksum(const uint8_t *data, size_t len, uint8_t *ck_a, uint8_t *ck_b)
{
    uint8_t a = 0;
    uint8_t b = 0;
    for (size_t i = 0; i < len; i++) {
        a = (uint8_t)(a + data[i]);
        b = (uint8_t)(b + a);
    }
    *ck_a = a;
    *ck_b = b;
}

static void drop(ubx_parser_t *p, size_t n)
{
    p->head += n;
    p->stats.bytes_discarded += (uint32_t)n;
}

swort_status_t ubx_parser_next(ubx_parser_t *p, ubx_frame_t *frame)
{
    if (p == NULL || frame == NULL) {
        return SWORT_E_ARG;
    }
    /* Every iteration either returns or advances head by at least one byte,
     * so the loop runs at most (tail - head) times. */
    while (p->head < p->tail) {
        const uint8_t *b = &p->buf[p->head];
        size_t avail = p->tail - p->head;

        if (b[0] != UBX_SYNC1) {
            const void *next = memchr(b, UBX_SYNC1, avail);
            drop(p, (next == NULL) ? avail : (size_t)((const uint8_t *)next - b));
            continue;
        }
        if (avail < 2u) {
            break;
        }
        if (b[1] != UBX_SYNC2) {
            drop(p, 1u);
            continue;
        }
        if (avail < 6u) {
            break;
        }
        size_t len = swort_le16u(&b[4]);
        if (len > UBX_MAX_PAYLOAD) {
            p->stats.length_errors++;
            drop(p, 1u);
            continue;
        }
        size_t total = len + UBX_OVERHEAD;
        if (avail < total) {
            break;
        }
        uint8_t ck_a;
        uint8_t ck_b;
        ubx_checksum(&b[2], len + 4u, &ck_a, &ck_b);
        if (ck_a != b[6u + len] || ck_b != b[7u + len]) {
            /* Drop only the sync byte: a genuine frame may start inside this one. */
            p->stats.checksum_errors++;
            drop(p, 1u);
            continue;
        }
        frame->cls = b[2];
        frame->id = b[3];
        frame->len = (uint16_t)len;
        frame->payload = &b[6];
        p->head += total;
        p->stats.frames++;
        return SWORT_OK;
    }
    return SWORT_E_NODATA;
}

size_t ubx_encode(uint8_t cls, uint8_t id, const uint8_t *payload, uint16_t len, uint8_t *out,
                  size_t cap)
{
    size_t total = (size_t)len + UBX_OVERHEAD;
    if (out == NULL || cap < total || (payload == NULL && len > 0u)) {
        return 0;
    }
    out[0] = UBX_SYNC1;
    out[1] = UBX_SYNC2;
    out[2] = cls;
    out[3] = id;
    out[4] = (uint8_t)(len & 0xFFu);
    out[5] = (uint8_t)(len >> 8);
    if (len > 0u) {
        memcpy(&out[6], payload, len);
    }
    ubx_checksum(&out[2], (size_t)len + 4u, &out[6u + len], &out[7u + len]);
    return total;
}

static swort_status_t check(const ubx_frame_t *f, uint8_t cls, uint8_t id, const void *out)
{
    if (f == NULL || out == NULL || (f->payload == NULL && f->len > 0u)) {
        return SWORT_E_ARG;
    }
    if (f->cls != cls || f->id != id) {
        return SWORT_E_ARG;
    }
    return SWORT_OK;
}

swort_status_t ubx_decode_nav_pvt(const ubx_frame_t *f, ubx_nav_pvt_t *out)
{
    swort_status_t st = check(f, UBX_CLASS_NAV, UBX_ID_NAV_PVT, out);
    if (st != SWORT_OK) {
        return st;
    }
    if (f->len != UBX_NAV_PVT_LEN) {
        return SWORT_E_INVALID;
    }
    const uint8_t *p = f->payload;
    out->itow_ms = swort_le32u(&p[0]);
    out->year = swort_le16u(&p[4]);
    out->month = p[6];
    out->day = p[7];
    out->hour = p[8];
    out->min = p[9];
    out->sec = p[10];
    out->valid = p[11];
    out->t_acc_ns = swort_le32u(&p[12]);
    out->nano_ns = swort_le32s(&p[16]);
    out->fix_type = p[20];
    out->flags = p[21];
    out->flags2 = p[22];
    out->num_sv = p[23];
    out->lon_1e7deg = swort_le32s(&p[24]);
    out->lat_1e7deg = swort_le32s(&p[28]);
    out->height_mm = swort_le32s(&p[32]);
    out->hmsl_mm = swort_le32s(&p[36]);
    out->h_acc_mm = swort_le32u(&p[40]);
    out->v_acc_mm = swort_le32u(&p[44]);
    out->vel_n_mm_s = swort_le32s(&p[48]);
    out->vel_e_mm_s = swort_le32s(&p[52]);
    out->vel_d_mm_s = swort_le32s(&p[56]);
    out->g_speed_mm_s = swort_le32s(&p[60]);
    out->head_mot_1e5deg = swort_le32s(&p[64]);
    out->s_acc_mm_s = swort_le32u(&p[68]);
    out->head_acc_1e5deg = swort_le32u(&p[72]);
    out->p_dop_0p01 = swort_le16u(&p[76]);
    out->flags3 = swort_le16u(&p[78]);
    /* p[80..83] reserved */
    out->head_veh_1e5deg = swort_le32s(&p[84]);
    out->mag_dec_1e2deg = swort_le16s(&p[88]);
    out->mag_acc_1e2deg = swort_le16u(&p[90]);
    return SWORT_OK;
}

swort_status_t ubx_decode_nav_status(const ubx_frame_t *f, ubx_nav_status_t *out)
{
    swort_status_t st = check(f, UBX_CLASS_NAV, UBX_ID_NAV_STATUS, out);
    if (st != SWORT_OK) {
        return st;
    }
    if (f->len != UBX_NAV_STATUS_LEN) {
        return SWORT_E_INVALID;
    }
    const uint8_t *p = f->payload;
    out->itow_ms = swort_le32u(&p[0]);
    out->gps_fix = p[4];
    out->flags = p[5];
    out->fix_stat = p[6];
    out->flags2 = p[7];
    out->ttff_ms = swort_le32u(&p[8]);
    out->msss_ms = swort_le32u(&p[12]);
    out->spoof_state = (ubx_spoof_state_t)((p[7] >> 3) & 0x03u);
    return SWORT_OK;
}

swort_status_t ubx_decode_mon_rf(const ubx_frame_t *f, ubx_mon_rf_t *out)
{
    swort_status_t st = check(f, UBX_CLASS_MON, UBX_ID_MON_RF, out);
    if (st != SWORT_OK) {
        return st;
    }
    if (f->len < UBX_MON_RF_HEADER_LEN) {
        return SWORT_E_INVALID;
    }
    const uint8_t *p = f->payload;
    size_t n = p[1];
    if ((size_t)f->len != UBX_MON_RF_HEADER_LEN + n * UBX_MON_RF_BLOCK_LEN) {
        return SWORT_E_INVALID;
    }
    if (n > UBX_MON_RF_MAX_BLOCKS) {
        return SWORT_E_NOSPACE;
    }
    memset(out, 0, sizeof(*out));
    out->version = p[0];
    out->n_blocks = (uint8_t)n;
    for (size_t i = 0; i < n; i++) {
        const uint8_t *b = &p[UBX_MON_RF_HEADER_LEN + i * UBX_MON_RF_BLOCK_LEN];
        ubx_mon_rf_block_t *o = &out->blocks[i];
        o->block_id = b[0];
        o->jamming_state = (ubx_jam_state_t)(b[1] & 0x03u);
        o->ant_status = b[2];
        o->ant_power = b[3];
        o->post_status = swort_le32u(&b[4]);
        /* b[8..11] reserved */
        o->noise_per_ms = swort_le16u(&b[12]);
        o->agc_cnt = swort_le16u(&b[14]);
        o->jam_ind = b[16];
        o->ofs_i = swort_u8_to_s8(b[17]);
        o->mag_i = b[18];
        o->ofs_q = swort_u8_to_s8(b[19]);
        o->mag_q = b[20];
        /* b[21..23] reserved */
    }
    return SWORT_OK;
}

swort_status_t ubx_decode_ack(const ubx_frame_t *f, ubx_ack_t *out)
{
    if (f == NULL || out == NULL || f->cls != UBX_CLASS_ACK ||
        (f->id != UBX_ID_ACK_ACK && f->id != UBX_ID_ACK_NAK) ||
        (f->payload == NULL && f->len > 0u)) {
        return SWORT_E_ARG;
    }
    if (f->len != 2u) {
        return SWORT_E_INVALID;
    }
    out->acknowledged = f->id == UBX_ID_ACK_ACK;
    out->cls = f->payload[0];
    out->id = f->payload[1];
    return SWORT_OK;
}
