/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * libFuzzer target for the UBX parser and every decoder.
 *
 * The first input byte picks the write chunk size, so the fuzzer explores
 * frame boundaries that fall across writes. Every frame is offered to every
 * decoder. Beyond the sanitizers, it asserts the byte-accounting invariant.
 */
#include <stdint.h>
#include <stdlib.h>

#include "swort/ubx.h"

static ubx_parser_t parser;

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
    if (size == 0u) {
        return 0;
    }
    size_t chunk = 1u + (size_t)data[0] * 7u;
    data++;
    size--;

    ubx_parser_init(&parser);
    size_t in_frames = 0;
    size_t pos = 0;
    while (pos < size) {
        size_t want = (chunk < size - pos) ? chunk : size - pos;
        pos += ubx_parser_write(&parser, &data[pos], want);
        ubx_frame_t f;
        while (ubx_parser_next(&parser, &f) == SWORT_OK) {
            in_frames += (size_t)f.len + UBX_OVERHEAD;
            ubx_nav_pvt_t pvt;
            ubx_nav_status_t st;
            ubx_mon_rf_t rf;
            ubx_ack_t ack;
            (void)ubx_decode_nav_pvt(&f, &pvt);
            (void)ubx_decode_nav_status(&f, &st);
            (void)ubx_decode_mon_rf(&f, &rf);
            (void)ubx_decode_ack(&f, &ack);
        }
    }
    if (in_frames + parser.stats.bytes_discarded + (parser.tail - parser.head) != size) {
        abort();
    }
    return 0;
}
