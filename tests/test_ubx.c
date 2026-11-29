/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include <string.h>

#include "swort/ubx.h"
#include "test.h"

static void le16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)(v >> 8);
}

static void le32(uint8_t *p, uint32_t v)
{
    for (unsigned i = 0; i < 4u; i++) {
        p[i] = (uint8_t)((v >> (8u * i)) & 0xFFu);
    }
}

/* Feed everything, draining frames into `out`. Returns the frame count. */
static size_t feed_all(ubx_parser_t *p, const uint8_t *data, size_t len, ubx_frame_t *out,
                       uint8_t (*payloads)[UBX_MAX_PAYLOAD], size_t max_frames)
{
    size_t n = 0;
    while (len > 0u) {
        size_t w = ubx_parser_write(p, data, len);
        data += w;
        len -= w;
        ubx_frame_t f;
        while (ubx_parser_next(p, &f) == SWORT_OK) {
            if (n < max_frames) {
                out[n] = f;
                /* Copy: the view is invalidated by the next write. */
                memcpy(payloads[n], f.payload, f.len);
                out[n].payload = payloads[n];
            }
            n++;
        }
    }
    return n;
}

static uint8_t payload_store[64][UBX_MAX_PAYLOAD];

/* Two frames whose bytes are reproduced throughout u-blox's own
 * documentation and application notes. */
static const uint8_t ACK_ACK_CFG_PRT[] = {0xB5, 0x62, 0x05, 0x01, 0x02, 0x00,
                                          0x06, 0x00, 0x0E, 0x37};
static const uint8_t POLL_NAV_PVT[] = {0xB5, 0x62, 0x01, 0x07, 0x00, 0x00, 0x08, 0x19};

static void test_known_frames_encode(void)
{
    uint8_t out[16];
    const uint8_t ack_payload[] = {0x06, 0x00};
    CHECK_EQ(ubx_encode(0x05, 0x01, ack_payload, 2, out, sizeof(out)), sizeof(ACK_ACK_CFG_PRT));
    CHECK(memcmp(out, ACK_ACK_CFG_PRT, sizeof(ACK_ACK_CFG_PRT)) == 0);
    CHECK_EQ(ubx_encode(0x01, 0x07, NULL, 0, out, sizeof(out)), sizeof(POLL_NAV_PVT));
    CHECK(memcmp(out, POLL_NAV_PVT, sizeof(POLL_NAV_PVT)) == 0);

    CHECK_EQ(ubx_encode(0x01, 0x07, NULL, 0, out, 7), 0);  /* no room */
    CHECK_EQ(ubx_encode(0x05, 0x01, NULL, 2, out, 16), 0); /* NULL payload, len 2 */
}

static void test_known_frames_parse_and_ack(void)
{
    ubx_parser_t p;
    ubx_parser_init(&p);
    ubx_frame_t frames[4];
    size_t n = feed_all(&p, ACK_ACK_CFG_PRT, sizeof(ACK_ACK_CFG_PRT), frames, payload_store, 4);
    CHECK_EQ(n, 1);
    ubx_ack_t ack;
    CHECK_EQ(ubx_decode_ack(&frames[0], &ack), SWORT_OK);
    CHECK(ack.acknowledged);
    CHECK_EQ(ack.cls, 0x06);
    CHECK_EQ(ack.id, 0x00);
    CHECK_EQ(p.stats.frames, 1);
    CHECK_EQ(p.stats.bytes_discarded, 0);

    ubx_nav_pvt_t pvt;
    CHECK_EQ(ubx_decode_nav_pvt(&frames[0], &pvt), SWORT_E_ARG); /* wrong message */
}

static size_t build_nav_pvt(uint8_t *out, size_t cap)
{
    uint8_t p[UBX_NAV_PVT_LEN];
    memset(p, 0, sizeof(p));
    le32(&p[0], 345600000u);           /* iTOW */
    le16(&p[4], 2026);                 /* year */
    p[6] = 11;
    p[7] = 29;
    p[8] = 14;
    p[9] = 30;
    p[10] = 59;
    p[11] = 0x07;                      /* valid date, time, fully resolved */
    le32(&p[12], 25u);                 /* tAcc ns */
    le32(&p[16], (uint32_t)-123456);   /* nano */
    p[20] = 3;                         /* 3D fix */
    p[21] = 0x01;                      /* gnssFixOK */
    p[22] = 0xE0;
    p[23] = 17;                        /* numSV */
    le32(&p[24], (uint32_t)-1227417000); /* lon -122.7417000 deg */
    le32(&p[28], 455891000u);          /* lat 45.5891000 deg */
    le32(&p[32], 31500u);              /* height mm */
    le32(&p[36], 53200u);              /* hMSL mm */
    le32(&p[40], 1200u);               /* hAcc */
    le32(&p[44], 1900u);               /* vAcc */
    le32(&p[48], 10500u);              /* velN */
    le32(&p[52], (uint32_t)-2300);     /* velE */
    le32(&p[56], (uint32_t)-150);      /* velD */
    le32(&p[60], 10749u);              /* gSpeed */
    le32(&p[64], 34764000u);           /* headMot 347.64 deg */
    le32(&p[68], 210u);                /* sAcc */
    le32(&p[72], 512000u);             /* headAcc */
    le16(&p[76], 132);                 /* pDOP 1.32 */
    le16(&p[78], 0x0000);              /* flags3 */
    memset(&p[80], 0xAA, 4);           /* reserved: must be ignored */
    le32(&p[84], (uint32_t)-500000);   /* headVeh */
    le16(&p[88], (uint16_t)-1530);     /* magDec -15.30 deg */
    le16(&p[90], 250);                 /* magAcc */
    return ubx_encode(UBX_CLASS_NAV, UBX_ID_NAV_PVT, p, UBX_NAV_PVT_LEN, out, cap);
}

static void test_nav_pvt_every_field(void)
{
    uint8_t frame[128];
    size_t len = build_nav_pvt(frame, sizeof(frame));
    CHECK_EQ(len, 100);

    ubx_parser_t p;
    ubx_parser_init(&p);
    ubx_frame_t f[2];
    CHECK_EQ(feed_all(&p, frame, len, f, payload_store, 2), 1);

    ubx_nav_pvt_t v;
    CHECK_EQ(ubx_decode_nav_pvt(&f[0], &v), SWORT_OK);
    CHECK_EQ(v.itow_ms, 345600000u);
    CHECK_EQ(v.year, 2026);
    CHECK_EQ(v.month, 11);
    CHECK_EQ(v.day, 29);
    CHECK_EQ(v.hour, 14);
    CHECK_EQ(v.min, 30);
    CHECK_EQ(v.sec, 59);
    CHECK_EQ(v.valid, 0x07);
    CHECK_EQ(v.t_acc_ns, 25);
    CHECK_EQ(v.nano_ns, -123456);
    CHECK_EQ(v.fix_type, UBX_FIX_3D);
    CHECK_EQ(v.flags, 0x01);
    CHECK_EQ(v.flags2, 0xE0);
    CHECK_EQ(v.num_sv, 17);
    CHECK_EQ(v.lon_1e7deg, -1227417000);
    CHECK_EQ(v.lat_1e7deg, 455891000);
    CHECK_EQ(v.height_mm, 31500);
    CHECK_EQ(v.hmsl_mm, 53200);
    CHECK_EQ(v.h_acc_mm, 1200);
    CHECK_EQ(v.v_acc_mm, 1900);
    CHECK_EQ(v.vel_n_mm_s, 10500);
    CHECK_EQ(v.vel_e_mm_s, -2300);
    CHECK_EQ(v.vel_d_mm_s, -150);
    CHECK_EQ(v.g_speed_mm_s, 10749);
    CHECK_EQ(v.head_mot_1e5deg, 34764000);
    CHECK_EQ(v.s_acc_mm_s, 210);
    CHECK_EQ(v.head_acc_1e5deg, 512000);
    CHECK_EQ(v.p_dop_0p01, 132);
    CHECK_EQ(v.flags3, 0);
    CHECK_EQ(v.head_veh_1e5deg, -500000);
    CHECK_EQ(v.mag_dec_1e2deg, -1530);
    CHECK_EQ(v.mag_acc_1e2deg, 250);
    CHECK(ubx_nav_pvt_fix_ok(&v));

    /* invalidLlh overrides gnssFixOK. */
    v.flags3 = 0x0001;
    CHECK(!ubx_nav_pvt_fix_ok(&v));

    /* Wrong length for NAV-PVT (the 84-byte pre-protocol-15 layout). */
    ubx_frame_t shorter = f[0];
    shorter.len = 84;
    CHECK_EQ(ubx_decode_nav_pvt(&shorter, &v), SWORT_E_INVALID);
}

static void test_nav_status_spoof_state(void)
{
    static const ubx_spoof_state_t expect[] = {UBX_SPOOF_UNKNOWN, UBX_SPOOF_NONE,
                                               UBX_SPOOF_INDICATED, UBX_SPOOF_MULTIPLE};
    for (unsigned s = 0; s < 4u; s++) {
        uint8_t pl[UBX_NAV_STATUS_LEN];
        memset(pl, 0, sizeof(pl));
        le32(&pl[0], 1000u);
        pl[4] = 3;
        pl[5] = 0x0D;
        /* psmState and carrSoln set too, so the spoofDetState mask is exercised. */
        pl[7] = (uint8_t)(0xC2u | (s << 3));
        le32(&pl[8], 28500u);
        le32(&pl[12], 912345u);
        uint8_t frame[32];
        size_t n = ubx_encode(UBX_CLASS_NAV, UBX_ID_NAV_STATUS, pl, sizeof(pl), frame,
                              sizeof(frame));
        ubx_parser_t p;
        ubx_parser_init(&p);
        ubx_frame_t f[1];
        CHECK_EQ(feed_all(&p, frame, n, f, payload_store, 1), 1);
        ubx_nav_status_t st;
        CHECK_EQ(ubx_decode_nav_status(&f[0], &st), SWORT_OK);
        CHECK_EQ(st.spoof_state, expect[s]);
        CHECK_EQ(st.gps_fix, 3);
        CHECK_EQ(st.flags, 0x0D);
        CHECK_EQ(st.ttff_ms, 28500u);
        CHECK_EQ(st.msss_ms, 912345u);
    }
}

static size_t build_mon_rf(uint8_t *out, size_t cap, uint8_t n_blocks, uint16_t len_override)
{
    uint8_t pl[4 + 24 * 6];
    memset(pl, 0, sizeof(pl));
    pl[0] = 0;
    pl[1] = n_blocks;
    for (uint8_t i = 0; i < n_blocks; i++) {
        uint8_t *b = &pl[4 + 24 * i];
        b[0] = i;
        b[1] = (uint8_t)(0xFCu | (i == 0 ? 2u : 3u)); /* warning, critical; upper bits noise */
        b[2] = 2;                                     /* antenna ok */
        b[3] = 1;                                     /* antenna powered */
        le32(&b[4], 0x00000000u);
        memset(&b[8], 0x55, 4);                       /* reserved */
        le16(&b[12], (uint16_t)(81 + i));
        le16(&b[14], (uint16_t)(2600 + i));
        b[16] = (uint8_t)(40 + i * 100);
        b[17] = 0xFE;                                 /* ofsI = -2 */
        b[18] = 150;
        b[19] = 0x03;
        b[20] = 140;
    }
    uint16_t len = len_override ? len_override : (uint16_t)(4u + 24u * n_blocks);
    return ubx_encode(UBX_CLASS_MON, UBX_ID_MON_RF, pl, len, out, cap);
}

static void test_mon_rf(void)
{
    uint8_t frame[256];
    size_t n = build_mon_rf(frame, sizeof(frame), 2, 0);
    ubx_parser_t p;
    ubx_parser_init(&p);
    ubx_frame_t f[1];
    CHECK_EQ(feed_all(&p, frame, n, f, payload_store, 1), 1);
    ubx_mon_rf_t rf;
    CHECK_EQ(ubx_decode_mon_rf(&f[0], &rf), SWORT_OK);
    CHECK_EQ(rf.n_blocks, 2);
    CHECK_EQ(rf.blocks[0].jamming_state, UBX_JAM_WARNING);
    CHECK_EQ(rf.blocks[1].jamming_state, UBX_JAM_CRITICAL);
    CHECK_EQ(rf.blocks[1].block_id, 1);
    CHECK_EQ(rf.blocks[0].ant_status, 2);
    CHECK_EQ(rf.blocks[0].ant_power, 1);
    CHECK_EQ(rf.blocks[0].noise_per_ms, 81);
    CHECK_EQ(rf.blocks[1].agc_cnt, 2601);
    CHECK_EQ(rf.blocks[0].jam_ind, 40);
    CHECK_EQ(rf.blocks[1].jam_ind, 140);
    CHECK_EQ(rf.blocks[0].ofs_i, -2);
    CHECK_EQ(rf.blocks[0].mag_i, 150);
    CHECK_EQ(rf.blocks[0].ofs_q, 3);
    CHECK_EQ(rf.blocks[0].mag_q, 140);

    /* Length must agree with nBlocks. */
    n = build_mon_rf(frame, sizeof(frame), 2, 4 + 24 * 2 - 1);
    ubx_parser_init(&p);
    CHECK_EQ(feed_all(&p, frame, n, f, payload_store, 1), 1);
    CHECK_EQ(ubx_decode_mon_rf(&f[0], &rf), SWORT_E_INVALID);

    /* More blocks than the decoder holds: refused, never written out of bounds. */
    n = build_mon_rf(frame, sizeof(frame), 5, 0);
    ubx_parser_init(&p);
    CHECK_EQ(feed_all(&p, frame, n, f, payload_store, 1), 1);
    CHECK_EQ(ubx_decode_mon_rf(&f[0], &rf), SWORT_E_NOSPACE);
}

static void test_resync_garbage_and_false_syncs(void)
{
    uint8_t stream[128];
    size_t n = 0;
    static const uint8_t junk[] = {0x00, 0xFF, 0x62, 0xB5, 0x00, 0xB5, 0xB5};
    memcpy(&stream[n], junk, sizeof(junk));
    n += sizeof(junk);
    memcpy(&stream[n], POLL_NAV_PVT, sizeof(POLL_NAV_PVT));
    n += sizeof(POLL_NAV_PVT);
    /* A header announcing an impossible length. */
    static const uint8_t huge[] = {0xB5, 0x62, 0x01, 0x07, 0xFF, 0xFF};
    memcpy(&stream[n], huge, sizeof(huge));
    n += sizeof(huge);
    memcpy(&stream[n], ACK_ACK_CFG_PRT, sizeof(ACK_ACK_CFG_PRT));
    n += sizeof(ACK_ACK_CFG_PRT);

    ubx_parser_t p;
    ubx_parser_init(&p);
    ubx_frame_t f[4];
    CHECK_EQ(feed_all(&p, stream, n, f, payload_store, 4), 2);
    CHECK_EQ(f[0].cls, 0x01);
    CHECK_EQ(f[1].cls, 0x05);
    CHECK_EQ(p.stats.length_errors, 1);
    CHECK_EQ(p.stats.bytes_discarded, sizeof(junk) + sizeof(huge));
}

/* A false sync whose announced length swallows a genuine frame. The parser
 * must reject the false frame on checksum and still find the real one inside
 * it, rather than discarding everything up to the false frame's end. */
static void test_frame_inside_corrupted_frame(void)
{
    uint8_t stream[64];
    size_t n = 0;
    static const uint8_t false_hdr[] = {0xB5, 0x62, 0x01, 0x07, 0x0C, 0x00}; /* len 12 */
    memcpy(&stream[n], false_hdr, sizeof(false_hdr));
    n += sizeof(false_hdr);
    memcpy(&stream[n], ACK_ACK_CFG_PRT, sizeof(ACK_ACK_CFG_PRT));
    n += sizeof(ACK_ACK_CFG_PRT);
    stream[n++] = 0x11;
    stream[n++] = 0x22;
    stream[n++] = 0x33;
    stream[n++] = 0x44;

    ubx_parser_t p;
    ubx_parser_init(&p);
    ubx_frame_t f[2];
    CHECK_EQ(feed_all(&p, stream, n, f, payload_store, 2), 1);
    CHECK_EQ(f[0].cls, 0x05);
    CHECK_EQ(f[0].id, 0x01);
    CHECK_EQ(p.stats.checksum_errors, 1);
    CHECK_EQ(p.stats.bytes_discarded, sizeof(false_hdr) + 4u);
}

static void test_byte_at_a_time(void)
{
    uint8_t frame[128];
    size_t len = build_nav_pvt(frame, sizeof(frame));
    ubx_parser_t p;
    ubx_parser_init(&p);
    size_t frames = 0;
    for (size_t i = 0; i < len; i++) {
        CHECK_EQ(ubx_parser_write(&p, &frame[i], 1), 1);
        ubx_frame_t f;
        while (ubx_parser_next(&p, &f) == SWORT_OK) {
            CHECK_EQ(i, len - 1u); /* only completes on the last byte */
            frames++;
        }
    }
    CHECK_EQ(frames, 1);
}

static void test_buffer_full_backpressure(void)
{
    ubx_parser_t p;
    ubx_parser_init(&p);
    static uint8_t big[UBX_BUFFER_SIZE + 100];
    memset(big, 0x00, sizeof(big));
    /* Without draining, the parser accepts exactly its capacity. */
    CHECK_EQ(ubx_parser_write(&p, big, sizeof(big)), UBX_BUFFER_SIZE);
    CHECK_EQ(ubx_parser_write(&p, big, 10), 0);
    ubx_frame_t f;
    CHECK_EQ(ubx_parser_next(&p, &f), SWORT_E_NODATA);
    CHECK_EQ(p.stats.bytes_discarded, UBX_BUFFER_SIZE);
    CHECK_EQ(ubx_parser_write(&p, big, 10), 10);
}

/* xorshift32: deterministic, so a failure reproduces exactly. */
static uint32_t rng_state = 0x5EED5EEDu;
static uint32_t rnd(void)
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 17;
    rng_state ^= rng_state << 5;
    return rng_state;
}

/* Frames buried at random positions in noise that contains no sync byte are
 * all recovered, in order, whatever the write chunking. */
static void test_property_frames_in_noise(void)
{
    static uint8_t stream[20000];
    for (int trial = 0; trial < 50; trial++) {
        size_t n = 0;
        size_t embedded = 0;
        uint8_t ids[32];
        /* Headroom: up to 299 noise bytes plus a 71-byte frame per iteration. */
        while (n < sizeof(stream) - 400u && embedded < 32u) {
            size_t noise = rnd() % 300u;
            for (size_t i = 0; i < noise; i++) {
                uint8_t b = (uint8_t)rnd();
                stream[n++] = (b == UBX_SYNC1) ? 0x00 : b;
            }
            uint8_t pl[64];
            uint16_t plen = (uint16_t)(rnd() % sizeof(pl));
            for (uint16_t i = 0; i < plen; i++) {
                pl[i] = (uint8_t)rnd();
            }
            ids[embedded] = (uint8_t)embedded;
            n += ubx_encode(0x7F, ids[embedded], pl, plen, &stream[n], sizeof(stream) - n);
            embedded++;
        }

        ubx_parser_t p;
        ubx_parser_init(&p);
        size_t pos = 0;
        size_t found = 0;
        bool in_order = true;
        while (pos < n) {
            size_t chunk = 1u + rnd() % 700u;
            if (chunk > n - pos) {
                chunk = n - pos;
            }
            size_t w = ubx_parser_write(&p, &stream[pos], chunk);
            pos += w;
            ubx_frame_t f;
            while (ubx_parser_next(&p, &f) == SWORT_OK) {
                in_order = in_order && f.cls == 0x7F && found < embedded && f.id == ids[found];
                found++;
            }
        }
        CHECK_EQ(found, embedded);
        CHECK(in_order);
        CHECK_EQ(p.stats.checksum_errors, 0);
    }
}

/* With arbitrary noise (sync bytes included), the accounting invariant holds:
 * every byte is in a delivered frame, discarded, or still pending. */
static void test_property_byte_accounting(void)
{
    static uint8_t stream[50000];
    for (size_t i = 0; i < sizeof(stream); i++) {
        uint32_t r = rnd();
        /* Bias toward sync bytes so false headers are common. */
        stream[i] = (r % 7u == 0u) ? UBX_SYNC1 : (r % 11u == 0u) ? UBX_SYNC2 : (uint8_t)(r >> 8);
    }
    for (size_t at = 1000; at + 20u < sizeof(stream); at += 3000) {
        ubx_encode(0x01, 0x07, NULL, 0, &stream[at], 8);
    }
    ubx_parser_t p;
    ubx_parser_init(&p);
    size_t in_frames = 0;
    size_t pos = 0;
    while (pos < sizeof(stream)) {
        size_t w = ubx_parser_write(&p, &stream[pos], sizeof(stream) - pos);
        pos += w;
        ubx_frame_t f;
        while (ubx_parser_next(&p, &f) == SWORT_OK) {
            in_frames += (size_t)f.len + UBX_OVERHEAD;
        }
    }
    size_t pending = p.tail - p.head;
    CHECK_EQ(in_frames + p.stats.bytes_discarded + pending, sizeof(stream));
    CHECK(p.stats.frames >= 16u);
}

int main(void)
{
    RUN(test_known_frames_encode);
    RUN(test_known_frames_parse_and_ack);
    RUN(test_nav_pvt_every_field);
    RUN(test_nav_status_spoof_state);
    RUN(test_mon_rf);
    RUN(test_resync_garbage_and_false_syncs);
    RUN(test_frame_inside_corrupted_frame);
    RUN(test_byte_at_a_time);
    RUN(test_buffer_full_backpressure);
    RUN(test_property_frames_in_noise);
    RUN(test_property_byte_accounting);
    TEST_MAIN_END();
}
