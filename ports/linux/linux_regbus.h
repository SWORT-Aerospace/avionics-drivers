/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * swort_regbus_t for Linux userspace: spidev and i2c-dev.
 *
 * Lets the drivers run on a Linux companion computer (for example the
 * Raspberry Pi 5 the CSIA trust layer deploys to) with sensors wired straight
 * to its SPI or I2C pins. No allocation: each handle carries its own transfer
 * buffer.
 *
 * Compiled in CI; NOT yet exercised against a physical bus. See
 * docs/VERIFICATION.md.
 */
#ifndef SWORT_LINUX_REGBUS_H
#define SWORT_LINUX_REGBUS_H

#include <stdint.h>

#include "swort/regbus.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Largest single transfer: a full ICM-42688-P FIFO drain plus the address byte. */
#define SWORT_LINUX_XFER_MAX 2049u

typedef struct {
    int fd;
    uint32_t speed_hz;
    uint8_t xfer[2][SWORT_LINUX_XFER_MAX];
} swort_linux_spi_t;

typedef struct {
    int fd;
    uint16_t addr;
    uint8_t xfer[SWORT_LINUX_XFER_MAX];
} swort_linux_i2c_t;

/* Open /dev/spidevB.C in SPI mode 0..3 at `speed_hz`, 8 bits per word. */
swort_status_t swort_linux_spi_open(swort_linux_spi_t *spi, const char *path, uint8_t mode,
                                    uint32_t speed_hz);
swort_regbus_t swort_linux_spi_bus(swort_linux_spi_t *spi);
void swort_linux_spi_close(swort_linux_spi_t *spi);

/* Open /dev/i2c-N and address the 7-bit device `addr`. */
swort_status_t swort_linux_i2c_open(swort_linux_i2c_t *i2c, const char *path, uint8_t addr);
swort_regbus_t swort_linux_i2c_bus(swort_linux_i2c_t *i2c);
void swort_linux_i2c_close(swort_linux_i2c_t *i2c);

#ifdef __cplusplus
}
#endif

#endif /* SWORT_LINUX_REGBUS_H */
