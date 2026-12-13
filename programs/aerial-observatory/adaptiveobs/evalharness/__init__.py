# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Evaluation harness: the only place simulator truth exists.

It builds the simulated world, feeds instrument frames and reported navigation
diagnostics to the operational side through narrow ports, and scores the
finished mission against truth. Nothing under ``adaptiveobs`` outside this
package may import it.
"""
