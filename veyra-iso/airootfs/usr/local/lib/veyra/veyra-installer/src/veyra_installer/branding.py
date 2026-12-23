"""Veyra identity for installed-system release metadata."""
from __future__ import annotations

import re

from .shell import target


def set_os_release_identity() -> None:
    """Keep Arch compatibility while identifying the installed distribution."""
    path = target("/usr/lib/os-release")
    content = path.read_text()
    values = {
        "NAME": '"Veyra OS"',
        "PRETTY_NAME": '"Veyra OS"',
        "ID": "veyra",
        "ID_LIKE": "arch",
        "LOGO": "veyra",
        "ANSI_COLOR": '"38;2;123;174;242"',
    }
    for key, value in values.items():
        line = f"{key}={value}"
        pattern = rf"(?m)^{re.escape(key)}=.*$"
        if re.search(pattern, content):
            content = re.sub(pattern, lambda _: line, content)
        else:
            content += f"\n{line}"
    path.write_text(content.rstrip() + "\n")
