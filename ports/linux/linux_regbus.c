/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include "linux_regbus.h"

#include <errno.h>
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <linux/spi/spidev.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#define SPI_READ_FLAG 0x80u

static void linux_delay_us(void *ctx, uint32_t us)
{
    (void)ctx;
    struct timespec ts;
    ts.tv_sec = (time_t)(us / 1000000u);
    ts.tv_nsec = (long)(us % 1000000u) * 1000L;
    /* Restart after a signal with the time that remains. */
    while (nanosleep(&ts, &ts) != 0 && errno == EINTR) {
    }
}

/* ---- SPI ---------------------------------------------------------------- */

static swort_status_t spi_transfer(swort_linux_spi_t *spi, size_t len)
{
    struct spi_ioc_transfer t;
    memset(&t, 0, sizeof(t));
    t.tx_buf = (uint64_t)(uintptr_t)spi->xfer[0];
    t.rx_buf = (uint64_t)(uintptr_t)spi->xfer[1];
    t.len = (uint32_t)len;
    t.speed_hz = spi->speed_hz;
    t.bits_per_word = 8;
    return ioctl(spi->fd, SPI_IOC_MESSAGE(1), &t) < 0 ? SWORT_E_BUS : SWORT_OK;
}

static swort_status_t spi_read(void *ctx, uint8_t reg, uint8_t *data, size_t len)
{
    swort_linux_spi_t *spi = ctx;
    if (len + 1u > SWORT_LINUX_XFER_MAX) {
        return SWORT_E_ARG;
    }
    memset(spi->xfer[0], 0, len + 1u);
    spi->xfer[0][0] = (uint8_t)(reg | SPI_READ_FLAG);
    swort_status_t st = spi_transfer(spi, len + 1u);
    if (st == SWORT_OK) {
        memcpy(data, &spi->xfer[1][1], len);
    }
    return st;
}

static swort_status_t spi_write(void *ctx, uint8_t reg, const uint8_t *data, size_t len)
{
    swort_linux_spi_t *spi = ctx;
    if (len + 1u > SWORT_LINUX_XFER_MAX) {
        return SWORT_E_ARG;
    }
    spi->xfer[0][0] = (uint8_t)(reg & (uint8_t)~SPI_READ_FLAG);
    memcpy(&spi->xfer[0][1], data, len);
    return spi_transfer(spi, len + 1u);
}

swort_status_t swort_linux_spi_open(swort_linux_spi_t *spi, const char *path, uint8_t mode,
                                    uint32_t speed_hz)
{
    if (spi == NULL || path == NULL || mode > 3u || speed_hz == 0u) {
        return SWORT_E_ARG;
    }
    spi->fd = open(path, O_RDWR | O_CLOEXEC);
    if (spi->fd < 0) {
        return SWORT_E_BUS;
    }
    uint8_t m = mode;
    uint8_t bits = 8;
    spi->speed_hz = speed_hz;
    if (ioctl(spi->fd, SPI_IOC_WR_MODE, &m) < 0 || ioctl(spi->fd, SPI_IOC_WR_BITS_PER_WORD, &bits) < 0 ||
        ioctl(spi->fd, SPI_IOC_WR_MAX_SPEED_HZ, &spi->speed_hz) < 0) {
        close(spi->fd);
        spi->fd = -1;
        return SWORT_E_BUS;
    }
    return SWORT_OK;
}

swort_regbus_t swort_linux_spi_bus(swort_linux_spi_t *spi)
{
    swort_regbus_t bus;
    bus.read = spi_read;
    bus.write = spi_write;
    bus.delay_us = linux_delay_us;
    bus.ctx = spi;
    return bus;
}

void swort_linux_spi_close(swort_linux_spi_t *spi)
{
    if (spi != NULL && spi->fd >= 0) {
        close(spi->fd);
        spi->fd = -1;
    }
}

/* ---- I2C ---------------------------------------------------------------- */

static swort_status_t i2c_read(void *ctx, uint8_t reg, uint8_t *data, size_t len)
{
    swort_linux_i2c_t *i2c = ctx;
    if (len > 0xFFFFu) {
        return SWORT_E_ARG;
    }
    /* Register address write, repeated start, read: one atomic I2C_RDWR. */
    struct i2c_msg msgs[2];
    msgs[0].addr = i2c->addr;
    msgs[0].flags = 0;
    msgs[0].len = 1;
    msgs[0].buf = &reg;
    msgs[1].addr = i2c->addr;
    msgs[1].flags = I2C_M_RD;
    msgs[1].len = (uint16_t)len;
    msgs[1].buf = data;
    struct i2c_rdwr_ioctl_data x = {msgs, 2};
    return ioctl(i2c->fd, I2C_RDWR, &x) < 0 ? SWORT_E_BUS : SWORT_OK;
}

static swort_status_t i2c_write(void *ctx, uint8_t reg, const uint8_t *data, size_t len)
{
    swort_linux_i2c_t *i2c = ctx;
    if (len + 1u > SWORT_LINUX_XFER_MAX) {
        return SWORT_E_ARG;
    }
    i2c->xfer[0] = reg;
    memcpy(&i2c->xfer[1], data, len);
    struct i2c_msg msg;
    msg.addr = i2c->addr;
    msg.flags = 0;
    msg.len = (uint16_t)(len + 1u);
    msg.buf = i2c->xfer;
    struct i2c_rdwr_ioctl_data x = {&msg, 1};
    return ioctl(i2c->fd, I2C_RDWR, &x) < 0 ? SWORT_E_BUS : SWORT_OK;
}

swort_status_t swort_linux_i2c_open(swort_linux_i2c_t *i2c, const char *path, uint8_t addr)
{
    if (i2c == NULL || path == NULL || addr > 0x7Fu) {
        return SWORT_E_ARG;
    }
    i2c->fd = open(path, O_RDWR | O_CLOEXEC);
    if (i2c->fd < 0) {
        return SWORT_E_BUS;
    }
    i2c->addr = addr;
    return SWORT_OK;
}

swort_regbus_t swort_linux_i2c_bus(swort_linux_i2c_t *i2c)
{
    swort_regbus_t bus;
    bus.read = i2c_read;
    bus.write = i2c_write;
    bus.delay_us = linux_delay_us;
    bus.ctx = i2c;
    return bus;
}

void swort_linux_i2c_close(swort_linux_i2c_t *i2c)
{
    if (i2c != NULL && i2c->fd >= 0) {
        close(i2c->fd);
        i2c->fd = -1;
    }
}
