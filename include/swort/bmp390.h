/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * Bosch Sensortec BMP390 barometric pressure sensor (also accepts the
 * register-compatible BMP388).
 *
 * Normal mode, pressure and temperature both enabled, with floating-point
 * compensation as given in the datasheet. SPI or I2C through swort_regbus_t;
 * the BMP3 SPI dummy byte is handled here, so the port does not need to know
 * about it. Register details and datasheet references are in
 * docs/devices/BMP390.md.
 *
 * Not implemented in this version: the hardware FIFO, interrupts, forced
 * mode and the integer compensation variant.
 */
#ifndef SWORT_BMP390_H
#define SWORT_BMP390_H

#include <stdbool.h>
#include <stdint.h>

#include "swort/regbus.h"
#include "swort/status.h"

#ifdef __cplusplus
extern "C" {
#endif

#define BMP390_CHIP_ID 0x60u
#define BMP388_CHIP_ID 0x50u
#define BMP390_CALIB_LEN 21u

/* Rated operating range used for the plausibility check on every sample. */
#define BMP390_PRESSURE_MIN_PA 30000.0
#define BMP390_PRESSURE_MAX_PA 125000.0
#define BMP390_TEMPERATURE_MIN_C (-40.0)
#define BMP390_TEMPERATURE_MAX_C 85.0

typedef enum { BMP390_IF_I2C = 0, BMP390_IF_SPI = 1 } bmp390_interface_t;

/* OSR register encoding: oversampling x1 ... x32. */
typedef enum {
    BMP390_OSR_X1 = 0,
    BMP390_OSR_X2 = 1,
    BMP390_OSR_X4 = 2,
    BMP390_OSR_X8 = 3,
    BMP390_OSR_X16 = 4,
    BMP390_OSR_X32 = 5
} bmp390_osr_t;

/* CONFIG.iir_filter encoding: filter coefficient 0, 1, 3, 7, 15, 31, 63, 127. */
typedef enum {
    BMP390_IIR_BYPASS = 0,
    BMP390_IIR_COEF_1 = 1,
    BMP390_IIR_COEF_3 = 2,
    BMP390_IIR_COEF_7 = 3,
    BMP390_IIR_COEF_15 = 4,
    BMP390_IIR_COEF_31 = 5,
    BMP390_IIR_COEF_63 = 6,
    BMP390_IIR_COEF_127 = 7
} bmp390_iir_t;

/*
 * ODR register encoding: odr_sel n gives 200 / 2^n Hz, n = 0 (200 Hz) to
 * 17 (about 0.0015 Hz). The device rejects a rate too fast for the chosen
 * oversampling; init reports that as SWORT_E_DEVICE.
 */
typedef uint8_t bmp390_odr_sel_t;
#define BMP390_ODR_200HZ ((bmp390_odr_sel_t)0u)
#define BMP390_ODR_100HZ ((bmp390_odr_sel_t)1u)
#define BMP390_ODR_50HZ ((bmp390_odr_sel_t)2u)
#define BMP390_ODR_25HZ ((bmp390_odr_sel_t)3u)
#define BMP390_ODR_SEL_MAX ((bmp390_odr_sel_t)17u)

typedef struct {
    bmp390_interface_t interface;
    bmp390_osr_t osr_pressure;
    bmp390_osr_t osr_temperature;
    bmp390_odr_sel_t odr_sel;
    bmp390_iir_t iir;
} bmp390_config_t;

/* x8 pressure, x1 temperature, 50 Hz, IIR coefficient 3 (I2C). */
bmp390_config_t bmp390_default_config(void);

/* Calibration coefficients, already scaled to floating point. */
typedef struct {
    double par_t1, par_t2, par_t3;
    double par_p1, par_p2, par_p3, par_p4, par_p5, par_p6;
    double par_p7, par_p8, par_p9, par_p10, par_p11;
} bmp390_calib_t;

typedef struct {
    uint32_t raw_pressure;
    uint32_t raw_temperature;
    double pressure_pa;
    double temperature_c;
    /* False when the device marked the measurement skipped (0x800000) or the
     * compensated result is outside the rated range. */
    bool valid;
} bmp390_sample_t;

typedef struct {
    swort_regbus_t bus;
    bmp390_config_t config;
    bmp390_calib_t calib;
    uint8_t chip_id;
    bool initialised;
} bmp390_t;

/* Soft-reset, identify, load calibration, configure and start normal mode.
 * Blocks for about 2 ms in bus->delay_us. */
swort_status_t bmp390_init(bmp390_t *dev, const swort_regbus_t *bus,
                           const bmp390_config_t *config);

/* Read and compensate the latest measurement. Returns SWORT_E_INVALID with
 * `out` filled and out->valid false if the sample fails the checks above. */
swort_status_t bmp390_read(bmp390_t *dev, bmp390_sample_t *out);

/* True in *ready when both pressure and temperature data-ready flags are set. */
swort_status_t bmp390_data_ready(const bmp390_t *dev, bool *ready);

/*
 * Pure functions, exposed so raw logs can be re-compensated offline and so
 * the arithmetic can be tested without a device.
 */
swort_status_t bmp390_parse_calib(const uint8_t nvm[BMP390_CALIB_LEN], bmp390_calib_t *out);
void bmp390_compensate(const bmp390_calib_t *calib, uint32_t raw_pressure,
                       uint32_t raw_temperature, double *pressure_pa, double *temperature_c);

#ifdef __cplusplus
}
#endif

#endif /* SWORT_BMP390_H */
