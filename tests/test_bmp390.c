/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include <string.h>

#include "bmp390_vectors.h"
#include "fake_regbus.h"
#include "swort/bmp390.h"
#include "test.h"

#define N_VECTORS (sizeof(bmp390_vectors) / sizeof(bmp390_vectors[0]))

/* The in-range synthetic calibration is the first vector's NVM block. */
static void device_at_reset(fake_dev_t *d, bool spi)
{
    fake_init(d);
    d->regs[0x00] = BMP390_CHIP_ID;
    d->regs[0x02] = 0x00;
    memcpy(&d->regs[0x31], bmp390_vectors[0].nvm, BMP390_CALIB_LEN);
    d->spi_dummy = spi;
}

static void put_raw(fake_dev_t *d, uint32_t raw_p, uint32_t raw_t)
{
    d->regs[0x04] = (uint8_t)(raw_p & 0xFFu);
    d->regs[0x05] = (uint8_t)((raw_p >> 8) & 0xFFu);
    d->regs[0x06] = (uint8_t)((raw_p >> 16) & 0xFFu);
    d->regs[0x07] = (uint8_t)(raw_t & 0xFFu);
    d->regs[0x08] = (uint8_t)((raw_t >> 8) & 0xFFu);
    d->regs[0x09] = (uint8_t)((raw_t >> 16) & 0xFFu);
}

static double rel_err(double a, double b)
{
    double scale = fabs(b) > 1.0 ? fabs(b) : 1.0;
    return fabs(a - b) / scale;
}

/* The C arithmetic agrees with the independent Python reference on every
 * vector, in-range and random. */
static void test_matches_reference(void)
{
    double worst = 0.0;
    for (size_t i = 0; i < N_VECTORS; i++) {
        const bmp390_vector_t *v = &bmp390_vectors[i];
        bmp390_calib_t c;
        CHECK_EQ(bmp390_parse_calib(v->nvm, &c), SWORT_OK);
        double p = 0.0;
        double t = 0.0;
        bmp390_compensate(&c, v->raw_pressure, v->raw_temperature, &p, &t);
        double e = rel_err(p, v->pressure_pa);
        double et = rel_err(t, v->temperature_c);
        worst = e > worst ? e : worst;
        worst = et > worst ? et : worst;
        CHECK(e <= 1e-12);
        CHECK(et <= 1e-12);
    }
    printf("     worst relative difference vs reference: %.3g over %zu vectors\n", worst,
           (size_t)N_VECTORS);
}

static void test_parse_calib_scaling(void)
{
    /* T1 = 27536 and P5 = 26048 have negative scale exponents: they are
     * multiplied, not divided. P1 and P2 carry a 2^14 offset. */
    bmp390_calib_t c;
    CHECK_EQ(bmp390_parse_calib(bmp390_vectors[0].nvm, &c), SWORT_OK);
    CHECK(c.par_t1 == 27536.0 * 256.0);
    CHECK(c.par_p5 == 26048.0 * 8.0);
    CHECK(c.par_p1 == (-3291.0 - 16384.0) / 1048576.0);
    CHECK(c.par_t3 == -7.0 / 281474976710656.0);
    CHECK(c.par_p6 == 31014.0 / 64.0);
}

static void test_parse_calib_rejects_bus_garbage(void)
{
    uint8_t nvm[BMP390_CALIB_LEN];
    bmp390_calib_t c;
    memset(nvm, 0x00, sizeof(nvm));
    CHECK_EQ(bmp390_parse_calib(nvm, &c), SWORT_E_CALIB);
    memset(nvm, 0xFF, sizeof(nvm));
    CHECK_EQ(bmp390_parse_calib(nvm, &c), SWORT_E_CALIB);
    memcpy(nvm, bmp390_vectors[0].nvm, sizeof(nvm));
    nvm[0] = 0;
    nvm[1] = 0; /* T1 == 0 */
    CHECK_EQ(bmp390_parse_calib(nvm, &c), SWORT_E_CALIB);
    CHECK_EQ(bmp390_parse_calib(NULL, &c), SWORT_E_ARG);
}

static void test_init_write_sequence(void)
{
    fake_dev_t d;
    device_at_reset(&d, false);
    swort_regbus_t bus = fake_bus(&d);
    bmp390_t baro;
    bmp390_config_t cfg = bmp390_default_config();
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_OK);
    CHECK(baro.initialised);
    CHECK_EQ(baro.chip_id, BMP390_CHIP_ID);

    static const uint8_t expected[] = {
        0x7E, 0xB6, /* CMD soft reset */
        0x1C, 0x03, /* OSR: pressure x8, temperature x1 */
        0x1D, 0x02, /* ODR: 50 Hz */
        0x1F, 0x04, /* CONFIG: IIR coefficient 3 */
        0x1B, 0x33, /* PWR_CTRL: pressure and temperature on, normal mode */
    };
    uint8_t writes[32];
    size_t n = fake_writes(&d, writes, 16);
    CHECK_EQ(n, sizeof(expected) / 2u);
    CHECK(memcmp(writes, expected, sizeof(expected)) == 0);
    CHECK(d.log[1].kind == FAKE_DELAY && d.log[1].us >= 2000u);
    /* The last bus operation is the ERR_REG check after configuring. */
    CHECK(d.log[d.n_log - 1u].kind == FAKE_READ && d.log[d.n_log - 1u].reg == 0x02);
}

/* Over SPI the BMP390 clocks out a dummy byte before every read. If the
 * driver did not absorb it, the chip ID would read 0xFF and the calibration
 * would be shifted by one byte. */
static void test_spi_dummy_byte(void)
{
    fake_dev_t d;
    device_at_reset(&d, true);
    swort_regbus_t bus = fake_bus(&d);
    bmp390_t baro;
    bmp390_config_t cfg = bmp390_default_config();
    cfg.interface = BMP390_IF_SPI;
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_OK);

    bmp390_calib_t expect;
    CHECK_EQ(bmp390_parse_calib(bmp390_vectors[0].nvm, &expect), SWORT_OK);
    CHECK(memcmp(&baro.calib, &expect, sizeof(expect)) == 0);

    put_raw(&d, bmp390_vectors[0].raw_pressure, bmp390_vectors[0].raw_temperature);
    bmp390_sample_t s;
    CHECK_EQ(bmp390_read(&baro, &s), SWORT_OK);
    CHECK(rel_err(s.pressure_pa, bmp390_vectors[0].pressure_pa) <= 1e-12);

    /* The same device read as I2C (no dummy byte expected) must fail ID. */
    fake_dev_t d2;
    device_at_reset(&d2, true);
    bus = fake_bus(&d2);
    cfg.interface = BMP390_IF_I2C;
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_E_ID);
}

static void test_identity(void)
{
    bmp390_config_t cfg = bmp390_default_config();
    bmp390_t baro;

    fake_dev_t d;
    device_at_reset(&d, false);
    d.regs[0x00] = BMP388_CHIP_ID;
    swort_regbus_t bus = fake_bus(&d);
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_OK);
    CHECK_EQ(baro.chip_id, BMP388_CHIP_ID);

    device_at_reset(&d, false);
    d.regs[0x00] = 0x58; /* BMP280 */
    bus = fake_bus(&d);
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_E_ID);
    CHECK(!baro.initialised);
    uint8_t writes[8];
    CHECK_EQ(fake_writes(&d, writes, 4), 1); /* the reset only: never configured */
}

static void set_conf_err_on_power_up(fake_dev_t *d, uint8_t reg, uint8_t value)
{
    if (reg == 0x1B && value != 0u) {
        d->regs[0x02] = 0x04;
    }
}

static void test_device_reported_errors(void)
{
    bmp390_config_t cfg = bmp390_default_config();
    bmp390_t baro;

    fake_dev_t d;
    device_at_reset(&d, false);
    d.regs[0x02] = 0x01; /* fatal_err */
    swort_regbus_t bus = fake_bus(&d);
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_E_DEVICE);

    /* The device, not the driver, judges OSR/ODR compatibility. */
    device_at_reset(&d, false);
    d.on_write = set_conf_err_on_power_up;
    bus = fake_bus(&d);
    cfg.osr_pressure = BMP390_OSR_X32;
    cfg.odr_sel = BMP390_ODR_200HZ;
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_E_DEVICE);
    CHECK(!baro.initialised);

    device_at_reset(&d, false);
    memset(&d.regs[0x31], 0xFF, BMP390_CALIB_LEN); /* floating bus */
    bus = fake_bus(&d);
    cfg = bmp390_default_config();
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_E_CALIB);
}

static void test_argument_validation(void)
{
    fake_dev_t d;
    device_at_reset(&d, false);
    swort_regbus_t bus = fake_bus(&d);
    bmp390_t baro;
    bmp390_config_t cfg = bmp390_default_config();

    CHECK_EQ(bmp390_init(NULL, &bus, &cfg), SWORT_E_ARG);
    CHECK_EQ(bmp390_init(&baro, NULL, &cfg), SWORT_E_ARG);
    CHECK_EQ(bmp390_init(&baro, &bus, NULL), SWORT_E_ARG);
    bmp390_config_t c = cfg;
    c.osr_pressure = (bmp390_osr_t)6;
    CHECK_EQ(bmp390_init(&baro, &bus, &c), SWORT_E_ARG);
    c = cfg;
    c.odr_sel = 18;
    CHECK_EQ(bmp390_init(&baro, &bus, &c), SWORT_E_ARG);
    c = cfg;
    c.iir = (bmp390_iir_t)8;
    CHECK_EQ(bmp390_init(&baro, &bus, &c), SWORT_E_ARG);
    c = cfg;
    c.interface = (bmp390_interface_t)2;
    CHECK_EQ(bmp390_init(&baro, &bus, &c), SWORT_E_ARG);
    CHECK_EQ(d.n_bus_ops, 0);

    bmp390_sample_t s;
    memset(&baro, 0, sizeof(baro));
    CHECK_EQ(bmp390_read(&baro, &s), SWORT_E_STATE);
}

static void test_read_and_plausibility(void)
{
    fake_dev_t d;
    device_at_reset(&d, false);
    swort_regbus_t bus = fake_bus(&d);
    bmp390_t baro;
    bmp390_config_t cfg = bmp390_default_config();
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_OK);

    bmp390_sample_t s;
    for (size_t i = 0; i < BMP390_N_IN_RANGE; i++) {
        put_raw(&d, bmp390_vectors[i].raw_pressure, bmp390_vectors[i].raw_temperature);
        CHECK_EQ(bmp390_read(&baro, &s), SWORT_OK);
        CHECK(s.valid);
        CHECK_EQ(s.raw_pressure, bmp390_vectors[i].raw_pressure);
        CHECK(rel_err(s.pressure_pa, bmp390_vectors[i].pressure_pa) <= 1e-12);
        CHECK(rel_err(s.temperature_c, bmp390_vectors[i].temperature_c) <= 1e-12);
    }

    /* 0x800000 marks a skipped measurement. */
    put_raw(&d, 0x800000u, 8400000u);
    CHECK_EQ(bmp390_read(&baro, &s), SWORT_E_INVALID);
    CHECK(!s.valid);
    put_raw(&d, 6500000u, 0x800000u);
    CHECK_EQ(bmp390_read(&baro, &s), SWORT_E_INVALID);

    /* A raw value that compensates outside 300-1250 hPa is flagged, not passed on. */
    put_raw(&d, 100u, 8400000u);
    CHECK_EQ(bmp390_read(&baro, &s), SWORT_E_INVALID);
    CHECK(!s.valid);
    CHECK(s.pressure_pa < BMP390_PRESSURE_MIN_PA || s.pressure_pa > BMP390_PRESSURE_MAX_PA);
}

static void test_data_ready(void)
{
    fake_dev_t d;
    device_at_reset(&d, false);
    swort_regbus_t bus = fake_bus(&d);
    bmp390_t baro;
    bmp390_config_t cfg = bmp390_default_config();
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_OK);

    bool ready = true;
    d.regs[0x03] = 0x20; /* pressure only */
    CHECK_EQ(bmp390_data_ready(&baro, &ready), SWORT_OK);
    CHECK(!ready);
    d.regs[0x03] = 0x70; /* cmd_rdy | drdy_press | drdy_temp */
    CHECK_EQ(bmp390_data_ready(&baro, &ready), SWORT_OK);
    CHECK(ready);
}

static void test_bus_failure_at_every_step(void)
{
    fake_dev_t probe;
    device_at_reset(&probe, false);
    swort_regbus_t bus = fake_bus(&probe);
    bmp390_t baro;
    bmp390_config_t cfg = bmp390_default_config();
    CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_OK);
    size_t ops = probe.n_bus_ops;
    for (size_t k = 0; k < ops; k++) {
        fake_dev_t d;
        device_at_reset(&d, false);
        d.fail_at = (long)k;
        bus = fake_bus(&d);
        CHECK_EQ(bmp390_init(&baro, &bus, &cfg), SWORT_E_BUS);
        CHECK(!baro.initialised);
    }
}

int main(void)
{
    RUN(test_matches_reference);
    RUN(test_parse_calib_scaling);
    RUN(test_parse_calib_rejects_bus_garbage);
    RUN(test_init_write_sequence);
    RUN(test_spi_dummy_byte);
    RUN(test_identity);
    RUN(test_device_reported_errors);
    RUN(test_argument_validation);
    RUN(test_read_and_plausibility);
    RUN(test_data_ready);
    RUN(test_bus_failure_at_every_step);
    TEST_MAIN_END();
}
