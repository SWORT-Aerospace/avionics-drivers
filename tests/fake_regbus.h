/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * A fake register-file device behind swort_regbus_t.
 *
 * It records every operation (writes byte by byte, reads with their length,
 * delays with their duration) so a test can pin a driver's exact bus
 * sequence to the datasheet's. It can fail any chosen operation, stream a
 * FIFO register from a buffer, emulate the BMP3 SPI dummy byte, and run a
 * hook on writes to model side effects such as a reset.
 */
#ifndef SWORT_FAKE_REGBUS_H
#define SWORT_FAKE_REGBUS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "swort/regbus.h"

#define FAKE_REGS 128u
#define FAKE_LOG_MAX 256u

typedef enum { FAKE_WRITE, FAKE_READ, FAKE_DELAY } fake_op_kind_t;

typedef struct {
    fake_op_kind_t kind;
    uint8_t reg;   /* write and read */
    uint8_t value; /* write */
    size_t len;    /* read */
    uint32_t us;   /* delay */
} fake_op_t;

typedef struct fake_dev {
    uint8_t regs[FAKE_REGS];
    fake_op_t log[FAKE_LOG_MAX];
    size_t n_log;
    /* Bus operations (reads and writes, not delays) seen so far. */
    size_t n_bus_ops;
    /* Index of the bus operation that returns SWORT_E_BUS; -1 for never. */
    long fail_at;
    /* Reads of this register consume `stream` instead of the register file. */
    int stream_reg;
    const uint8_t *stream;
    size_t stream_len;
    size_t stream_pos;
    /* Prepend one 0xFF dummy byte to every read, as the BMP3 family does on SPI. */
    bool spi_dummy;
    void (*on_write)(struct fake_dev *dev, uint8_t reg, uint8_t value);
} fake_dev_t;

void fake_init(fake_dev_t *dev);
swort_regbus_t fake_bus(fake_dev_t *dev);

/* Copy the (reg, value) pairs of every write, in order, into `out` (two bytes
 * per write). Returns the number of writes. */
size_t fake_writes(const fake_dev_t *dev, uint8_t *out, size_t max_writes);

/* Sum of all delays requested so far. */
uint32_t fake_total_delay_us(const fake_dev_t *dev);

#endif /* SWORT_FAKE_REGBUS_H */
