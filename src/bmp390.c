/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * Bosch Sensortec BMP390 driver. Register map, calibration layout and the
 * compensation formula, with datasheet references, are in
 * docs/devices/BMP390.md.
 */
#include "swort/bmp390.h"

#include <string.h>

#include "endian.h"

#define REG_CHIP_ID 0x00u
#define REG_ERR 0x02u
#define REG_STATUS 0x03u
#define REG_DATA 0x04u
#define REG_PWR_CTRL 0x1Bu
#define REG_OSR 0x1Cu
#define REG_ODR 0x1Du
#define REG_CONFIG 0x1Fu
#define REG_CALIB 0x31u
#define REG_CMD 0x7Eu

#define CMD_SOFT_RESET 0xB6u
#define ERR_FATAL 0x01u
#define ERR_CONF 0x04u
#define STATUS_DRDY_PRESS 0x20u
#define STATUS_DRDY_TEMP 0x40u
#define PWR_CTRL_NORMAL_PT 0x33u /* press_en | temp_en | mode=11 (normal) */

#define SOFT_RESET_WAIT_US 2000u
#define RAW_SKIPPED 0x800000u
#define SPI_SCRATCH 32u

bmp390_config_t bmp390_default_config(void)
{
    bmp390_config_t c;
    c.interface = BMP390_IF_I2C;
    c.osr_pressure = BMP390_OSR_X8;
    c.osr_temperature = BMP390_OSR_X1;
    c.odr_sel = BMP390_ODR_50HZ;
    c.iir = BMP390_IIR_COEF_3;
    return c;
}

#define TRY(expr)                                                                                  \
    do {                                                                                           \
        swort_status_t st_ = (expr);                                                               \
        if (st_ != SWORT_OK) {                                                                     \
            return st_;                                                                            \
        }                                                                                          \
    } while (0)

/* Register read that absorbs the dummy byte the BMP3 family clocks out first
 * on every SPI read. */
static swort_status_t read_regs(const bmp390_t *dev, uint8_t reg, uint8_t *data, size_t len)
{
    if (dev->config.interface == BMP390_IF_I2C) {
        return swort_regbus_read(&dev->bus, reg, data, len);
    }
    uint8_t scratch[SPI_SCRATCH];
    if (len + 1u > sizeof(scratch)) {
        return SWORT_E_ARG;
    }
    TRY(swort_regbus_read(&dev->bus, reg, scratch, len + 1u));
    memcpy(data, &scratch[1], len);
    return SWORT_OK;
}

static double pow2(int e)
{
    /* Exact powers of two without libm: every value used here is a double. */
    double r = 1.0;
    if (e >= 0) {
        for (int i = 0; i < e; i++) {
            r *= 2.0;
        }
    } else {
        for (int i = 0; i < -e; i++) {
            r *= 0.5;
        }
    }
    return r;
}

swort_status_t bmp390_parse_calib(const uint8_t nvm[BMP390_CALIB_LEN], bmp390_calib_t *out)
{
    if (nvm == NULL || out == NULL) {
        return SWORT_E_ARG;
    }
    bool all_zero = true;
    bool all_ones = true;
    for (unsigned i = 0; i < BMP390_CALIB_LEN; i++) {
        all_zero = all_zero && nvm[i] == 0x00u;
        all_ones = all_ones && nvm[i] == 0xFFu;
    }
    uint16_t t1 = swort_le16u(&nvm[0]);
    /* An all-0x00 or all-0xFF block is a floating or stuck bus, not data. */
    if (all_zero || all_ones || t1 == 0u) {
        return SWORT_E_CALIB;
    }
    uint16_t t2 = swort_le16u(&nvm[2]);
    int8_t t3 = swort_u8_to_s8(nvm[4]);
    int16_t p1 = swort_le16s(&nvm[5]);
    int16_t p2 = swort_le16s(&nvm[7]);
    int8_t p3 = swort_u8_to_s8(nvm[9]);
    int8_t p4 = swort_u8_to_s8(nvm[10]);
    uint16_t p5 = swort_le16u(&nvm[11]);
    uint16_t p6 = swort_le16u(&nvm[13]);
    int8_t p7 = swort_u8_to_s8(nvm[15]);
    int8_t p8 = swort_u8_to_s8(nvm[16]);
    int16_t p9 = swort_le16s(&nvm[17]);
    int8_t p10 = swort_u8_to_s8(nvm[19]);
    int8_t p11 = swort_u8_to_s8(nvm[20]);

    out->par_t1 = (double)t1 / pow2(-8);
    out->par_t2 = (double)t2 / pow2(30);
    out->par_t3 = (double)t3 / pow2(48);
    out->par_p1 = ((double)p1 - pow2(14)) / pow2(20);
    out->par_p2 = ((double)p2 - pow2(14)) / pow2(29);
    out->par_p3 = (double)p3 / pow2(32);
    out->par_p4 = (double)p4 / pow2(37);
    out->par_p5 = (double)p5 / pow2(-3);
    out->par_p6 = (double)p6 / pow2(6);
    out->par_p7 = (double)p7 / pow2(8);
    out->par_p8 = (double)p8 / pow2(15);
    out->par_p9 = (double)p9 / pow2(48);
    out->par_p10 = (double)p10 / pow2(48);
    out->par_p11 = (double)p11 / pow2(65);
    return SWORT_OK;
}

void bmp390_compensate(const bmp390_calib_t *c, uint32_t raw_pressure, uint32_t raw_temperature,
                       double *pressure_pa, double *temperature_c)
{
    /* Temperature, datasheet floating-point form. t_lin is in degC. */
    double pd1 = (double)raw_temperature - c->par_t1;
    double pd2 = pd1 * c->par_t2;
    double t_lin = pd2 + (pd1 * pd1) * c->par_t3;

    /* Pressure, datasheet floating-point form. Result in Pa. */
    double t2 = t_lin * t_lin;
    double t3 = t2 * t_lin;
    double up = (double)raw_pressure;
    double out1 = c->par_p5 + c->par_p6 * t_lin + c->par_p7 * t2 + c->par_p8 * t3;
    double out2 = up * (c->par_p1 + c->par_p2 * t_lin + c->par_p3 * t2 + c->par_p4 * t3);
    double up2 = up * up;
    double out3 = up2 * (c->par_p9 + c->par_p10 * t_lin) + up2 * up * c->par_p11;

    *temperature_c = t_lin;
    *pressure_pa = out1 + out2 + out3;
}

static bool osr_valid(bmp390_osr_t osr)
{
    /* Unsigned compare: on Arm EABI enums are unsigned, and a negative value
     * cast to unsigned is out of range anyway. */
    return (unsigned)osr <= 5u;
}

swort_status_t bmp390_init(bmp390_t *dev, const swort_regbus_t *bus, const bmp390_config_t *config)
{
    if (dev == NULL || config == NULL || !swort_regbus_valid(bus)) {
        return SWORT_E_ARG;
    }
    if ((config->interface != BMP390_IF_I2C && config->interface != BMP390_IF_SPI) ||
        !osr_valid(config->osr_pressure) || !osr_valid(config->osr_temperature) ||
        config->odr_sel > BMP390_ODR_SEL_MAX || (unsigned)config->iir > 7u) {
        return SWORT_E_ARG;
    }
    memset(dev, 0, sizeof(*dev));
    dev->bus = *bus;
    dev->config = *config;
    const swort_regbus_t *b = &dev->bus;

    TRY(swort_regbus_write_u8(b, REG_CMD, CMD_SOFT_RESET));
    swort_regbus_delay_us(b, SOFT_RESET_WAIT_US);

    uint8_t id = 0;
    TRY(read_regs(dev, REG_CHIP_ID, &id, 1u));
    if (id != BMP390_CHIP_ID && id != BMP388_CHIP_ID) {
        return SWORT_E_ID;
    }

    uint8_t err = 0;
    TRY(read_regs(dev, REG_ERR, &err, 1u));
    if ((err & ERR_FATAL) != 0u) {
        return SWORT_E_DEVICE;
    }

    uint8_t nvm[BMP390_CALIB_LEN];
    TRY(read_regs(dev, REG_CALIB, nvm, sizeof(nvm)));
    TRY(bmp390_parse_calib(nvm, &dev->calib));

    uint8_t osr = (uint8_t)((unsigned)config->osr_pressure | ((unsigned)config->osr_temperature << 3));
    uint8_t cfg = (uint8_t)((unsigned)config->iir << 1);
    TRY(swort_regbus_write_u8(b, REG_OSR, osr));
    TRY(swort_regbus_write_u8(b, REG_ODR, config->odr_sel));
    TRY(swort_regbus_write_u8(b, REG_CONFIG, cfg));
    TRY(swort_regbus_write_u8(b, REG_PWR_CTRL, PWR_CTRL_NORMAL_PT));

    /* The device, not this driver, decides whether OSR and ODR are compatible:
     * it sets conf_err (clear-on-read) and stays in sleep if they are not. */
    TRY(read_regs(dev, REG_ERR, &err, 1u));
    if ((err & (ERR_CONF | ERR_FATAL)) != 0u) {
        return SWORT_E_DEVICE;
    }

    dev->chip_id = id;
    dev->initialised = true;
    return SWORT_OK;
}

swort_status_t bmp390_data_ready(const bmp390_t *dev, bool *ready)
{
    if (dev == NULL || ready == NULL) {
        return SWORT_E_ARG;
    }
    if (!dev->initialised) {
        return SWORT_E_STATE;
    }
    uint8_t status = 0;
    TRY(read_regs(dev, REG_STATUS, &status, 1u));
    *ready = (status & (STATUS_DRDY_PRESS | STATUS_DRDY_TEMP)) ==
             (STATUS_DRDY_PRESS | STATUS_DRDY_TEMP);
    return SWORT_OK;
}

swort_status_t bmp390_read(bmp390_t *dev, bmp390_sample_t *out)
{
    if (dev == NULL || out == NULL) {
        return SWORT_E_ARG;
    }
    if (!dev->initialised) {
        return SWORT_E_STATE;
    }
    uint8_t buf[6];
    TRY(read_regs(dev, REG_DATA, buf, sizeof(buf)));

    memset(out, 0, sizeof(*out));
    out->raw_pressure = swort_le24u(&buf[0]);
    out->raw_temperature = swort_le24u(&buf[3]);
    if (out->raw_pressure == RAW_SKIPPED || out->raw_temperature == RAW_SKIPPED) {
        return SWORT_E_INVALID;
    }
    bmp390_compensate(&dev->calib, out->raw_pressure, out->raw_temperature, &out->pressure_pa,
                      &out->temperature_c);
    /* Written as negated in-range tests so a NaN also fails. */
    bool p_ok =
        out->pressure_pa >= BMP390_PRESSURE_MIN_PA && out->pressure_pa <= BMP390_PRESSURE_MAX_PA;
    bool t_ok = out->temperature_c >= BMP390_TEMPERATURE_MIN_C &&
                out->temperature_c <= BMP390_TEMPERATURE_MAX_C;
    out->valid = p_ok && t_ok;
    return out->valid ? SWORT_OK : SWORT_E_INVALID;
}
