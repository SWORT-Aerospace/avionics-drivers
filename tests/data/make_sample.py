#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Generate tests/data/sample.ubx and the JSON Lines ubxdump must print for it.

The expected output is computed here from the values this script encodes,
not by running ubxdump, so the golden test checks the C decoders and
formatting against an independent statement of what the frames contain.

The capture mixes what a real serial link delivers: leading noise, decoded
messages, a message type ubxdump does not decode, a frame with a corrupted
checksum, a header announcing an impossible length, and a truncated tail.

    python3 tests/data/make_sample.py tests/data
"""

import json
import struct
import sys
from pathlib import Path


def frame(cls: int, mid: int, payload: bytes) -> bytes:
    body = struct.pack("<BBH", cls, mid, len(payload)) + payload
    a = b = 0
    for x in body:
        a = (a + x) & 0xFF
        b = (b + a) & 0xFF
    return b"\xb5\x62" + body + bytes([a, b])


def nav_pvt(itow, fix, flags, nsv, lon, lat, hmsl, hacc, vacc, vn, ve, vd, pdop, flags3=0):
    p = bytearray(92)
    struct.pack_into("<IHBBBBBB", p, 0, itow, 2026, 11, 29, 14, 30, 59, 0x07)
    struct.pack_into("<IiBBBB", p, 12, 25, -123456, fix, flags, 0xE0, nsv)
    struct.pack_into("<iiiiII", p, 24, lon, lat, hmsl - 21700, hmsl, hacc, vacc)
    struct.pack_into("<iiiiiIIHH", p, 48, vn, ve, vd, 10749, 34764000, 210, 512000, pdop, flags3)
    struct.pack_into("<ihH", p, 84, -500000, -1530, 250)
    line = (
        '{"msg":"NAV-PVT","itow_ms":%d,"fix_type":%d,"fix_ok":%s,"num_sv":%d,'
        '"lat_deg":%.7f,"lon_deg":%.7f,"hmsl_m":%.3f,"h_acc_m":%.3f,"v_acc_m":%.3f,'
        '"vel_n_m_s":%.3f,"vel_e_m_s":%.3f,"vel_d_m_s":%.3f,"p_dop":%.2f}'
        % (itow, fix, "true" if (flags & 1) and not (flags3 & 1) else "false", nsv,
           lat * 1e-7, lon * 1e-7, hmsl * 1e-3, hacc * 1e-3, vacc * 1e-3,
           vn * 1e-3, ve * 1e-3, vd * 1e-3, pdop * 0.01)
    )
    return frame(0x01, 0x07, bytes(p)), line


def nav_status(itow, gps_fix, flags, spoof):
    p = struct.pack("<IBBBBII", itow, gps_fix, flags, 0x00, 0xC2 | (spoof << 3), 28500, 912345)
    name = ["unknown", "none", "indicated", "multiple"][spoof]
    line = ('{"msg":"NAV-STATUS","itow_ms":%d,"gps_fix":%d,"fix_ok":%s,"spoof_state":"%s"}'
            % (itow, gps_fix, "true" if flags & 1 else "false", name))
    return frame(0x01, 0x03, p), line


def mon_rf(blocks):
    p = bytearray(struct.pack("<BBH", 0, len(blocks), 0))
    parts = []
    for bid, jam, jam_ind, agc, noise, ant in blocks:
        p += struct.pack("<BBBBI4sHHBbBbB3s", bid, 0xFC | jam, ant, 1, 0, b"\x55" * 4, noise, agc,
                         jam_ind, -2, 150, 3, 140, b"\x00" * 3)
        parts.append('{"block_id":%d,"jamming_state":"%s","jam_ind":%d,"agc_cnt":%d,'
                     '"noise_per_ms":%d,"ant_status":%d}'
                     % (bid, ["unknown", "ok", "warning", "critical"][jam], jam_ind, agc, noise,
                        ant))
    return frame(0x0A, 0x38, bytes(p)), '{"msg":"MON-RF","blocks":[%s]}' % ",".join(parts)


def main(out_dir: Path) -> None:
    data = bytearray()
    lines = []
    stats = {"frames": 0, "checksum_errors": 0, "length_errors": 0, "bytes_discarded": 0}

    def emit(fl):
        data.extend(fl[0])
        lines.append(fl[1])
        stats["frames"] += 1

    def noise(b: bytes):
        data.extend(b)
        stats["bytes_discarded"] += len(b)

    noise(b"\x00\x13\x37$GNGGA,,,,,,0,00,99.99,,,,,,*56\r\n")
    emit(nav_pvt(345600000, 3, 0x01, 17, -1227417000, 455891000, 53200, 1200, 1900, 10500, -2300,
                 -150, 132))
    emit(nav_status(345600000, 3, 0x0D, 1))
    emit(mon_rf([(0, 1, 12, 2600, 81, 2), (1, 1, 9, 2710, 79, 2)]))
    emit((frame(0x05, 0x01, b"\x06\x8a"), '{"msg":"ACK-ACK","cls":6,"id":138}'))
    emit((frame(0x0A, 0x09, bytes(60)), '{"msg":"UBX","cls":10,"id":9,"len":60}'))

    # A NAV-PVT with one payload byte flipped: rejected on checksum.
    bad, _ = nav_pvt(345601000, 3, 0x01, 17, -1227417000, 455891000, 53200, 1200, 1900, 0, 0, 0, 132)
    bad = bytearray(bad)
    bad[40] ^= 0x01
    noise(bytes(bad))
    stats["checksum_errors"] += 1

    # A header announcing a payload larger than the parser accepts.
    noise(b"\xb5\x62\x02\x15\xff\x7f")
    stats["length_errors"] += 1

    # The receiver now reports spoofing and RF jamming, and a degraded fix.
    emit(nav_status(345602000, 3, 0x0D, 2))
    emit(mon_rf([(0, 3, 201, 410, 140, 2), (1, 2, 95, 980, 120, 2)]))
    emit(nav_pvt(345602000, 3, 0x01, 6, -1227400000, 455900000, 61800, 18500, 31000, 25000, 9000,
                 -4000, 655, flags3=0x0001))
    emit((frame(0x05, 0x00, b"\x06\x8a"), '{"msg":"ACK-NAK","cls":6,"id":138}'))

    # A NAV-PVT of the wrong length: the frame is valid UBX, the decode fails.
    emit((frame(0x01, 0x07, bytes(84)),
          '{"msg":"UBX","cls":1,"id":7,"len":84,"error":"invalid data"}'))

    # Truncated tail: a frame the capture ended in the middle of.
    tail, _ = nav_pvt(345603000, 3, 0x01, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    data.extend(tail[:30])
    pending = 30

    lines.append(json.dumps({**stats, "bytes_pending": pending}, separators=(",", ":"))
                 .replace('{"frames"', '{"msg":"stats","frames"'))
    (out_dir / "sample.ubx").write_bytes(bytes(data))
    (out_dir / "sample.jsonl").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "tests/data"))
