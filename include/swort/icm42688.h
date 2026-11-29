/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * TDK InvenSense ICM-42688-P 6-axis IMU.
 *
 * Supports register-mode sampling and FIFO streaming (packet 3: accel, gyro,
 * temperature, timestamp; 16 bytes). Interface-agnostic: SPI or I2C through
 * swort_regbus_t. Register addresses, bit fields and conversions are
 * documented, with datasheet section references, in docs/devices/ICM-42688-P.md.
 *
 * Not implemented in this version: self-test, APEX motion features, 20-bit
 * high-resolution FIFO packets (they are recognised and skipped), user bank
 * 1-4 filter tuning, and interrupt pin configuration.
 */
#ifndef SWORT_ICM42688_H
#define SWORT_ICM42688_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "swort/regbus.h"
#include "swort/status.h"

#ifdef __cplusplus
extern "C" {
#endif

#define ICM42688_WHO_AM_I_VALUE 0x47u

/* FIFO packet 3 size in bytes. A FIFO drain buffer should be a multiple of this. */
#define ICM42688_FIFO_PACKET3_SIZE 16u
/* Hardware FIFO depth in bytes. */
#define ICM42688_FIFO_SIZE 2048u

/* ACCEL_CONFIG0[7:5]. Values are the register encoding. */
typedef enum {
    ICM42688_ACCEL_FS_16G = 0,
    ICM42688_ACCEL_FS_8G = 1,
    ICM42688_ACCEL_FS_4G = 2,
    ICM42688_ACCEL_FS_2G = 3
} icm42688_accel_fs_t;

/* GYRO_CONFIG0[7:5]. Values are the register encoding. */
typedef enum {
    ICM42688_GYRO_FS_2000DPS = 0,
    ICM42688_GYRO_FS_1000DPS = 1,
    ICM42688_GYRO_FS_500DPS = 2,
    ICM42688_GYRO_FS_250DPS = 3,
    ICM42688_GYRO_FS_125DPS = 4,
    ICM42688_GYRO_FS_62_5DPS = 5,
    ICM42688_GYRO_FS_31_25DPS = 6,
    ICM42688_GYRO_FS_15_625DPS = 7
} icm42688_gyro_fs_t;

/*
 * GYRO_CONFIG0[3:0] and ACCEL_CONFIG0[3:0]. Only rates valid for both sensors
 * in low-noise mode are offered; the accelerometer's low-power-only rates
 * (6.25 Hz and below) are deliberately absent.
 */
typedef enum {
    ICM42688_ODR_32KHZ = 1,
    ICM42688_ODR_16KHZ = 2,
    ICM42688_ODR_8KHZ = 3,
    ICM42688_ODR_4KHZ = 4,
    ICM42688_ODR_2KHZ = 5,
    ICM42688_ODR_1KHZ = 6,
    ICM42688_ODR_200HZ = 7,
    ICM42688_ODR_100HZ = 8,
    ICM42688_ODR_50HZ = 9,
    ICM42688_ODR_25HZ = 10,
    ICM42688_ODR_12_5HZ = 11,
    ICM42688_ODR_500HZ = 15
} icm42688_odr_t;

typedef struct {
    icm42688_accel_fs_t accel_fs;
    icm42688_gyro_fs_t gyro_fs;
    icm42688_odr_t accel_odr;
    icm42688_odr_t gyro_odr;
    /* Stream accel+gyro+temp+timestamp packets into the FIFO. */
    bool fifo_enable;
} icm42688_config_t;

/* A conservative default: +/-16 g, +/-2000 dps, 1 kHz both, FIFO on. */
icm42688_config_t icm42688_default_config(void);

typedef struct {
    int16_t raw_accel[3];
    int16_t raw_gyro[3];
    int16_t raw_temp;
    float accel_mps2[3]; /* body-frame specific force, m/s^2 */
    float gyro_rads[3];  /* body-frame angular rate, rad/s */
    float temp_c;
    /* False when the device reported the "no data" marker (-32768) on any
     * axis of that sensor. The SI fields of an invalid sensor are zero. */
    bool accel_valid;
    bool gyro_valid;
    /* False when the temperature field holds the no-data marker (-32768 in
     * the data registers, -128 in a FIFO packet). temp_c is zero then. */
    bool temp_valid;
} icm42688_sample_t;

typedef struct {
    icm42688_sample_t sample;
    uint8_t header;
    /* Raw 16-bit FIFO timestamp. Its units depend on TMST_CONFIG, which this
     * driver leaves at reset value; it is passed through, not interpreted. */
    uint16_t timestamp;
    bool has_timestamp;
} icm42688_fifo_record_t;

typedef struct {
    swort_regbus_t bus;
    icm42688_config_t config;
    float accel_mps2_per_lsb;
    float gyro_rads_per_lsb;
    bool initialised;
} icm42688_t;

/*
 * Reset, identify and configure the device. Blocks for about 1.2 ms in
 * bus->delay_us. On any failure the handle is left uninitialised.
 */
swort_status_t icm42688_init(icm42688_t *dev, const swort_regbus_t *bus,
                             const icm42688_config_t *config);

/*
 * Read the latest sample from the data registers (one 14-byte burst).
 * Returns SWORT_E_INVALID, with `out` filled, if the accelerometer or the
 * gyroscope reported its no-data marker; check out->accel_valid and
 * out->gyro_valid. An invalid temperature alone does not fail the call.
 */
swort_status_t icm42688_read(icm42688_t *dev, icm42688_sample_t *out);

/*
 * Read FIFO_COUNT, then drain up to `cap` bytes, rounded down to whole
 * 16-byte packets, into `buf`. `*n_read` receives the byte count. Returns
 * SWORT_E_NODATA when the FIFO holds no complete packet.
 */
swort_status_t icm42688_fifo_drain(icm42688_t *dev, uint8_t *buf, size_t cap, size_t *n_read);

/*
 * Parse FIFO bytes into records. Pure function; does no I/O. Stops at the
 * first empty-FIFO header, at the end of the data, or when `max_records` is
 * reached. `*n_records` receives the count of records written. Returns
 * SWORT_E_INVALID if it meets a header it cannot size (the stream is
 * desynchronised; flush the FIFO), with the records parsed so far kept.
 */
swort_status_t icm42688_fifo_parse(const icm42688_t *dev, const uint8_t *buf, size_t len,
                                   icm42688_fifo_record_t *records, size_t max_records,
                                   size_t *n_records);

/* Discard everything in the hardware FIFO. */
swort_status_t icm42688_fifo_flush(icm42688_t *dev);

#ifdef __cplusplus
}
#endif

#endif /* SWORT_ICM42688_H */
