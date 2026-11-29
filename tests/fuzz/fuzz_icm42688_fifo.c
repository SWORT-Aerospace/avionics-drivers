/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * libFuzzer target for the ICM-42688-P FIFO parser: arbitrary bytes, as a
 * corrupted SPI transfer would deliver them, must never read or write out of
 * bounds and must never report more records than fit.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "swort/icm42688.h"

#define MAX_RECORDS (ICM42688_FIFO_SIZE / 8u)

static icm42688_fifo_record_t records[MAX_RECORDS];

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
    icm42688_t dev;
    memset(&dev, 0, sizeof(dev));
    dev.initialised = true;
    dev.config = icm42688_default_config();
    dev.accel_mps2_per_lsb = 16.0f * 9.80665f / 32768.0f;
    dev.gyro_rads_per_lsb = 2000.0f * 0.017453292519943295f / 32768.0f;

    size_t cap = (size > 0u) ? (size_t)data[0] % (MAX_RECORDS + 1u) : 0u;
    size_t n = 0;
    swort_status_t st = icm42688_fifo_parse(&dev, data, size, records, cap, &n);
    if (n > cap || (st != SWORT_OK && st != SWORT_E_INVALID)) {
        abort();
    }
    return 0;
}
