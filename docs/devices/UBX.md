# UBX protocol

**Sources:** u-blox, *u-blox 8 / u-blox M8 Receiver Description including
Protocol Specification* (UBX-13003221), and the interface descriptions of
later generations (M9, F9, M10), which keep these layouts. **Second-engineer
cross-check: not yet done**, and **no capture from a physical receiver has
been decoded yet** ([open items 2 and 4](../VERIFICATION.md#not-yet-verified)).

## Frame

```
0xB5 0x62 | class | id | length (u16 LE) | payload | CK_A | CK_B
```

The checksum is an 8-bit Fletcher sum over class, id, length and payload. Two
frames that u-blox publishes are pinned in the tests:

- `B5 62 05 01 02 00 06 00 0E 37`: ACK-ACK for CFG-PRT
- `B5 62 01 07 00 00 08 19`: poll request for NAV-PVT

## Parser behaviour

- Scans for 0xB5 0x62 and discards everything else, counting it.
- Rejects a header announcing more than `UBX_MAX_PAYLOAD` (default 1024)
  bytes and resumes one byte later.
- On a checksum failure, discards **only the sync byte** and rescans. A
  genuine frame that starts inside a corrupted one is still found.
- Holds an incomplete frame until more bytes arrive. Never allocates.
- Counters: `frames`, `checksum_errors`, `length_errors`, `bytes_discarded`.
  Invariant, asserted on every fuzz input: bytes in frames + discarded +
  pending = bytes written.

## Messages decoded

All multi-byte fields are little-endian.

**NAV-PVT (0x01 0x07), 92 bytes.** The 84-byte layout of protocol versions
before 15 is rejected as invalid.

| Off | Field | Type | Unit |
|---|---|---|---|
| 0 | iTOW | U4 | ms |
| 4 | year, month, day, hour, min, sec | U2, U1 ×5 | |
| 11 | valid | X1 | bit 0 date, 1 time, 2 fully resolved |
| 12 | tAcc | U4 | ns |
| 16 | nano | I4 | ns |
| 20 | fixType | U1 | 0 none … 3 3D, 4 GNSS+DR, 5 time only |
| 21 | flags | X1 | bit 0 gnssFixOK |
| 22 | flags2 | X1 | |
| 23 | numSV | U1 | |
| 24, 28 | lon, lat | I4 | 1e−7 ° |
| 32, 36 | height, hMSL | I4 | mm |
| 40, 44 | hAcc, vAcc | U4 | mm |
| 48, 52, 56 | velN, velE, velD | I4 | mm/s |
| 60 | gSpeed | I4 | mm/s |
| 64 | headMot | I4 | 1e−5 ° |
| 68 | sAcc | U4 | mm/s |
| 72 | headAcc | U4 | 1e−5 ° |
| 76 | pDOP | U2 | 0.01 |
| 78 | flags3 | X2 | bit 0 invalidLlh |
| 80 | reserved | 4 bytes | |
| 84 | headVeh | I4 | 1e−5 ° |
| 88 | magDec | I2 | 1e−2 ° |
| 90 | magAcc | U2 | 1e−2 ° |

`ubx_nav_pvt_fix_ok()` requires gnssFixOK set **and** invalidLlh clear.

**NAV-STATUS (0x01 0x03), 16 bytes:** iTOW U4 @0, gpsFix U1 @4, flags X1 @5,
fixStat X1 @6, flags2 X1 @7, ttff U4 @8, msss U4 @12. Spoofing-detection
state is flags2 bits 4:3: 0 unknown or deactivated, 1 none, 2 indicated,
3 multiple indications.

**MON-RF (0x0A 0x38), 4 + 24·nBlocks bytes:** version U1 @0, nBlocks U1 @1.
Then per block: blockId U1 @0, flags X1 @1 (bits 1:0 jammingState: 0 unknown,
1 ok, 2 warning, 3 critical), antStatus U1 @2, antPower U1 @3, postStatus X4
@4, reserved @8, noisePerMS U2 @12, agcCnt U2 @14, jamInd U1 @16, ofsI I1
@17, magI U1 @18, ofsQ I1 @19, magQ U1 @20, reserved @21. A length that
disagrees with nBlocks is invalid. More than `UBX_MON_RF_MAX_BLOCKS` (4) is
refused, never written out of bounds.

**ACK-ACK (0x05 0x01) and ACK-NAK (0x05 0x00), 2 bytes:** class and id of the
acknowledged message.

## Receiver support

NAV-STATUS spoofDetState and MON-RF are generation- and firmware-dependent.
A receiver that does not support spoofing detection reports state 0
(unknown). Treat that as "no information", never as "no spoofing".
