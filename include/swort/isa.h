/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * International Standard Atmosphere (ISO 2533 / US Standard Atmosphere 1976),
 * troposphere layer only.
 *
 * Pressure altitude is the altitude at which the standard atmosphere has the
 * given pressure. It is what a barometric altimeter reports; it differs from
 * true altitude by the day's deviation from standard conditions.
 *
 * Valid from -610 m to 11 000 m (the tropopause). Outside that band the
 * functions return the troposphere formula's extrapolation, which is wrong by
 * an amount that grows with distance from the band.
 */
#ifndef SWORT_ISA_H
#define SWORT_ISA_H

#ifdef __cplusplus
extern "C" {
#endif

#define SWORT_ISA_P0_PA 101325.0
#define SWORT_ISA_T0_K 288.15
#define SWORT_ISA_LAPSE_K_PER_M 0.0065
#define SWORT_ISA_TROPOPAUSE_M 11000.0

/* Altitude in metres at which pressure `p_pa` occurs, given `p0_pa` at 0 m.
 * Pass SWORT_ISA_P0_PA for pressure altitude, or a local QNH in Pa. Returns
 * 0 for non-positive arguments. */
double swort_isa_altitude_m(double p_pa, double p0_pa);

/* Standard-atmosphere pressure in Pa at altitude `h_m`. */
double swort_isa_pressure_pa(double h_m);

#ifdef __cplusplus
}
#endif

#endif /* SWORT_ISA_H */
