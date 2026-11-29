/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
#include "swort/isa.h"
#include "test.h"

/* Reference values are the ISO 2533 standard-atmosphere table. */
static void test_table_values(void)
{
    CHECK_NEAR(swort_isa_pressure_pa(0.0), 101325.0, 1e-9);
    CHECK_NEAR(swort_isa_pressure_pa(1000.0), 89874.6, 0.1);
    CHECK_NEAR(swort_isa_pressure_pa(5000.0), 54019.9, 0.1);
    CHECK_NEAR(swort_isa_pressure_pa(11000.0), 22632.06, 0.05);

    CHECK_NEAR(swort_isa_altitude_m(101325.0, SWORT_ISA_P0_PA), 0.0, 1e-9);
    CHECK_NEAR(swort_isa_altitude_m(89874.6, SWORT_ISA_P0_PA), 1000.0, 0.02);
    CHECK_NEAR(swort_isa_altitude_m(22632.06, SWORT_ISA_P0_PA), 11000.0, 0.05);
}

static void test_round_trip(void)
{
    for (double h = -600.0; h <= 11000.0; h += 50.0) {
        CHECK_NEAR(swort_isa_altitude_m(swort_isa_pressure_pa(h), SWORT_ISA_P0_PA), h, 1e-6);
    }
}

/* A QNH above standard raises the indicated altitude for the same pressure. */
static void test_qnh(void)
{
    double p = 95000.0;
    CHECK(swort_isa_altitude_m(p, 102000.0) > swort_isa_altitude_m(p, SWORT_ISA_P0_PA));
    CHECK_NEAR(swort_isa_altitude_m(102000.0, 102000.0), 0.0, 1e-9);
}

static void test_degenerate_inputs(void)
{
    CHECK(swort_isa_altitude_m(0.0, SWORT_ISA_P0_PA) == 0.0);
    CHECK(swort_isa_altitude_m(-5.0, SWORT_ISA_P0_PA) == 0.0);
    CHECK(swort_isa_altitude_m(90000.0, 0.0) == 0.0);
    CHECK(swort_isa_altitude_m(NAN, SWORT_ISA_P0_PA) == 0.0);
    CHECK(swort_isa_pressure_pa(1e9) == 0.0);
}

int main(void)
{
    RUN(test_table_values);
    RUN(test_round_trip);
    RUN(test_qnh);
    RUN(test_degenerate_inputs);
    TEST_MAIN_END();
}
