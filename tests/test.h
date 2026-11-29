/* SPDX-License-Identifier: Apache-2.0 */
/* Copyright 2026 SWORT LLC */
/*
 * A deliberately tiny test harness: no dependencies, so the tests build
 * anywhere the library builds. A failed check prints its location and the
 * test binary exits non-zero at the end.
 */
#ifndef SWORT_TEST_H
#define SWORT_TEST_H

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int test_failures = 0;
static int test_checks = 0;

#define CHECK(cond)                                                                                \
    do {                                                                                           \
        test_checks++;                                                                             \
        if (!(cond)) {                                                                             \
            test_failures++;                                                                       \
            fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #cond);               \
        }                                                                                          \
    } while (0)

#define CHECK_EQ(a, b)                                                                             \
    do {                                                                                           \
        long long a_ = (long long)(a);                                                             \
        long long b_ = (long long)(b);                                                             \
        test_checks++;                                                                             \
        if (a_ != b_) {                                                                            \
            test_failures++;                                                                       \
            fprintf(stderr, "%s:%d: CHECK_EQ failed: %s == %s (%lld != %lld)\n", __FILE__,         \
                    __LINE__, #a, #b, a_, b_);                                                     \
        }                                                                                          \
    } while (0)

#define CHECK_NEAR(a, b, tol)                                                                      \
    do {                                                                                           \
        double a_ = (double)(a);                                                                   \
        double b_ = (double)(b);                                                                   \
        test_checks++;                                                                             \
        if (!(fabs(a_ - b_) <= (double)(tol))) {                                                   \
            test_failures++;                                                                       \
            fprintf(stderr, "%s:%d: CHECK_NEAR failed: %s ~ %s (%.12g vs %.12g, tol %g)\n",        \
                    __FILE__, __LINE__, #a, #b, a_, b_, (double)(tol));                            \
        }                                                                                          \
    } while (0)

#define RUN(fn)                                                                                    \
    do {                                                                                           \
        int before_ = test_failures;                                                               \
        fn();                                                                                      \
        printf("%s %s\n", test_failures == before_ ? "ok  " : "FAIL", #fn);                        \
    } while (0)

#define TEST_MAIN_END()                                                                            \
    do {                                                                                           \
        printf("%d checks, %d failures\n", test_checks, test_failures);                            \
        return test_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;                                   \
    } while (0)

#endif /* SWORT_TEST_H */
