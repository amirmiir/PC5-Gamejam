"""Checks the art pipeline: an indexed PNG (like GIMP exports) loads as 8-bit,
its palette can be swapped at runtime, and index 5 works as transparency."""

import io
import struct
import zlib

import pygame

from game import config


def indexed_png(width, height, pixels, palette):
    """Minimal encoder for an 8-bit indexed PNG (color type 3)."""
    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    rows = b"".join(b"\x00" + bytes(pixels[y * width:(y + 1) * width]) for y in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", b"".join(bytes(c) for c in palette))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def test_palette_swap_and_colorkey():
    day = config.PALETTES["day"]
    night = config.PALETTES["night"]
    pixels = [0, 1, 2, 3, 4, 5]  # one pixel per index
    image = pygame.image.load(io.BytesIO(indexed_png(6, 1, pixels, day)), "test.png")

    assert image.get_bitsize() == 8
    assert tuple(image.get_at((2, 0)))[:3] == day[2]

    image.set_palette(night)
    assert tuple(image.get_at((2, 0)))[:3] == night[2]

    image.set_colorkey(config.TRANSPARENT_RGB)
    background = (1, 2, 3)
    target = pygame.Surface((6, 1), depth=32)
    target.fill(background)
    target.blit(image, (0, 0))

    assert tuple(target.get_at((4, 0)))[:3] == night[4]
    assert tuple(target.get_at((5, 0)))[:3] == background
