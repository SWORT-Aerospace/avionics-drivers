/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * SWORT avionics drivers: status codes shared by every driver.
 *
 * Every fallible function returns swort_status_t. Zero is success; every
 * failure is negative, so `if (st < 0)` and `if (st != SWORT_OK)` are both
 * correct. No driver function reports failure any other way: no errno, no
 * sentinel values in output structs, no asserts on caller input.
 */
#ifndef SWORT_STATUS_H
#define SWORT_STATUS_H

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    SWORT_OK = 0,
    /* The transport (SPI, I2C, UART) reported a failure. */
    SWORT_E_BUS = -1,
    /* The device answered with an identity register value it should not have. */
    SWORT_E_ID = -2,
    /* An argument was NULL, out of range, or a combination the driver rejects. */
    SWORT_E_ARG = -3,
    /* The call was made in the wrong order, for example before init succeeded. */
    SWORT_E_STATE = -4,
    /* There was nothing to return: no new sample, no complete frame. */
    SWORT_E_NODATA = -5,
    /* The device returned data it marks invalid, or data outside its rated range. */
    SWORT_E_INVALID = -6,
    /* The device rejected its configuration, or reported an internal fault. */
    SWORT_E_DEVICE = -7,
    /* Calibration data read from the device failed a plausibility check. */
    SWORT_E_CALIB = -8,
    /* A caller-supplied buffer was too small for the result. */
    SWORT_E_NOSPACE = -9
} swort_status_t;

/* A short, static, human-readable name for a status code. Never NULL. */
const char *swort_status_str(swort_status_t status);

#ifdef __cplusplus
}
#endif

#endif /* SWORT_STATUS_H */
