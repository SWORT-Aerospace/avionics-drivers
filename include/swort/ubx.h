/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * u-blox UBX binary protocol: a streaming frame parser, a frame encoder, and
 * decoders for the messages a navigation integrity monitor needs.
 *
 *   NAV-PVT     position, velocity, time, and the receiver's own accuracy estimates
 *   NAV-STATUS  fix status and the receiver's spoofing-detection state
 *   MON-RF      per-RF-block jamming state, jamming indicator, AGC and antenna status
 *   ACK-ACK / ACK-NAK  configuration handshakes
 *
 * The parser is transport-agnostic: feed it whatever bytes arrive from the
 * UART, a USB CDC endpoint, a log file or a fuzzer. It finds frames in
 * arbitrary garbage, recovers frames that begin inside a corrupted one, never
 * allocates, and counts every byte it throws away, because a receiver link's
 * error rate is itself an integrity signal.
 *
 * Message layouts and their sources are in docs/devices/UBX.md.
 */
#ifndef SWORT_UBX_H
#define SWORT_UBX_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "swort/status.h"

#ifdef __cplusplus
extern "C" {
#endif

#define UBX_SYNC1 0xB5u
#define UBX_SYNC2 0x62u
/* Sync (2) + class (1) + id (1) + length (2) + checksum (2). */
#define UBX_OVERHEAD 8u

/*
 * Largest payload the parser accepts. A header announcing more is treated as
 * corruption. 1024 covers every message decoded here with a wide margin and
 * RXM-RAWX with up to 31 measurements; raise it with -DUBX_MAX_PAYLOAD=n.
 */
#ifndef UBX_MAX_PAYLOAD
#define UBX_MAX_PAYLOAD 1024u
#endif
#define UBX_BUFFER_SIZE (UBX_MAX_PAYLOAD + UBX_OVERHEAD)

#define UBX_CLASS_NAV 0x01u
#define UBX_CLASS_ACK 0x05u
#define UBX_CLASS_MON 0x0Au
#define UBX_ID_NAV_STATUS 0x03u
#define UBX_ID_NAV_PVT 0x07u
#define UBX_ID_ACK_NAK 0x00u
#define UBX_ID_ACK_ACK 0x01u
#define UBX_ID_MON_RF 0x38u

#define UBX_NAV_PVT_LEN 92u
#define UBX_NAV_STATUS_LEN 16u
#define UBX_MON_RF_HEADER_LEN 4u
#define UBX_MON_RF_BLOCK_LEN 24u
#define UBX_MON_RF_MAX_BLOCKS 4u

/* A frame view. `payload` points into the parser's buffer and stays valid
 * until the next ubx_parser_write() or ubx_parser_init() on that parser. */
typedef struct {
    uint8_t cls;
    uint8_t id;
    uint16_t len;
    const uint8_t *payload;
} ubx_frame_t;

typedef struct {
    uint32_t frames;          /* valid frames delivered */
    uint32_t checksum_errors; /* complete frames whose checksum failed */
    uint32_t length_errors;   /* headers announcing a payload over UBX_MAX_PAYLOAD */
    uint32_t bytes_discarded; /* bytes that turned out not to belong to a valid frame */
} ubx_stats_t;

typedef struct {
    uint8_t buf[UBX_BUFFER_SIZE];
    size_t head;
    size_t tail;
    ubx_stats_t stats;
} ubx_parser_t;

void ubx_parser_init(ubx_parser_t *p);

/*
 * Append up to `len` bytes; returns how many were accepted. After
 * ubx_parser_next() has returned SWORT_E_NODATA, at least one byte is always
 * accepted, so this loop always terminates:
 *
 *   while (len > 0) {
 *       size_t n = ubx_parser_write(&p, data, len);
 *       data += n; len -= n;
 *       while (ubx_parser_next(&p, &frame) == SWORT_OK) { handle(&frame); }
 *   }
 */
size_t ubx_parser_write(ubx_parser_t *p, const uint8_t *data, size_t len);

/*
 * Extract the next valid frame. Returns SWORT_OK with `frame` filled, or
 * SWORT_E_NODATA when the buffered bytes hold no complete valid frame.
 * Worst-case work per call is bounded by the bytes buffered.
 */
swort_status_t ubx_parser_next(ubx_parser_t *p, ubx_frame_t *frame);

/* Link statistics since the last ubx_parser_init(). Never NULL for a valid parser. */
const ubx_stats_t *ubx_parser_stats(const ubx_parser_t *p);

/* Bytes buffered that do not yet form a complete frame. */
size_t ubx_parser_pending(const ubx_parser_t *p);

/* sizeof(ubx_parser_t) for this build, for foreign-function interfaces that
 * must allocate a parser without the C headers (it depends on UBX_MAX_PAYLOAD). */
size_t ubx_parser_sizeof(void);

/* The 8-bit Fletcher checksum UBX uses, over class, id, length and payload. */
void ubx_checksum(const uint8_t *data, size_t len, uint8_t *ck_a, uint8_t *ck_b);

/* Build a complete frame into `out`. Returns the frame length, or 0 if `cap`
 * is too small or `payload` is NULL with a non-zero length. A zero-length
 * payload is a poll request. */
size_t ubx_encode(uint8_t cls, uint8_t id, const uint8_t *payload, uint16_t len, uint8_t *out,
                  size_t cap);

/* NAV-PVT fixType. */
typedef enum {
    UBX_FIX_NONE = 0,
    UBX_FIX_DEAD_RECKONING = 1,
    UBX_FIX_2D = 2,
    UBX_FIX_3D = 3,
    UBX_FIX_GNSS_DR = 4,
    UBX_FIX_TIME_ONLY = 5
} ubx_fix_type_t;

/* NAV-PVT, fields in the receiver's own units (named in each suffix). */
typedef struct {
    uint32_t itow_ms;
    uint16_t year;
    uint8_t month, day, hour, min, sec;
    uint8_t valid; /* bit0 validDate, bit1 validTime, bit2 fullyResolved, bit3 validMag */
    uint32_t t_acc_ns;
    int32_t nano_ns;
    uint8_t fix_type; /* ubx_fix_type_t */
    uint8_t flags;    /* bit0 gnssFixOK, bit1 diffSoln, bits 7:6 carrSoln */
    uint8_t flags2;
    uint8_t num_sv;
    int32_t lon_1e7deg;
    int32_t lat_1e7deg;
    int32_t height_mm; /* above ellipsoid */
    int32_t hmsl_mm;   /* above mean sea level */
    uint32_t h_acc_mm;
    uint32_t v_acc_mm;
    int32_t vel_n_mm_s;
    int32_t vel_e_mm_s;
    int32_t vel_d_mm_s;
    int32_t g_speed_mm_s;
    int32_t head_mot_1e5deg;
    uint32_t s_acc_mm_s;
    uint32_t head_acc_1e5deg;
    uint16_t p_dop_0p01;
    uint16_t flags3; /* bit0 invalidLlh */
    int32_t head_veh_1e5deg;
    int16_t mag_dec_1e2deg;
    uint16_t mag_acc_1e2deg;
} ubx_nav_pvt_t;

/* NAV-STATUS spoofDetState (flags2 bits 4:3). */
typedef enum {
    UBX_SPOOF_UNKNOWN = 0,   /* unknown or deactivated */
    UBX_SPOOF_NONE = 1,      /* no spoofing indicated */
    UBX_SPOOF_INDICATED = 2, /* spoofing indicated */
    UBX_SPOOF_MULTIPLE = 3   /* multiple spoofing indications */
} ubx_spoof_state_t;

typedef struct {
    uint32_t itow_ms;
    uint8_t gps_fix;
    uint8_t flags;    /* bit0 gpsFixOk */
    uint8_t fix_stat;
    uint8_t flags2;   /* bits 1:0 psmState, bits 4:3 spoofDetState, bits 7:6 carrSoln */
    uint32_t ttff_ms;
    uint32_t msss_ms; /* milliseconds since startup or reset */
    ubx_spoof_state_t spoof_state;
} ubx_nav_status_t;

/* MON-RF jammingState (flags bits 1:0). */
typedef enum {
    UBX_JAM_UNKNOWN = 0,
    UBX_JAM_OK = 1,
    UBX_JAM_WARNING = 2,
    UBX_JAM_CRITICAL = 3
} ubx_jam_state_t;

typedef struct {
    uint8_t block_id;
    ubx_jam_state_t jamming_state;
    uint8_t ant_status; /* 0 init, 1 don't know, 2 ok, 3 short, 4 open */
    uint8_t ant_power;  /* 0 off, 1 on, 2 don't know */
    uint32_t post_status;
    uint16_t noise_per_ms;
    uint16_t agc_cnt;   /* 0..8191 */
    uint8_t jam_ind;    /* CW jamming indicator: 0 none, 255 strong */
    int8_t ofs_i;
    uint8_t mag_i;
    int8_t ofs_q;
    uint8_t mag_q;
} ubx_mon_rf_block_t;

typedef struct {
    uint8_t version;
    uint8_t n_blocks;
    ubx_mon_rf_block_t blocks[UBX_MON_RF_MAX_BLOCKS];
} ubx_mon_rf_t;

typedef struct {
    bool acknowledged; /* true for ACK-ACK, false for ACK-NAK */
    uint8_t cls;       /* class of the acknowledged message */
    uint8_t id;        /* id of the acknowledged message */
} ubx_ack_t;

/*
 * Decoders. Each returns SWORT_E_ARG if the frame is a different message and
 * SWORT_E_INVALID if the length is wrong for it, so a caller can offer every
 * frame to every decoder.
 */
swort_status_t ubx_decode_nav_pvt(const ubx_frame_t *frame, ubx_nav_pvt_t *out);
swort_status_t ubx_decode_nav_status(const ubx_frame_t *frame, ubx_nav_status_t *out);
/* Also SWORT_E_NOSPACE if the receiver reports more than UBX_MON_RF_MAX_BLOCKS blocks. */
swort_status_t ubx_decode_mon_rf(const ubx_frame_t *frame, ubx_mon_rf_t *out);
swort_status_t ubx_decode_ack(const ubx_frame_t *frame, ubx_ack_t *out);

static inline bool ubx_nav_pvt_fix_ok(const ubx_nav_pvt_t *pvt)
{
    return (pvt->flags & 0x01u) != 0u && (pvt->flags3 & 0x0001u) == 0u;
}

#ifdef __cplusplus
}
#endif

#endif /* SWORT_UBX_H */
