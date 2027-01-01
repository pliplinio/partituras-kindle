"""Identificadores (`eid`) no formato do MuseScore 4.7."""

from __future__ import annotations

import secrets

_ALFABETO = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def _eid() -> str:
    def parte() -> str:
        n, s = secrets.randbits(63) | 1, ""
        while n:
            s, n = s + _ALFABETO[n & 63], n >> 6
        return s

    return f"{parte()}_{parte()}"
