"""A strict reader for multipart/form-data, the one body the submit form sends.

The standard library lost its own with `cgi` (Python 3.13). This one reads a whole, already
size-limited body and gives every part back byte for byte: a submitted CSV with CRLF line ends
must be stored with CRLF line ends. It accepts what browsers and curl send and nothing looser:
no preamble, no nested multipart, no transfer encoding, no folded headers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_PARTS = 40
MAX_HEADER_BYTES = 2000

# RFC 2046: 1 to 70 of these, not ending in a space.
BOUNDARY = re.compile(
    r"""multipart/form-data\s*;\s*boundary=("?)([0-9A-Za-z'()+_,\-./:=? ]{1,70})\1\s*""",
    re.I,
)
NAME = re.compile(r'(?:^|;)\s*name="([^"]*)"')
FILENAME = re.compile(r'(?:^|;)\s*filename="([^"]*)"')


class BadRequest(ValueError):
    """The body is not a form this service reads."""


@dataclass(frozen=True)
class Part:
    name: str
    filename: (
        str | None
    )  # None for a plain field; "" for a file input nothing was chosen in
    data: bytes


def parse(content_type: str, body: bytes) -> list[Part]:
    found = BOUNDARY.fullmatch(content_type or "")
    if not found or found.group(2).endswith(" "):
        raise BadRequest("not multipart/form-data with a boundary")
    delimiter = b"\r\n--" + found.group(2).encode("ascii")

    # Every delimiter is preceded by CRLF except the first; give that one its CRLF.
    pieces = (b"\r\n" + body).split(delimiter)
    if len(pieces) < 2 or pieces[0] != b"":
        raise BadRequest("the body does not start with the boundary")
    if not pieces[-1].startswith(b"--") or pieces[-1][2:] not in (b"", b"\r\n"):
        raise BadRequest("the closing boundary is missing")
    if len(pieces) - 2 > MAX_PARTS:
        raise BadRequest("too many parts")

    parts = []
    for piece in pieces[1:-1]:
        if not piece.startswith(b"\r\n"):
            raise BadRequest("garbage after a boundary")
        head, separator, data = piece[2:].partition(b"\r\n\r\n")
        if not separator or len(head) > MAX_HEADER_BYTES:
            raise BadRequest("a part without a proper header")
        try:
            lines = head.decode("utf-8").split("\r\n")
        except UnicodeDecodeError:
            raise BadRequest("a part header that is not UTF-8") from None
        headers = {}
        for line in lines:
            name, colon, value = line.partition(":")
            if not colon or name != name.strip() or not name:
                raise BadRequest("a malformed part header")
            headers[name.lower()] = value.strip()
        if "content-transfer-encoding" in headers:
            raise BadRequest("transfer encodings are not read")
        disposition = headers.get("content-disposition", "")
        kind, _, params = disposition.partition(";")
        field = NAME.search(params)
        if kind.strip().lower() != "form-data" or not field:
            raise BadRequest("a part without a field name")
        filename = FILENAME.search(params)
        parts.append(
            Part(field.group(1), filename.group(1) if filename else None, data)
        )
    return parts
