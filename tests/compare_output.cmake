# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
# Run ubxdump on INPUT and require its output to match EXPECTED byte for byte.
execute_process(
  COMMAND ${UBXDUMP} ${INPUT}
  OUTPUT_VARIABLE actual
  RESULT_VARIABLE rc)
if(NOT rc EQUAL 0)
  message(FATAL_ERROR "ubxdump exited with ${rc}")
endif()
file(READ ${EXPECTED} expected)
if(NOT actual STREQUAL expected)
  file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/ubxdump_actual.jsonl "${actual}")
  message(FATAL_ERROR "ubxdump output differs from ${EXPECTED}; actual written to "
                      "${CMAKE_CURRENT_BINARY_DIR}/ubxdump_actual.jsonl")
endif()
