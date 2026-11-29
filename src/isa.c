/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include "swort/isa.h"

#include <math.h>

/* ISO 2533 / US Standard Atmosphere 1976 constants. */
#define G0 9.80665          /* m/s^2 */
#define M0 0.0289644        /* kg/mol, mean molar mass of air */
#define R_STAR 8.31432      /* J/(mol K), the value the standard itself uses */

/* g0 M0 / (R* L), about 5.25588. */
#define EXPONENT ((G0 * M0) / (R_STAR * SWORT_ISA_LAPSE_K_PER_M))

double swort_isa_altitude_m(double p_pa, double p0_pa)
{
    if (!(p_pa > 0.0) || !(p0_pa > 0.0)) {
        return 0.0;
    }
    return (SWORT_ISA_T0_K / SWORT_ISA_LAPSE_K_PER_M) * (1.0 - pow(p_pa / p0_pa, 1.0 / EXPONENT));
}

double swort_isa_pressure_pa(double h_m)
{
    double base = 1.0 - SWORT_ISA_LAPSE_K_PER_M * h_m / SWORT_ISA_T0_K;
    if (!(base > 0.0)) {
        return 0.0;
    }
    return SWORT_ISA_P0_PA * pow(base, EXPONENT);
}
