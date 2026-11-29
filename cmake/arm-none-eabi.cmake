# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
# Cross-compile for bare-metal Arm Cortex-M with the GNU Arm Embedded toolchain.
#
#   cmake -S . -B build-m7 -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake -DSWORT_CPU=cortex-m7
#   cmake -S . -B build-m4 -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake -DSWORT_CPU=cortex-m4
#
# cortex-m7 matches the STM32H743 (double-precision FPU); cortex-m4 matches the
# STM32G4 and STM32F4 (single-precision FPU, so the BMP390 double-precision
# compensation runs in software floating point there).
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_C_COMPILER arm-none-eabi-gcc)
set(CMAKE_AR arm-none-eabi-ar)
set(CMAKE_RANLIB arm-none-eabi-ranlib)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)

if(NOT SWORT_CPU)
  set(SWORT_CPU cortex-m7)
endif()

if(SWORT_CPU STREQUAL "cortex-m7")
  set(SWORT_FPU "-mfpu=fpv5-d16 -mfloat-abi=hard")
elseif(SWORT_CPU STREQUAL "cortex-m4")
  set(SWORT_FPU "-mfpu=fpv4-sp-d16 -mfloat-abi=hard")
else()
  message(FATAL_ERROR "SWORT_CPU must be cortex-m7 or cortex-m4, got '${SWORT_CPU}'")
endif()

set(CMAKE_C_FLAGS_INIT "-mcpu=${SWORT_CPU} -mthumb ${SWORT_FPU} -ffunction-sections -fdata-sections")
set(CMAKE_C_FLAGS_RELEASE_INIT "-Os")

set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
