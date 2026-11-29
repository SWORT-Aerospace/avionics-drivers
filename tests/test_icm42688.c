/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include <string.h>

#include "fake_regbus.h"
#include "swort/icm42688.h"
#include "test.h"

#define G 9.80665
#define D2R 0.017453292519943295

static void be16(uint8_t *p, int16_t v)
{
    uint16_t u = (uint16_t)v;
    p[0] = (uint8_t)(u >> 8);
    p[1] = (uint8_t)(u & 0xFFu);
}

/* A device in its reset state, with INTF_CONFIG0 deliberately non-default so
 * the read-modify-write is observable. */
static void device_at_reset(fake_dev_t *d)
{
    fake_init(d);
    d->regs[0x75] = ICM42688_WHO_AM_I_VALUE;
    d->regs[0x4C] = 0x43; /* FIFO_COUNT_REC set, little-endian, UI_SIFS_CFG=11 */
}

static void test_init_write_sequence(void)
{
    fake_dev_t d;
    device_at_reset(&d);
    swort_regbus_t bus = fake_bus(&d);
    icm42688_t imu;
    icm42688_config_t cfg = icm42688_default_config();

    CHECK_EQ(icm42688_init(&imu, &bus, &cfg), SWORT_OK);
    CHECK(imu.initialised);

    static const uint8_t expected[] = {
        0x76, 0x00, /* REG_BANK_SEL = bank 0, before the reset */
        0x11, 0x01, /* DEVICE_CONFIG soft reset */
        0x4C, 0x33, /* INTF_CONFIG0: big-endian, count in bytes, UI_SIFS_CFG kept */
        0x4F, 0x06, /* GYRO_CONFIG0: 2000 dps, 1 kHz */
        0x50, 0x06, /* ACCEL_CONFIG0: 16 g, 1 kHz */
        0x16, 0x00, /* FIFO_CONFIG bypass */
        0x5F, 0x0F, /* FIFO_CONFIG1: accel, gyro, temp, timestamp */
        0x16, 0x40, /* FIFO_CONFIG stream */
        0x4E, 0x0F, /* PWR_MGMT0: gyro and accel low-noise */
        0x4B, 0x02, /* SIGNAL_PATH_RESET: FIFO flush */
    };
    uint8_t writes[64];
    size_t n = fake_writes(&d, writes, 32);
    CHECK_EQ(n, sizeof(expected) / 2u);
    CHECK(memcmp(writes, expected, sizeof(expected)) == 0);
    CHECK_EQ(fake_total_delay_us(&d), 1200);
}

/* The datasheet forbids register writes for 200 us after enabling sensors,
 * and requires a wait after soft reset before anything else. */
static void test_init_timing_constraints(void)
{
    fake_dev_t d;
    device_at_reset(&d);
    swort_regbus_t bus = fake_bus(&d);
    icm42688_t imu;
    icm42688_config_t cfg = icm42688_default_config();
    CHECK_EQ(icm42688_init(&imu, &bus, &cfg), SWORT_OK);

    for (size_t i = 0; i + 1u < d.n_log; i++) {
        const fake_op_t *op = &d.log[i];
        if (op->kind == FAKE_WRITE && op->reg == 0x11 && op->value == 0x01) {
            CHECK(d.log[i + 1u].kind == FAKE_DELAY && d.log[i + 1u].us >= 1000u);
        }
        if (op->kind == FAKE_WRITE && op->reg == 0x4E) {
            CHECK(d.log[i + 1u].kind == FAKE_DELAY && d.log[i + 1u].us >= 200u);
        }
    }
    CHECK(d.log[0].kind == FAKE_WRITE && d.log[0].reg == 0x76);
}

/* A wrong WHO_AM_I must stop init before any configuration is written: the
 * driver must never configure a device it has not identified. */
static void test_wrong_device_is_not_configured(void)
{
    fake_dev_t d;
    device_at_reset(&d);
    d.regs[0x75] = 0x68; /* an MPU-6000-family identity */
    swort_regbus_t bus = fake_bus(&d);
    icm42688_t imu;
    icm42688_config_t cfg = icm42688_default_config();
    CHECK_EQ(icm42688_init(&imu, &bus, &cfg), SWORT_E_ID);
    CHECK(!imu.initialised);
    uint8_t writes[16];
    CHECK_EQ(fake_writes(&d, writes, 8), 2); /* bank select and reset only */

    icm42688_sample_t s;
    CHECK_EQ(icm42688_read(&imu, &s), SWORT_E_STATE);
}

/* A bus failure at any point in init is reported as SWORT_E_BUS and leaves
 * the handle unusable. */
static void test_bus_failure_at_every_step(void)
{
    fake_dev_t probe;
    device_at_reset(&probe);
    swort_regbus_t bus = fake_bus(&probe);
    icm42688_t imu;
    icm42688_config_t cfg = icm42688_default_config();
    CHECK_EQ(icm42688_init(&imu, &bus, &cfg), SWORT_OK);
    size_t ops = probe.n_bus_ops;
    CHECK(ops >= 10u);

    for (size_t k = 0; k < ops; k++) {
        fake_dev_t d;
        device_at_reset(&d);
        d.fail_at = (long)k;
        bus = fake_bus(&d);
        CHECK_EQ(icm42688_init(&imu, &bus, &cfg), SWORT_E_BUS);
        CHECK(!imu.initialised);
    }
}

static void test_argument_validation(void)
{
    fake_dev_t d;
    device_at_reset(&d);
    swort_regbus_t bus = fake_bus(&d);
    icm42688_t imu;
    icm42688_config_t cfg = icm42688_default_config();

    CHECK_EQ(icm42688_init(NULL, &bus, &cfg), SWORT_E_ARG);
    CHECK_EQ(icm42688_init(&imu, NULL, &cfg), SWORT_E_ARG);
    CHECK_EQ(icm42688_init(&imu, &bus, NULL), SWORT_E_ARG);

    swort_regbus_t no_delay = bus;
    no_delay.delay_us = NULL;
    CHECK_EQ(icm42688_init(&imu, &no_delay, &cfg), SWORT_E_ARG);

    static const int bad_odrs[] = {0, 12, 13, 14, 16, -1};
    for (size_t i = 0; i < sizeof(bad_odrs) / sizeof(bad_odrs[0]); i++) {
        icm42688_config_t c = cfg;
        c.gyro_odr = (icm42688_odr_t)bad_odrs[i];
        CHECK_EQ(icm42688_init(&imu, &bus, &c), SWORT_E_ARG);
        c = cfg;
        c.accel_odr = (icm42688_odr_t)bad_odrs[i];
        CHECK_EQ(icm42688_init(&imu, &bus, &c), SWORT_E_ARG);
    }
    icm42688_config_t c = cfg;
    c.accel_fs = (icm42688_accel_fs_t)4;
    CHECK_EQ(icm42688_init(&imu, &bus, &c), SWORT_E_ARG);
    c = cfg;
    c.gyro_fs = (icm42688_gyro_fs_t)8;
    CHECK_EQ(icm42688_init(&imu, &bus, &c), SWORT_E_ARG);
    /* Nothing reached the bus. */
    CHECK_EQ(d.n_bus_ops, 0);
}

static void init_with(fake_dev_t *d, icm42688_t *imu, icm42688_accel_fs_t afs,
                      icm42688_gyro_fs_t gfs, bool fifo)
{
    device_at_reset(d);
    swort_regbus_t bus = fake_bus(d);
    icm42688_config_t cfg = icm42688_default_config();
    cfg.accel_fs = afs;
    cfg.gyro_fs = gfs;
    cfg.fifo_enable = fifo;
    CHECK_EQ(icm42688_init(imu, &bus, &cfg), SWORT_OK);
}

/* Scale factors follow full-scale / 32768 for every range. */
static void test_scale_factors(void)
{
    static const double g_range[] = {16, 8, 4, 2};
    for (int fs = 0; fs <= 3; fs++) {
        fake_dev_t d;
        icm42688_t imu;
        init_with(&d, &imu, (icm42688_accel_fs_t)fs, ICM42688_GYRO_FS_2000DPS, false);
        CHECK_NEAR(imu.accel_mps2_per_lsb, g_range[fs] * G / 32768.0, 1e-7);
    }
    static const double dps_range[] = {2000, 1000, 500, 250, 125, 62.5, 31.25, 15.625};
    for (int fs = 0; fs <= 7; fs++) {
        fake_dev_t d;
        icm42688_t imu;
        init_with(&d, &imu, ICM42688_ACCEL_FS_16G, (icm42688_gyro_fs_t)fs, false);
        CHECK_NEAR(imu.gyro_rads_per_lsb, dps_range[fs] * D2R / 32768.0, 1e-9);
    }
}

static void test_register_read_conversion(void)
{
    fake_dev_t d;
    icm42688_t imu;
    init_with(&d, &imu, ICM42688_ACCEL_FS_16G, ICM42688_GYRO_FS_2000DPS, false);

    be16(&d.regs[0x1D], 2650);  /* temp: 2650 / 132.48 + 25 */
    be16(&d.regs[0x1F], 2048);  /* +1 g at 16 g full scale */
    be16(&d.regs[0x21], -2048); /* -1 g */
    be16(&d.regs[0x23], 0);
    be16(&d.regs[0x25], 16384); /* +1000 dps at 2000 dps full scale */
    be16(&d.regs[0x27], -164);
    be16(&d.regs[0x29], 32767);

    icm42688_sample_t s;
    CHECK_EQ(icm42688_read(&imu, &s), SWORT_OK);
    CHECK(s.accel_valid && s.gyro_valid && s.temp_valid);
    CHECK_NEAR(s.temp_c, 2650.0 / 132.48 + 25.0, 1e-4);
    CHECK_NEAR(s.accel_mps2[0], G, 1e-5);
    CHECK_NEAR(s.accel_mps2[1], -G, 1e-5);
    CHECK_NEAR(s.accel_mps2[2], 0.0, 1e-9);
    CHECK_NEAR(s.gyro_rads[0], 1000.0 * D2R, 1e-5);
    CHECK_NEAR(s.gyro_rads[1], -164.0 * 2000.0 / 32768.0 * D2R, 1e-6);
    CHECK_NEAR(s.gyro_rads[2], 32767.0 * 2000.0 / 32768.0 * D2R, 1e-4);
    CHECK_EQ(s.raw_gyro[1], -164);
}

/* -32768 is the device's "no data" marker, not a reading at negative full
 * scale. It must never reach a consumer as a number. */
static void test_no_data_marker(void)
{
    fake_dev_t d;
    icm42688_t imu;
    init_with(&d, &imu, ICM42688_ACCEL_FS_16G, ICM42688_GYRO_FS_2000DPS, false);
    be16(&d.regs[0x1D], -32768);
    be16(&d.regs[0x1F], 100);
    be16(&d.regs[0x21], -32768);
    be16(&d.regs[0x25], 5);

    icm42688_sample_t s;
    CHECK_EQ(icm42688_read(&imu, &s), SWORT_E_INVALID);
    CHECK(!s.accel_valid);
    CHECK(s.gyro_valid);
    CHECK(!s.temp_valid);
    CHECK(s.accel_mps2[0] == 0.0f && s.accel_mps2[1] == 0.0f && s.accel_mps2[2] == 0.0f);
    CHECK(s.temp_c == 0.0f);
    CHECK_EQ(s.raw_accel[0], 100);
}

static size_t put_packet3(uint8_t *p, int16_t ax, int16_t ay, int16_t az, int16_t gx, int16_t gy,
                          int16_t gz, int8_t temp, uint16_t ts)
{
    p[0] = 0x68; /* accel, gyro, ODR timestamp */
    be16(&p[1], ax);
    be16(&p[3], ay);
    be16(&p[5], az);
    be16(&p[7], gx);
    be16(&p[9], gy);
    be16(&p[11], gz);
    p[13] = (uint8_t)temp;
    p[14] = (uint8_t)(ts >> 8);
    p[15] = (uint8_t)(ts & 0xFFu);
    return 16;
}

static void test_fifo_parse_packets(void)
{
    fake_dev_t d;
    icm42688_t imu;
    init_with(&d, &imu, ICM42688_ACCEL_FS_16G, ICM42688_GYRO_FS_2000DPS, true);

    uint8_t buf[128];
    size_t n = 0;
    n += put_packet3(&buf[n], 2048, 0, -2048, 0, 16384, -16384, 10, 0x1234);
    n += put_packet3(&buf[n], 0, 2048, 0, 1, 2, 3, -128, 0x1240);
    /* Packet 1 (accel only, 8 bytes). */
    buf[n] = 0x40;
    be16(&buf[n + 1], 4096);
    be16(&buf[n + 3], 0);
    be16(&buf[n + 5], 0);
    buf[n + 7] = 0;
    n += 8;
    /* Packet 4 (20-bit, 20 bytes): recognised and skipped. */
    memset(&buf[n], 0, 20);
    buf[n] = 0x78;
    n += 20;
    /* Packet 2 (gyro only, 8 bytes). */
    buf[n] = 0x20;
    be16(&buf[n + 1], 0);
    be16(&buf[n + 3], 0);
    be16(&buf[n + 5], 16384);
    buf[n + 7] = 5;
    n += 8;
    buf[n++] = 0x80; /* FIFO empty: parse stops here */
    buf[n++] = 0x68;

    icm42688_fifo_record_t recs[8];
    size_t got = 99;
    CHECK_EQ(icm42688_fifo_parse(&imu, buf, n, recs, 8, &got), SWORT_OK);
    CHECK_EQ(got, 4);

    CHECK(recs[0].sample.accel_valid && recs[0].sample.gyro_valid);
    CHECK_NEAR(recs[0].sample.accel_mps2[0], G, 1e-5);
    CHECK_NEAR(recs[0].sample.accel_mps2[2], -G, 1e-5);
    CHECK_NEAR(recs[0].sample.gyro_rads[1], 1000.0 * D2R, 1e-5);
    CHECK_NEAR(recs[0].sample.temp_c, 10.0 / 2.07 + 25.0, 1e-4);
    CHECK(recs[0].has_timestamp);
    CHECK_EQ(recs[0].timestamp, 0x1234);

    CHECK(!recs[1].sample.temp_valid); /* -128 is the 8-bit no-data marker */
    CHECK_EQ(recs[1].timestamp, 0x1240);

    CHECK(recs[2].sample.accel_valid && !recs[2].sample.gyro_valid);
    CHECK_NEAR(recs[2].sample.accel_mps2[0], 2.0 * G, 1e-5);
    CHECK(!recs[2].has_timestamp);

    CHECK(!recs[3].sample.accel_valid && recs[3].sample.gyro_valid);
    CHECK_NEAR(recs[3].sample.gyro_rads[2], 1000.0 * D2R, 1e-5);
    CHECK_NEAR(recs[3].sample.temp_c, 5.0 / 2.07 + 25.0, 1e-4);
}

static void test_fifo_parse_limits_and_desync(void)
{
    fake_dev_t d;
    icm42688_t imu;
    init_with(&d, &imu, ICM42688_ACCEL_FS_16G, ICM42688_GYRO_FS_2000DPS, true);

    uint8_t buf[64];
    size_t n = 0;
    n += put_packet3(&buf[n], 1, 1, 1, 1, 1, 1, 0, 1);
    n += put_packet3(&buf[n], 2, 2, 2, 2, 2, 2, 0, 2);
    n += put_packet3(&buf[n], 3, 3, 3, 3, 3, 3, 0, 3);

    icm42688_fifo_record_t recs[4];
    size_t got = 0;
    /* max_records caps the output. */
    CHECK_EQ(icm42688_fifo_parse(&imu, buf, n, recs, 2, &got), SWORT_OK);
    CHECK_EQ(got, 2);
    /* A trailing partial packet is not decoded. */
    CHECK_EQ(icm42688_fifo_parse(&imu, buf, n - 3u, recs, 4, &got), SWORT_OK);
    CHECK_EQ(got, 2);
    /* A header with neither sensor bit cannot be sized: report desync, keep
     * what was parsed before it. */
    buf[16] = 0x00;
    CHECK_EQ(icm42688_fifo_parse(&imu, buf, n, recs, 4, &got), SWORT_E_INVALID);
    CHECK_EQ(got, 1); /* the packet before the bad header is reported */
    CHECK_EQ(icm42688_fifo_parse(&imu, buf, 0, recs, 4, &got), SWORT_OK);
    CHECK_EQ(got, 0);
}

static void test_fifo_drain(void)
{
    fake_dev_t d;
    icm42688_t imu;
    init_with(&d, &imu, ICM42688_ACCEL_FS_16G, ICM42688_GYRO_FS_2000DPS, true);

    uint8_t stream[48];
    for (size_t i = 0; i < sizeof(stream); i++) {
        stream[i] = (uint8_t)i;
    }
    d.stream_reg = 0x30;
    d.stream = stream;
    d.stream_len = sizeof(stream);
    d.regs[0x2E] = 0x00;
    d.regs[0x2F] = 48;

    uint8_t buf[64];
    size_t n = 0;
    CHECK_EQ(icm42688_fifo_drain(&imu, buf, sizeof(buf), &n), SWORT_OK);
    CHECK_EQ(n, 48);
    CHECK(memcmp(buf, stream, 48) == 0);

    d.stream_pos = 0;
    CHECK_EQ(icm42688_fifo_drain(&imu, buf, 40, &n), SWORT_OK);
    CHECK_EQ(n, 32); /* rounded down to whole packets */

    d.regs[0x2F] = 10;
    CHECK_EQ(icm42688_fifo_drain(&imu, buf, sizeof(buf), &n), SWORT_E_NODATA);
    CHECK_EQ(n, 0);

    d.regs[0x2E] = 0x09; /* 2304 bytes: more than the FIFO holds */
    d.regs[0x2F] = 0x00;
    CHECK_EQ(icm42688_fifo_drain(&imu, buf, sizeof(buf), &n), SWORT_E_INVALID);

    CHECK_EQ(icm42688_fifo_drain(&imu, buf, 15, &n), SWORT_E_ARG);

    fake_dev_t d2;
    icm42688_t no_fifo;
    init_with(&d2, &no_fifo, ICM42688_ACCEL_FS_16G, ICM42688_GYRO_FS_2000DPS, false);
    CHECK_EQ(icm42688_fifo_drain(&no_fifo, buf, sizeof(buf), &n), SWORT_E_STATE);
}

int main(void)
{
    RUN(test_init_write_sequence);
    RUN(test_init_timing_constraints);
    RUN(test_wrong_device_is_not_configured);
    RUN(test_bus_failure_at_every_step);
    RUN(test_argument_validation);
    RUN(test_scale_factors);
    RUN(test_register_read_conversion);
    RUN(test_no_data_marker);
    RUN(test_fifo_parse_packets);
    RUN(test_fifo_parse_limits_and_desync);
    RUN(test_fifo_drain);
    TEST_MAIN_END();
}
