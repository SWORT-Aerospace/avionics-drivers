# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Score real receiver captures with the same metrics as SITL campaigns.

A raw u-blox capture is decoded by this repository's C UBX parser and
decoders, loaded through ctypes. That is the same fuzzed code that runs on
the flight computer, not a second implementation. Each NAV-PVT becomes a
tick, carrying the most recent NAV-STATUS spoofing state and the worst MON-RF
jamming state seen within ``integrity_max_age_s``.

A capture has no ground truth, so only T_NA and T_UH can be measured. The
metrics report T_FH, T_SOFH, false alarms and latency as unavailable, never as
zero.

Fix mapping. u-blox advises using a position only when gnssFixOK is set, so
the tick's ``fix_type`` is 3 for a 3D or GNSS+DR fix with gnssFixOK, 2 for a
2D fix with gnssFixOK, 1 for any other reported state, and 0 for fixType 0.
The receiver's raw fixType and flags are not lost: ``ubxdump`` shows them.
"""

from __future__ import annotations

import ctypes
import os
from dataclasses import dataclass
from pathlib import Path

from .record import Tick

UBX_CLASS_NAV, UBX_CLASS_MON = 0x01, 0x0A
UBX_ID_NAV_STATUS, UBX_ID_NAV_PVT, UBX_ID_MON_RF = 0x03, 0x07, 0x38
MON_RF_MAX_BLOCKS = 4
SWORT_OK = 0
WEEK_MS = 604_800_000


class _Frame(ctypes.Structure):
    _fields_ = [("cls", ctypes.c_uint8), ("id", ctypes.c_uint8), ("len", ctypes.c_uint16),
                ("payload", ctypes.POINTER(ctypes.c_uint8))]


class _Stats(ctypes.Structure):
    _fields_ = [("frames", ctypes.c_uint32), ("checksum_errors", ctypes.c_uint32),
                ("length_errors", ctypes.c_uint32), ("bytes_discarded", ctypes.c_uint32)]


class _NavPvt(ctypes.Structure):
    _fields_ = [
        ("itow_ms", ctypes.c_uint32), ("year", ctypes.c_uint16), ("month", ctypes.c_uint8),
        ("day", ctypes.c_uint8), ("hour", ctypes.c_uint8), ("min", ctypes.c_uint8),
        ("sec", ctypes.c_uint8), ("valid", ctypes.c_uint8), ("t_acc_ns", ctypes.c_uint32),
        ("nano_ns", ctypes.c_int32), ("fix_type", ctypes.c_uint8), ("flags", ctypes.c_uint8),
        ("flags2", ctypes.c_uint8), ("num_sv", ctypes.c_uint8), ("lon_1e7deg", ctypes.c_int32),
        ("lat_1e7deg", ctypes.c_int32), ("height_mm", ctypes.c_int32), ("hmsl_mm", ctypes.c_int32),
        ("h_acc_mm", ctypes.c_uint32), ("v_acc_mm", ctypes.c_uint32),
        ("vel_n_mm_s", ctypes.c_int32), ("vel_e_mm_s", ctypes.c_int32),
        ("vel_d_mm_s", ctypes.c_int32), ("g_speed_mm_s", ctypes.c_int32),
        ("head_mot_1e5deg", ctypes.c_int32), ("s_acc_mm_s", ctypes.c_uint32),
        ("head_acc_1e5deg", ctypes.c_uint32), ("p_dop_0p01", ctypes.c_uint16),
        ("flags3", ctypes.c_uint16), ("head_veh_1e5deg", ctypes.c_int32),
        ("mag_dec_1e2deg", ctypes.c_int16), ("mag_acc_1e2deg", ctypes.c_uint16),
    ]


class _NavStatus(ctypes.Structure):
    _fields_ = [("itow_ms", ctypes.c_uint32), ("gps_fix", ctypes.c_uint8),
                ("flags", ctypes.c_uint8), ("fix_stat", ctypes.c_uint8),
                ("flags2", ctypes.c_uint8), ("ttff_ms", ctypes.c_uint32),
                ("msss_ms", ctypes.c_uint32), ("spoof_state", ctypes.c_int)]


class _RfBlock(ctypes.Structure):
    _fields_ = [("block_id", ctypes.c_uint8), ("jamming_state", ctypes.c_int),
                ("ant_status", ctypes.c_uint8), ("ant_power", ctypes.c_uint8),
                ("post_status", ctypes.c_uint32), ("noise_per_ms", ctypes.c_uint16),
                ("agc_cnt", ctypes.c_uint16), ("jam_ind", ctypes.c_uint8),
                ("ofs_i", ctypes.c_int8), ("mag_i", ctypes.c_uint8), ("ofs_q", ctypes.c_int8),
                ("mag_q", ctypes.c_uint8)]


class _MonRf(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint8), ("n_blocks", ctypes.c_uint8),
                ("blocks", _RfBlock * MON_RF_MAX_BLOCKS)]


def find_library(explicit: str | Path | None = None) -> Path:
    """The shared libswort_avionics: explicit path, $SWORT_AVIONICS_LIB, or a repo build dir."""
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get("SWORT_AVIONICS_LIB"):
        candidates.append(Path(os.environ["SWORT_AVIONICS_LIB"]))
    repo = Path(__file__).resolve().parents[3]
    candidates += sorted(repo.glob("build*/libswort_avionics.so")) + \
        sorted(repo.glob("build*/libswort_avionics.dylib"))
    for c in candidates:
        if c.is_file():
            return c
    raise FileNotFoundError(
        "libswort_avionics shared library not found. Build it with "
        "`cmake -S . -B build && cmake --build build` at the repository root, or set "
        "SWORT_AVIONICS_LIB.")


class UbxLibrary:
    """ctypes binding to the C UBX parser and decoders."""

    def __init__(self, path: str | Path | None = None):
        self.path = find_library(path)
        lib = ctypes.CDLL(str(self.path))
        lib.ubx_parser_sizeof.restype = ctypes.c_size_t
        lib.ubx_parser_init.argtypes = [ctypes.c_void_p]
        lib.ubx_parser_write.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        lib.ubx_parser_write.restype = ctypes.c_size_t
        lib.ubx_parser_next.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Frame)]
        lib.ubx_parser_next.restype = ctypes.c_int
        lib.ubx_parser_stats.argtypes = [ctypes.c_void_p]
        lib.ubx_parser_stats.restype = ctypes.POINTER(_Stats)
        lib.ubx_parser_pending.argtypes = [ctypes.c_void_p]
        lib.ubx_parser_pending.restype = ctypes.c_size_t
        for name, st in (("ubx_decode_nav_pvt", _NavPvt), ("ubx_decode_nav_status", _NavStatus),
                         ("ubx_decode_mon_rf", _MonRf)):
            fn = getattr(lib, name)
            fn.argtypes = [ctypes.POINTER(_Frame), ctypes.POINTER(st)]
            fn.restype = ctypes.c_int
        self.lib = lib

    def frames(self, data: bytes):
        """Yield (cls, id, decoded-or-None, payload) for every valid frame, then stats."""
        lib = self.lib
        words = (lib.ubx_parser_sizeof() + 7) // 8
        parser = (ctypes.c_uint64 * words)()  # 8-byte aligned, as size_t fields need
        lib.ubx_parser_init(parser)
        view = memoryview(data)
        pos = 0
        frame = _Frame()
        while pos < len(data):
            chunk = bytes(view[pos:pos + 4096])
            off = 0
            while off < len(chunk):
                off += lib.ubx_parser_write(parser, chunk[off:], len(chunk) - off)
                while lib.ubx_parser_next(parser, ctypes.byref(frame)) == SWORT_OK:
                    yield self._decode(frame)
            pos += len(chunk)
        s = lib.ubx_parser_stats(parser).contents
        self.last_stats = {"frames": s.frames, "checksum_errors": s.checksum_errors,
                           "length_errors": s.length_errors, "bytes_discarded": s.bytes_discarded,
                           "bytes_pending": lib.ubx_parser_pending(parser)}

    def _decode(self, f: _Frame):
        payload = ctypes.string_at(f.payload, f.len) if f.len else b""
        key = (f.cls, f.id)
        table = {(UBX_CLASS_NAV, UBX_ID_NAV_PVT): ("ubx_decode_nav_pvt", _NavPvt),
                 (UBX_CLASS_NAV, UBX_ID_NAV_STATUS): ("ubx_decode_nav_status", _NavStatus),
                 (UBX_CLASS_MON, UBX_ID_MON_RF): ("ubx_decode_mon_rf", _MonRf)}
        decoded = None
        if key in table:
            fn, st = table[key]
            out = st()
            if getattr(self.lib, fn)(ctypes.byref(f), ctypes.byref(out)) == SWORT_OK:
                decoded = out
        return f.cls, f.id, decoded, payload


@dataclass
class CaptureResult:
    ticks: list[Tick]
    link_stats: dict


def _effective_fix(pvt: _NavPvt) -> int:
    fix_ok = bool(pvt.flags & 0x01) and not (pvt.flags3 & 0x0001)
    if pvt.fix_type == 0:
        return 0
    if fix_ok and pvt.fix_type in (3, 4):
        return 3
    if fix_ok and pvt.fix_type == 2:
        return 2
    return 1


def capture_ticks(data: bytes, lib: UbxLibrary, integrity_max_age_s: float = 2.0) -> CaptureResult:
    ticks: list[Tick] = []
    itow0 = None
    last_itow = None
    weeks = 0
    spoof = jam = None
    spoof_ms = jam_ms = None
    for cls, mid, dec, _ in lib.frames(data):
        if dec is None:
            continue
        if (cls, mid) == (UBX_CLASS_NAV, UBX_ID_NAV_STATUS):
            spoof, spoof_ms = int(dec.spoof_state), int(dec.itow_ms)
        elif (cls, mid) == (UBX_CLASS_MON, UBX_ID_MON_RF):
            states = [int(dec.blocks[i].jamming_state) for i in range(dec.n_blocks)]
            jam = max(states) if states else None
            jam_ms = last_itow  # MON-RF carries no time of week
        elif (cls, mid) == (UBX_CLASS_NAV, UBX_ID_NAV_PVT):
            itow = int(dec.itow_ms)
            if last_itow is not None and itow < last_itow - WEEK_MS // 2:
                weeks += 1
            last_itow = itow
            abs_ms = itow + weeks * WEEK_MS
            if itow0 is None:
                itow0 = abs_ms
            fix = _effective_fix(dec)
            t = Tick(t_s=round((abs_ms - itow0) / 1000.0, 3), fix_type=fix,
                     num_sv=int(dec.num_sv), rx_age_s=0.0)
            if fix >= 2:
                t.rx_lat_deg = round(dec.lat_1e7deg * 1e-7, 7)
                t.rx_lon_deg = round(dec.lon_1e7deg * 1e-7, 7)
                t.rx_alt_m = round(dec.hmsl_mm * 1e-3, 3)
                t.rx_h_acc_m = round(dec.h_acc_mm * 1e-3, 3)
            limit = integrity_max_age_s * 1000
            if spoof is not None and spoof_ms is not None and 0 <= itow - spoof_ms <= limit:
                t.spoof_state = spoof
            if jam is not None and jam_ms is not None and 0 <= itow - jam_ms <= limit:
                t.jam_state = jam
            ticks.append(t)
    return CaptureResult(ticks, dict(lib.last_stats))


def read_capture(path: str | Path, lib: UbxLibrary | None = None) -> CaptureResult:
    return capture_ticks(Path(path).read_bytes(), lib or UbxLibrary())
