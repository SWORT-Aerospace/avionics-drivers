/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include "fake_regbus.h"

#include <string.h>

void fake_init(fake_dev_t *dev)
{
    memset(dev, 0, sizeof(*dev));
    dev->fail_at = -1;
    dev->stream_reg = -1;
}

static void log_op(fake_dev_t *dev, fake_op_t op)
{
    if (dev->n_log < FAKE_LOG_MAX) {
        dev->log[dev->n_log++] = op;
    }
}

static bool should_fail(fake_dev_t *dev)
{
    bool fail = dev->fail_at >= 0 && (size_t)dev->fail_at == dev->n_bus_ops;
    dev->n_bus_ops++;
    return fail;
}

static swort_status_t fake_read(void *ctx, uint8_t reg, uint8_t *data, size_t len)
{
    fake_dev_t *dev = ctx;
    fake_op_t op = {FAKE_READ, reg, 0, len, 0};
    log_op(dev, op);
    if (should_fail(dev)) {
        return SWORT_E_BUS;
    }
    size_t i = 0;
    if (dev->spi_dummy && len > 0u) {
        data[i++] = 0xFFu;
    }
    if ((int)reg == dev->stream_reg) {
        for (; i < len; i++) {
            data[i] = (dev->stream_pos < dev->stream_len) ? dev->stream[dev->stream_pos++] : 0xFFu;
        }
        return SWORT_OK;
    }
    for (size_t r = reg; i < len; i++, r++) {
        if (r >= FAKE_REGS) {
            return SWORT_E_BUS;
        }
        data[i] = dev->regs[r];
    }
    return SWORT_OK;
}

static swort_status_t fake_write(void *ctx, uint8_t reg, const uint8_t *data, size_t len)
{
    fake_dev_t *dev = ctx;
    if (should_fail(dev)) {
        fake_op_t op = {FAKE_WRITE, reg, data[0], len, 0};
        log_op(dev, op);
        return SWORT_E_BUS;
    }
    for (size_t i = 0; i < len; i++) {
        size_t r = (size_t)reg + i;
        if (r >= FAKE_REGS) {
            return SWORT_E_BUS;
        }
        fake_op_t op = {FAKE_WRITE, (uint8_t)r, data[i], 1, 0};
        log_op(dev, op);
        dev->regs[r] = data[i];
        if (dev->on_write != NULL) {
            dev->on_write(dev, (uint8_t)r, data[i]);
        }
    }
    return SWORT_OK;
}

static void fake_delay(void *ctx, uint32_t us)
{
    fake_dev_t *dev = ctx;
    fake_op_t op = {FAKE_DELAY, 0, 0, 0, us};
    log_op(dev, op);
}

swort_regbus_t fake_bus(fake_dev_t *dev)
{
    swort_regbus_t bus;
    bus.read = fake_read;
    bus.write = fake_write;
    bus.delay_us = fake_delay;
    bus.ctx = dev;
    return bus;
}

size_t fake_writes(const fake_dev_t *dev, uint8_t *out, size_t max_writes)
{
    size_t n = 0;
    for (size_t i = 0; i < dev->n_log && n < max_writes; i++) {
        if (dev->log[i].kind == FAKE_WRITE) {
            out[2u * n] = dev->log[i].reg;
            out[2u * n + 1u] = dev->log[i].value;
            n++;
        }
    }
    return n;
}

uint32_t fake_total_delay_us(const fake_dev_t *dev)
{
    uint32_t total = 0;
    for (size_t i = 0; i < dev->n_log; i++) {
        if (dev->log[i].kind == FAKE_DELAY) {
            total += dev->log[i].us;
        }
    }
    return total;
}
