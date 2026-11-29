# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
cmake_minimum_required(VERSION 3.20)
project(swort_avionics_drivers VERSION 0.1.0 LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

option(SWORT_BUILD_TESTS "Build host tests" ON)
option(SWORT_BUILD_TOOLS "Build host tools (ubxdump)" ON)
option(SWORT_BUILD_LINUX_PORT "Build the Linux spidev/i2c-dev register-bus port" ON)
option(SWORT_SANITIZE "Build with AddressSanitizer and UndefinedBehaviorSanitizer" OFF)
option(SWORT_FUZZ "Build libFuzzer targets (clang only)" OFF)
option(SWORT_BUILD_SHARED "Build libswort_avionics.so for the Python harness binding" ON)

# Cross builds have no host to run tests or tools on.
if(CMAKE_CROSSCOMPILING)
  set(SWORT_BUILD_TESTS OFF)
  set(SWORT_BUILD_TOOLS OFF)
  set(SWORT_BUILD_LINUX_PORT OFF)
  set(SWORT_BUILD_SHARED OFF)
endif()
if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
  set(SWORT_BUILD_LINUX_PORT OFF)
endif()

# Warnings are errors everywhere. -Wdouble-promotion matters on single-precision
# FPUs (Cortex-M4F), where an accidental double is a silent software-float call.
set(SWORT_WARNINGS
  -Wall -Wextra -Wpedantic -Werror
  -Wconversion -Wsign-conversion -Wshadow -Wcast-qual -Wcast-align
  -Wstrict-prototypes -Wmissing-prototypes -Wundef -Wswitch-default
  -Wdouble-promotion -Wnull-dereference -Wvla)

add_library(swort_avionics STATIC
  src/status.c
  src/icm42688.c
  src/bmp390.c
  src/ubx.c
  src/isa.c)
target_include_directories(swort_avionics PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_options(swort_avionics PRIVATE ${SWORT_WARNINGS})
if(NOT CMAKE_CROSSCOMPILING)
  target_link_libraries(swort_avionics PUBLIC m)
endif()

# The same sources as a shared library, for the Python harness's ctypes
# binding: analysis tools decode captures with the code the MCU runs.
if(SWORT_BUILD_SHARED)
  add_library(swort_avionics_shared SHARED
    src/status.c src/icm42688.c src/bmp390.c src/ubx.c src/isa.c)
  set_target_properties(swort_avionics_shared PROPERTIES OUTPUT_NAME swort_avionics)
  target_include_directories(swort_avionics_shared PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
  target_compile_options(swort_avionics_shared PRIVATE ${SWORT_WARNINGS})
  target_link_libraries(swort_avionics_shared PUBLIC m)
endif()

if(SWORT_SANITIZE)
  set(SAN -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
  target_compile_options(swort_avionics PUBLIC ${SAN})
  target_link_options(swort_avionics PUBLIC ${SAN})
endif()

if(SWORT_BUILD_LINUX_PORT)
  add_library(swort_linux_port STATIC ports/linux/linux_regbus.c)
  target_include_directories(swort_linux_port PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/ports/linux)
  target_link_libraries(swort_linux_port PUBLIC swort_avionics)
  # The port needs POSIX (nanosleep, ioctl) on top of C11.
  target_compile_definitions(swort_linux_port PRIVATE _POSIX_C_SOURCE=200809L)
  target_compile_options(swort_linux_port PRIVATE ${SWORT_WARNINGS})
endif()

if(SWORT_BUILD_TOOLS)
  add_executable(ubxdump tools/ubxdump.c)
  target_link_libraries(ubxdump PRIVATE swort_avionics)
  target_compile_options(ubxdump PRIVATE ${SWORT_WARNINGS} -Wno-double-promotion)
endif()

if(SWORT_BUILD_TESTS)
  enable_testing()
  add_library(swort_test_support STATIC tests/fake_regbus.c)
  target_include_directories(swort_test_support PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/tests)
  target_link_libraries(swort_test_support PUBLIC swort_avionics)
  target_compile_options(swort_test_support PRIVATE ${SWORT_WARNINGS})

  foreach(t icm42688 bmp390 ubx isa)
    add_executable(test_${t} tests/test_${t}.c)
    target_link_libraries(test_${t} PRIVATE swort_test_support)
    # Tests print doubles through printf, which promotes by definition.
    target_compile_options(test_${t} PRIVATE ${SWORT_WARNINGS} -Wno-double-promotion)
    add_test(NAME ${t} COMMAND test_${t})
  endforeach()

  if(SWORT_BUILD_TOOLS)
    add_test(NAME ubxdump_golden
      COMMAND ${CMAKE_COMMAND}
        -DUBXDUMP=$<TARGET_FILE:ubxdump>
        -DINPUT=${CMAKE_CURRENT_SOURCE_DIR}/tests/data/sample.ubx
        -DEXPECTED=${CMAKE_CURRENT_SOURCE_DIR}/tests/data/sample.jsonl
        -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/compare_output.cmake)
  endif()
endif()

if(SWORT_FUZZ)
  if(NOT CMAKE_C_COMPILER_ID MATCHES "Clang")
    message(FATAL_ERROR "SWORT_FUZZ requires clang (libFuzzer)")
  endif()
  foreach(f ubx_parser icm42688_fifo)
    add_executable(fuzz_${f} tests/fuzz/fuzz_${f}.c)
    target_link_libraries(fuzz_${f} PRIVATE swort_avionics)
    target_compile_options(fuzz_${f} PRIVATE -fsanitize=fuzzer,address,undefined -g)
    target_link_options(fuzz_${f} PRIVATE -fsanitize=fuzzer,address,undefined)
  endforeach()
endif()
