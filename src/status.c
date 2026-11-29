/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include "swort/status.h"

const char *swort_status_str(swort_status_t status)
{
    switch (status) {
    case SWORT_OK:
        return "ok";
    case SWORT_E_BUS:
        return "bus error";
    case SWORT_E_ID:
        return "unexpected device identity";
    case SWORT_E_ARG:
        return "invalid argument";
    case SWORT_E_STATE:
        return "not initialised";
    case SWORT_E_NODATA:
        return "no data";
    case SWORT_E_INVALID:
        return "invalid data";
    case SWORT_E_DEVICE:
        return "device rejected configuration or reported a fault";
    case SWORT_E_CALIB:
        return "implausible calibration data";
    case SWORT_E_NOSPACE:
        return "buffer too small";
    default:
        return "unknown status";
    }
}
