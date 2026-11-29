/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * SWORT avionics drivers: the register-bus contract.
 *
 * Drivers never touch hardware. They talk to a swort_regbus_t, a table of
 * three function pointers the platform supplies. That is the only thing a
 * port has to write, and it is what lets the same driver run on an STM32,
 * on a Linux companion computer, and against a fake device in host tests.
 *
 * Contract for implementers:
 *
 *  - read(ctx, reg, data, len): read `len` bytes starting at register `reg`
 *    into `data`. For SPI devices the port sets bit 7 of `reg` (the read
 *    flag); the driver passes the bare 7-bit register address. Every device
 *    in this library uses that convention. Any device-specific framing beyond
 *    the read flag (for example the BMP390's SPI dummy byte) is handled by
 *    the driver, not the port.
 *  - write(ctx, reg, data, len): write `len` bytes starting at `reg`. For SPI
 *    the port leaves bit 7 clear.
 *  - delay_us(ctx, us): block for at least `us` microseconds. Drivers call it
 *    only during init and reconfiguration, never on the sample path.
 *  - Return SWORT_OK on success and SWORT_E_BUS on any transport failure.
 *    Drivers propagate SWORT_E_BUS unchanged and never retry on their own:
 *    retry policy belongs to the system, which knows the timing budget.
 *  - `len` is never 0 and never larger than 64 except for FIFO drains, where
 *    it is bounded by the caller's buffer.
 */
#ifndef SWORT_REGBUS_H
#define SWORT_REGBUS_H

#include <stddef.h>
#include <stdint.h>

#include "swort/status.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct swort_regbus {
    swort_status_t (*read)(void *ctx, uint8_t reg, uint8_t *data, size_t len);
    swort_status_t (*write)(void *ctx, uint8_t reg, const uint8_t *data, size_t len);
    void (*delay_us)(void *ctx, uint32_t us);
    void *ctx;
} swort_regbus_t;

/* True when every function pointer a driver needs is present. */
static inline int swort_regbus_valid(const swort_regbus_t *bus)
{
    return bus != NULL && bus->read != NULL && bus->write != NULL && bus->delay_us != NULL;
}

static inline swort_status_t swort_regbus_read(const swort_regbus_t *bus, uint8_t reg,
                                               uint8_t *data, size_t len)
{
    return bus->read(bus->ctx, reg, data, len);
}

static inline swort_status_t swort_regbus_write_u8(const swort_regbus_t *bus, uint8_t reg,
                                                   uint8_t value)
{
    return bus->write(bus->ctx, reg, &value, 1u);
}

static inline swort_status_t swort_regbus_read_u8(const swort_regbus_t *bus, uint8_t reg,
                                                  uint8_t *value)
{
    return bus->read(bus->ctx, reg, value, 1u);
}

static inline void swort_regbus_delay_us(const swort_regbus_t *bus, uint32_t us)
{
    bus->delay_us(bus->ctx, us);
}

#ifdef __cplusplus
}
#endif

#endif /* SWORT_REGBUS_H */
