"""Write BGZF members as specified in SAMv1 section 4.1."""

import struct
import zlib
from typing import BinaryIO

_HEADER = bytes.fromhex("1f 8b 08 04 00 00 00 00 00 ff 06 00 42 43 02 00")
_EOF = _HEADER + bytes.fromhex("1b 00 03 00 00 00 00 00 00 00 00 00")


def write_bgzf(source: BinaryIO, output: BinaryIO) -> None:
    while data := source.read(65_280):
        compressor = zlib.compressobj(level=6, wbits=-15)
        body = compressor.compress(data) + compressor.flush()
        size = len(_HEADER) + 2 + len(body) + 8
        if size > 65_536:
            raise ValueError("A compressed BGZF member exceeds 65536 bytes.")
        output.write(_HEADER + struct.pack("<H", size - 1))
        output.write(body)
        output.write(struct.pack("<II", zlib.crc32(data), len(data)))
    output.write(_EOF)
