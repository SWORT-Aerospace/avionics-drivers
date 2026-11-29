/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * ubxdump: decode a raw UBX capture into JSON Lines.
 *
 *   ubxdump capture.ubx > capture.jsonl
 *   cat /dev/ttyACM0 | ubxdump
 *
 * Reads a file (or stdin) of raw receiver bytes, such as a u-center log or a
 * serial capture, and prints one JSON object per frame. NAV-PVT, NAV-STATUS,
 * MON-RF and ACK frames are decoded; every other valid frame is listed by
 * class, id and length. The last line carries the parser's link statistics,
 * which is where a noisy UART or a desynchronised capture shows up.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "swort/ubx.h"

static const char *spoof_name(ubx_spoof_state_t s)
{
    switch (s) {
    case UBX_SPOOF_NONE:
        return "none";
    case UBX_SPOOF_INDICATED:
        return "indicated";
    case UBX_SPOOF_MULTIPLE:
        return "multiple";
    case UBX_SPOOF_UNKNOWN:
    default:
        return "unknown";
    }
}

static const char *jam_name(ubx_jam_state_t s)
{
    switch (s) {
    case UBX_JAM_OK:
        return "ok";
    case UBX_JAM_WARNING:
        return "warning";
    case UBX_JAM_CRITICAL:
        return "critical";
    case UBX_JAM_UNKNOWN:
    default:
        return "unknown";
    }
}

static void print_generic(const ubx_frame_t *f, swort_status_t decode_status)
{
    printf("{\"msg\":\"UBX\",\"cls\":%u,\"id\":%u,\"len\":%u", (unsigned)f->cls, (unsigned)f->id,
           (unsigned)f->len);
    if (decode_status != SWORT_OK) {
        printf(",\"error\":\"%s\"", swort_status_str(decode_status));
    }
    printf("}\n");
}

static void print_frame(const ubx_frame_t *f)
{
    if (f->cls == UBX_CLASS_NAV && f->id == UBX_ID_NAV_PVT) {
        ubx_nav_pvt_t v;
        swort_status_t st = ubx_decode_nav_pvt(f, &v);
        if (st != SWORT_OK) {
            print_generic(f, st);
            return;
        }
        printf("{\"msg\":\"NAV-PVT\",\"itow_ms\":%u,\"fix_type\":%u,\"fix_ok\":%s,\"num_sv\":%u,"
               "\"lat_deg\":%.7f,\"lon_deg\":%.7f,\"hmsl_m\":%.3f,\"h_acc_m\":%.3f,"
               "\"v_acc_m\":%.3f,\"vel_n_m_s\":%.3f,\"vel_e_m_s\":%.3f,\"vel_d_m_s\":%.3f,"
               "\"p_dop\":%.2f}\n",
               (unsigned)v.itow_ms, (unsigned)v.fix_type, ubx_nav_pvt_fix_ok(&v) ? "true" : "false",
               (unsigned)v.num_sv, (double)v.lat_1e7deg * 1e-7, (double)v.lon_1e7deg * 1e-7,
               (double)v.hmsl_mm * 1e-3, (double)v.h_acc_mm * 1e-3, (double)v.v_acc_mm * 1e-3,
               (double)v.vel_n_mm_s * 1e-3, (double)v.vel_e_mm_s * 1e-3,
               (double)v.vel_d_mm_s * 1e-3, (double)v.p_dop_0p01 * 0.01);
        return;
    }
    if (f->cls == UBX_CLASS_NAV && f->id == UBX_ID_NAV_STATUS) {
        ubx_nav_status_t v;
        swort_status_t st = ubx_decode_nav_status(f, &v);
        if (st != SWORT_OK) {
            print_generic(f, st);
            return;
        }
        printf("{\"msg\":\"NAV-STATUS\",\"itow_ms\":%u,\"gps_fix\":%u,\"fix_ok\":%s,"
               "\"spoof_state\":\"%s\"}\n",
               (unsigned)v.itow_ms, (unsigned)v.gps_fix, (v.flags & 0x01u) ? "true" : "false",
               spoof_name(v.spoof_state));
        return;
    }
    if (f->cls == UBX_CLASS_MON && f->id == UBX_ID_MON_RF) {
        ubx_mon_rf_t v;
        swort_status_t st = ubx_decode_mon_rf(f, &v);
        if (st != SWORT_OK) {
            print_generic(f, st);
            return;
        }
        printf("{\"msg\":\"MON-RF\",\"blocks\":[");
        for (unsigned i = 0; i < v.n_blocks; i++) {
            const ubx_mon_rf_block_t *b = &v.blocks[i];
            printf("%s{\"block_id\":%u,\"jamming_state\":\"%s\",\"jam_ind\":%u,\"agc_cnt\":%u,"
                   "\"noise_per_ms\":%u,\"ant_status\":%u}",
                   i ? "," : "", (unsigned)b->block_id, jam_name(b->jamming_state),
                   (unsigned)b->jam_ind, (unsigned)b->agc_cnt, (unsigned)b->noise_per_ms,
                   (unsigned)b->ant_status);
        }
        printf("]}\n");
        return;
    }
    if (f->cls == UBX_CLASS_ACK) {
        ubx_ack_t a;
        swort_status_t st = ubx_decode_ack(f, &a);
        if (st != SWORT_OK) {
            print_generic(f, st);
            return;
        }
        printf("{\"msg\":\"%s\",\"cls\":%u,\"id\":%u}\n", a.acknowledged ? "ACK-ACK" : "ACK-NAK",
               (unsigned)a.cls, (unsigned)a.id);
        return;
    }
    print_generic(f, SWORT_OK);
}

int main(int argc, char **argv)
{
    if (argc > 2 || (argc == 2 && (strcmp(argv[1], "-h") == 0 || strcmp(argv[1], "--help") == 0))) {
        fprintf(stderr, "usage: %s [capture.ubx]   (reads stdin when no file is given)\n", argv[0]);
        return argc > 2 ? 2 : 0;
    }
    FILE *in = stdin;
    if (argc == 2) {
        in = fopen(argv[1], "rb");
        if (in == NULL) {
            fprintf(stderr, "ubxdump: %s: %s\n", argv[1], strerror(errno));
            return 1;
        }
    }

    static ubx_parser_t parser;
    ubx_parser_init(&parser);
    uint8_t chunk[4096];
    size_t got;
    while ((got = fread(chunk, 1, sizeof(chunk), in)) > 0u) {
        const uint8_t *p = chunk;
        while (got > 0u) {
            size_t w = ubx_parser_write(&parser, p, got);
            p += w;
            got -= w;
            ubx_frame_t f;
            while (ubx_parser_next(&parser, &f) == SWORT_OK) {
                print_frame(&f);
            }
        }
    }
    int read_error = ferror(in);
    if (in != stdin) {
        fclose(in);
    }
    const ubx_stats_t *s = ubx_parser_stats(&parser);
    printf("{\"msg\":\"stats\",\"frames\":%u,\"checksum_errors\":%u,\"length_errors\":%u,"
           "\"bytes_discarded\":%u,\"bytes_pending\":%u}\n",
           (unsigned)s->frames, (unsigned)s->checksum_errors, (unsigned)s->length_errors,
           (unsigned)s->bytes_discarded, (unsigned)ubx_parser_pending(&parser));
    if (read_error) {
        fprintf(stderr, "ubxdump: read error\n");
        return 1;
    }
    return 0;
}
