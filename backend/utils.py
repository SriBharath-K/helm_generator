from typing import Optional
import re

class ValidationError(Exception):
    def __init__(self, message: str, field: str, hint: Optional[str] = None):
        self.message = message
        self.field = field
        self.hint = hint

MEM_RE = re.compile(r"^(\d+)(Mi|Gi)$")
CPU_RE = re.compile(r"^(\d+(?:\.\d+)?)(m)?$")


def parse_memory_to_mi(value: str) -> Optional[int]:
    m = MEM_RE.match(str(value))
    if not m:
        return None
    num, unit = m.groups()
    num = int(num)
    if unit == 'Mi':
        return num
    return num * 1024


def parse_cpu_to_mcpu(value: str) -> Optional[int]:
    m = CPU_RE.match(str(value))
    if not m:
        return None
    num, mil = m.groups()
    if mil == 'm' or '.' in num:
        val = float(num)
        if mil == 'm':
            return int(val)
        return int(val * 1000)
    return int(float(num) * 1000)
