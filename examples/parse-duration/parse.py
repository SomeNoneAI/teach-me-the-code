import re

UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def parse_duration(text):
    if not text or not text.strip():
        raise ValueError("empty duration")
    if not re.fullmatch(r"(\d+[smhd])+", text.strip()):
        raise ValueError(f"bad duration: {text!r}")
    total = 0
    for num, unit in scan(text):
        total += num * UNITS[unit]
    return total


def scan(text):
    for match in re.finditer(r"(\d+)([smhd])", text):
        yield int(match.group(1)), match.group(2)
