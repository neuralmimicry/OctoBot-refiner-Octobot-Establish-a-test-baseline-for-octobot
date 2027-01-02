"""Correct ccxt's websocket client in the image's own environment.

Since 3.14.4, aiohttp adds a fixed amount to its size counter for every
websocket message that waits to be read, next to the length of the message, and
stops reading from the connection while this counter is above its limit. When
several messages wait, ccxt takes them out of aiohttp's buffer itself and gives
back their length only. The rest adds up with every burst, and after a few
thousand messages nothing is read any more: no candle, no price, and no ping
from the exchange either, so the exchange ends the connection.

The change is the one made in ccxt itself, reduced to the lines this needs:
  https://github.com/ccxt/ccxt/pull/30877 (commit 5687754d57)
  Copyright (c) 2017 Igor Kroitor, MIT License
octobot-ccxt does not have it yet. The build stops if the installed file is not
the one this was written for: then look whether the new one still needs it.

Usage: python patch_ccxt_stream.py
"""
import hashlib
import pathlib
import py_compile
import sysconfig

CLIENT = "ccxt/async_support/base/ws/client.py"
BEFORE = "3685b71efda0911c83f5f0beaef368f733440ae9cff7ae24814ff4cdbca945f1"
AFTER = "3eaad2a37612f3fcf70acca5b274cc1de1616c5e1e2d5ec43505202b10e750a5"
REPLACEMENTS = (
    (
        "from aiohttp import WSMsgType\n",
        "from aiohttp import WSMsgType\n"
        "try:\n"
        "    # aiohttp >= 3.14.4 charges a fixed overhead per queued message\n"
        "    from aiohttp._websocket.reader_py import MSG_SIZE_OVERHEAD\n"
        "except ImportError:\n"
        "    MSG_SIZE_OVERHEAD = 0\n",
    ),
    (
        "                    size_delta += size\n",
        "                    size_delta += size + MSG_SIZE_OVERHEAD\n",
    ),
)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def patched(source: str) -> str:
    if sha256(source) != BEFORE:
        raise SystemExit(f"{CLIENT}: not the expected file ({sha256(source)})")
    for old, new in REPLACEMENTS:
        if source.count(old) != 1:
            raise SystemExit(f"{CLIENT}: expected exactly once: {old.strip()}")
        source = source.replace(old, new)
    if sha256(source) != AFTER:
        raise SystemExit(f"{CLIENT}: unexpected result ({sha256(source)})")
    return source


def main() -> None:
    path = pathlib.Path(sysconfig.get_path("purelib"), CLIENT)
    path.write_bytes(patched(path.read_bytes().decode("utf-8")).encode("utf-8"))
    # the image is used read-only, so its compiled copy has to be renewed here
    py_compile.compile(str(path), doraise=True)
    print(f"{CLIENT}: corrected")


if __name__ == "__main__":
    main()
