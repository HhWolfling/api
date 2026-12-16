"""Read Bitcoin OP_RETURN data without executing script instructions."""

from binascii import Error, unhexlify


def decode_op_return(script_hex: str) -> bytes | None:
    """Concatenate all pushes. Empty data is valid and any malformed push fails."""
    if not isinstance(script_hex, str):
        return None
    try:
        script = unhexlify(script_hex)
    except (Error, ValueError):
        return None
    if not script.startswith(b"\x6a"):
        return None

    data = bytearray()
    pos = 1
    while pos < len(script):
        opcode = script[pos]
        pos += 1
        if opcode <= 75:  # Includes OP_0 (empty vector).
            size = opcode
        elif opcode in (0x4C, 0x4D, 0x4E):
            width = {0x4C: 1, 0x4D: 2, 0x4E: 4}[opcode]
            if pos + width > len(script):
                return None
            size = int.from_bytes(script[pos:pos + width], "little")
            pos += width
        elif opcode == 0x4F or 0x51 <= opcode <= 0x60:
            # OP_1NEGATE and OP_1 through OP_16 push encoded script numbers.
            data.append(0x81 if opcode == 0x4F else opcode - 0x50)
            continue
        else:
            return None
        if pos + size > len(script):
            return None
        data.extend(script[pos:pos + size])
        pos += size
    return bytes(data)


def matching_terms(data: bytes, terms: tuple[str, ...]) -> list[str]:
    """Return unique literal UTF-8 matches in input order and original spelling."""
    try:
        text = data.decode("utf-8").casefold()
    except UnicodeDecodeError:
        return []
    matches = {}
    for term in terms:
        folded = term.casefold()
        if folded and folded in text:
            matches.setdefault(folded, term)
    return list(matches.values())
