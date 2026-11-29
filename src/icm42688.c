/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * TDK InvenSense ICM-42688-P driver. Register map and sequencing notes, with
 * datasheet references, are in docs/devices/ICM-42688-P.md.
 */
#include "swort/icm42688.h"

#include <string.h>

#include "endian.h"

/* User bank 0 registers. */
#define REG_DEVICE_CONFIG 0x11u
#define REG_FIFO_CONFIG 0x16u
#define REG_TEMP_DATA1 0x1Du
#define REG_FIFO_COUNTH 0x2Eu
#define REG_FIFO_DATA 0x30u
#define REG_SIGNAL_PATH_RESET 0x4Bu
#define REG_INTF_CONFIG0 0x4Cu
#define REG_PWR_MGMT0 0x4Eu
#define REG_GYRO_CONFIG0 0x4Fu
#define REG_ACCEL_CONFIG0 0x50u
#define REG_FIFO_CONFIG1 0x5Fu
#define REG_WHO_AM_I 0x75u
/* Visible from every bank. */
#define REG_BANK_SEL 0x76u

#define DEVICE_CONFIG_SOFT_RESET 0x01u
#define SIGNAL_PATH_RESET_FIFO_FLUSH 0x02u
#define INTF_CONFIG0_FIFO_COUNT_REC 0x40u   /* 1 = count in records; we want bytes */
#define INTF_CONFIG0_BIG_ENDIAN 0x30u       /* FIFO_COUNT_ENDIAN | SENSOR_DATA_ENDIAN */
#define PWR_MGMT0_GYRO_ACCEL_LN 0x0Fu       /* GYRO_MODE=11, ACCEL_MODE=11, temp on */
#define FIFO_CONFIG_BYPASS 0x00u
#define FIFO_CONFIG_STREAM 0x40u            /* FIFO_MODE=01, stream-to-FIFO */
#define FIFO_CONFIG1_A_G_T_TS 0x0Fu         /* ACCEL_EN | GYRO_EN | TEMP_EN | TMST_FSYNC_EN */

#define FIFO_HDR_EMPTY 0x80u
#define FIFO_HDR_ACCEL 0x40u
#define FIFO_HDR_GYRO 0x20u
#define FIFO_HDR_20BIT 0x10u
#define FIFO_HDR_TS_MASK 0x0Cu
#define FIFO_HDR_TS_ODR 0x08u

#define SOFT_RESET_WAIT_US 1000u
#define PWR_MGMT0_WAIT_US 200u

#define NO_DATA_16 (-32768)
#define NO_DATA_8 (-128)

#define STANDARD_GRAVITY 9.80665f
#define DEG_TO_RAD 0.017453292519943295f

icm42688_config_t icm42688_default_config(void)
{
    icm42688_config_t c;
    c.accel_fs = ICM42688_ACCEL_FS_16G;
    c.gyro_fs = ICM42688_GYRO_FS_2000DPS;
    c.accel_odr = ICM42688_ODR_1KHZ;
    c.gyro_odr = ICM42688_ODR_1KHZ;
    c.fifo_enable = true;
    return c;
}

/* Unsigned compares throughout: on Arm EABI enums are unsigned, and a
 * negative value cast to unsigned is out of range anyway. */
static bool odr_valid(icm42688_odr_t odr)
{
    unsigned v = (unsigned)odr;
    return (v >= 1u && v <= 11u) || v == 15u;
}

static bool config_valid(const icm42688_config_t *c)
{
    return (unsigned)c->accel_fs <= 3u && (unsigned)c->gyro_fs <= 7u &&
           odr_valid(c->accel_odr) && odr_valid(c->gyro_odr);
}

#define TRY(expr)                                                                                  \
    do {                                                                                           \
        swort_status_t st_ = (expr);                                                               \
        if (st_ != SWORT_OK) {                                                                     \
            return st_;                                                                            \
        }                                                                                          \
    } while (0)

swort_status_t icm42688_init(icm42688_t *dev, const swort_regbus_t *bus,
                             const icm42688_config_t *config)
{
    if (dev == NULL || config == NULL || !swort_regbus_valid(bus) || !config_valid(config)) {
        return SWORT_E_ARG;
    }
    memset(dev, 0, sizeof(*dev));
    dev->bus = *bus;
    dev->config = *config;
    const swort_regbus_t *b = &dev->bus;

    /*
     * Select bank 0 before the reset. If the MCU restarted while the device
     * was left in another bank, DEVICE_CONFIG (0x11) would address a
     * different register and the reset would silently not happen.
     */
    TRY(swort_regbus_write_u8(b, REG_BANK_SEL, 0x00u));
    TRY(swort_regbus_write_u8(b, REG_DEVICE_CONFIG, DEVICE_CONFIG_SOFT_RESET));
    swort_regbus_delay_us(b, SOFT_RESET_WAIT_US);

    uint8_t who = 0;
    TRY(swort_regbus_read_u8(b, REG_WHO_AM_I, &who));
    if (who != ICM42688_WHO_AM_I_VALUE) {
        return SWORT_E_ID;
    }

    /* Big-endian data and FIFO count, count in bytes. Read-modify-write so the
     * interface-disable bits (UI_SIFS_CFG) keep their reset value. */
    uint8_t intf = 0;
    TRY(swort_regbus_read_u8(b, REG_INTF_CONFIG0, &intf));
    intf = (uint8_t)((intf | INTF_CONFIG0_BIG_ENDIAN) & (uint8_t)~INTF_CONFIG0_FIFO_COUNT_REC);
    TRY(swort_regbus_write_u8(b, REG_INTF_CONFIG0, intf));

    uint8_t gyro_cfg = (uint8_t)(((unsigned)config->gyro_fs << 5) | (unsigned)config->gyro_odr);
    uint8_t accel_cfg = (uint8_t)(((unsigned)config->accel_fs << 5) | (unsigned)config->accel_odr);
    TRY(swort_regbus_write_u8(b, REG_GYRO_CONFIG0, gyro_cfg));
    TRY(swort_regbus_write_u8(b, REG_ACCEL_CONFIG0, accel_cfg));

    /* Configure the FIFO in bypass, then select the stream mode. */
    TRY(swort_regbus_write_u8(b, REG_FIFO_CONFIG, FIFO_CONFIG_BYPASS));
    if (config->fifo_enable) {
        TRY(swort_regbus_write_u8(b, REG_FIFO_CONFIG1, FIFO_CONFIG1_A_G_T_TS));
        TRY(swort_regbus_write_u8(b, REG_FIFO_CONFIG, FIFO_CONFIG_STREAM));
    }

    /* Turning sensors on from off: no register writes for 200 us afterwards. */
    TRY(swort_regbus_write_u8(b, REG_PWR_MGMT0, PWR_MGMT0_GYRO_ACCEL_LN));
    swort_regbus_delay_us(b, PWR_MGMT0_WAIT_US);

    if (config->fifo_enable) {
        TRY(swort_regbus_write_u8(b, REG_SIGNAL_PATH_RESET, SIGNAL_PATH_RESET_FIFO_FLUSH));
    }

    float g_range = (float)(16u >> (unsigned)config->accel_fs);
    float dps_range = 2000.0f / (float)(1u << (unsigned)config->gyro_fs);
    dev->accel_mps2_per_lsb = g_range * STANDARD_GRAVITY / 32768.0f;
    dev->gyro_rads_per_lsb = dps_range * DEG_TO_RAD / 32768.0f;
    dev->initialised = true;
    return SWORT_OK;
}

/* Fill the accel/gyro fields of `s` from six-byte big-endian triplets. A NULL
 * pointer means that sensor is absent from this packet. */
static void decode_axes(const icm42688_t *dev, const uint8_t *accel, const uint8_t *gyro,
                        icm42688_sample_t *s)
{
    s->accel_valid = false;
    s->gyro_valid = false;
    if (accel != NULL) {
        s->accel_valid = true;
        for (unsigned i = 0; i < 3u; i++) {
            s->raw_accel[i] = swort_be16s(&accel[2u * i]);
            if (s->raw_accel[i] == NO_DATA_16) {
                s->accel_valid = false;
            }
        }
        for (unsigned i = 0; i < 3u; i++) {
            s->accel_mps2[i] =
                s->accel_valid ? (float)s->raw_accel[i] * dev->accel_mps2_per_lsb : 0.0f;
        }
    }
    if (gyro != NULL) {
        s->gyro_valid = true;
        for (unsigned i = 0; i < 3u; i++) {
            s->raw_gyro[i] = swort_be16s(&gyro[2u * i]);
            if (s->raw_gyro[i] == NO_DATA_16) {
                s->gyro_valid = false;
            }
        }
        for (unsigned i = 0; i < 3u; i++) {
            s->gyro_rads[i] = s->gyro_valid ? (float)s->raw_gyro[i] * dev->gyro_rads_per_lsb : 0.0f;
        }
    }
}

swort_status_t icm42688_read(icm42688_t *dev, icm42688_sample_t *out)
{
    if (dev == NULL || out == NULL) {
        return SWORT_E_ARG;
    }
    if (!dev->initialised) {
        return SWORT_E_STATE;
    }
    uint8_t buf[14];
    TRY(swort_regbus_read(&dev->bus, REG_TEMP_DATA1, buf, sizeof(buf)));

    memset(out, 0, sizeof(*out));
    out->raw_temp = swort_be16s(&buf[0]);
    out->temp_valid = out->raw_temp != NO_DATA_16;
    /* TEMP_DATA: degC = raw / 132.48 + 25. */
    out->temp_c = out->temp_valid ? (float)out->raw_temp / 132.48f + 25.0f : 0.0f;
    decode_axes(dev, &buf[2], &buf[8], out);
    return (out->accel_valid && out->gyro_valid) ? SWORT_OK : SWORT_E_INVALID;
}

swort_status_t icm42688_fifo_drain(icm42688_t *dev, uint8_t *buf, size_t cap, size_t *n_read)
{
    if (dev == NULL || buf == NULL || n_read == NULL || cap < ICM42688_FIFO_PACKET3_SIZE) {
        return SWORT_E_ARG;
    }
    *n_read = 0;
    if (!dev->initialised || !dev->config.fifo_enable) {
        return SWORT_E_STATE;
    }
    uint8_t cnt[2];
    TRY(swort_regbus_read(&dev->bus, REG_FIFO_COUNTH, cnt, sizeof(cnt)));
    size_t count = swort_be16u(cnt);
    if (count > ICM42688_FIFO_SIZE) {
        return SWORT_E_INVALID;
    }
    size_t n = (count < cap) ? count : cap;
    n -= n % ICM42688_FIFO_PACKET3_SIZE;
    if (n == 0u) {
        return SWORT_E_NODATA;
    }
    TRY(swort_regbus_read(&dev->bus, REG_FIFO_DATA, buf, n));
    *n_read = n;
    return SWORT_OK;
}

swort_status_t icm42688_fifo_parse(const icm42688_t *dev, const uint8_t *buf, size_t len,
                                   icm42688_fifo_record_t *records, size_t max_records,
                                   size_t *n_records)
{
    if (dev == NULL || (buf == NULL && len > 0u) || records == NULL || n_records == NULL) {
        return SWORT_E_ARG;
    }
    *n_records = 0;
    if (!dev->initialised) {
        return SWORT_E_STATE;
    }
    size_t pos = 0;
    size_t count = 0;
    /* Every packet is at least 8 bytes, so this loop runs at most len/8 times. */
    while (pos < len && count < max_records) {
        uint8_t hdr = buf[pos];
        if ((hdr & FIFO_HDR_EMPTY) != 0u) {
            break;
        }
        bool has_a = (hdr & FIFO_HDR_ACCEL) != 0u;
        bool has_g = (hdr & FIFO_HDR_GYRO) != 0u;
        size_t size;
        if (has_a && has_g) {
            size = ((hdr & FIFO_HDR_20BIT) != 0u) ? 20u : 16u;
        } else if (has_a || has_g) {
            size = 8u;
        } else {
            *n_records = count; /* the records before the bad header are good */
            return SWORT_E_INVALID;
        }
        if (len - pos < size) {
            break; /* partial packet at the end of the buffer */
        }
        const uint8_t *p = &buf[pos];
        pos += size;
        if (size == 20u) {
            continue; /* high-resolution packets are not decoded in this version */
        }

        icm42688_fifo_record_t *r = &records[count];
        memset(r, 0, sizeof(*r));
        r->header = hdr;
        size_t temp_at;
        if (size == 16u) {
            decode_axes(dev, &p[1], &p[7], &r->sample);
            temp_at = 13u;
            r->timestamp = swort_be16u(&p[14]);
            r->has_timestamp = (hdr & FIFO_HDR_TS_MASK) == FIFO_HDR_TS_ODR;
        } else {
            decode_axes(dev, has_a ? &p[1] : NULL, has_g ? &p[1] : NULL, &r->sample);
            temp_at = 7u;
        }
        int8_t t8 = swort_u8_to_s8(p[temp_at]);
        r->sample.raw_temp = t8;
        r->sample.temp_valid = t8 != NO_DATA_8;
        /* FIFO temperature: degC = raw / 2.07 + 25. */
        r->sample.temp_c = r->sample.temp_valid ? (float)t8 / 2.07f + 25.0f : 0.0f;
        count++;
    }
    *n_records = count;
    return SWORT_OK;
}

swort_status_t icm42688_fifo_flush(icm42688_t *dev)
{
    if (dev == NULL) {
        return SWORT_E_ARG;
    }
    if (!dev->initialised) {
        return SWORT_E_STATE;
    }
    return swort_regbus_write_u8(&dev->bus, REG_SIGNAL_PATH_RESET, SIGNAL_PATH_RESET_FIFO_FLUSH);
}
