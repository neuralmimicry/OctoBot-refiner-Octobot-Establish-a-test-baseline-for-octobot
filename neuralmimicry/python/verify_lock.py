"""Fail unless every package of a hash-pinned lock file is installed at exactly
the locked version, from the environment itself and not from a shadowing path.

Usage: python verify_lock.py LOCK [module-to-import ...]
"""
import importlib
import importlib.metadata
import re
import sys
import sysconfig


def locked_versions(path: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as lock:
        pins = re.findall(r"^([A-Za-z0-9._-]+)==(\S+)", lock.read(), re.MULTILINE)
    if not pins:
        raise SystemExit(f"{path}: no pinned package found")
    return dict(pins)


def main(lock_path: str, modules: list[str]) -> None:
    purelib = sysconfig.get_path("purelib")
    problems = []
    pins = locked_versions(lock_path)
    for name, version in pins.items():
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            problems.append(f"{name}: not installed, locked {version}")
            continue
        if distribution.version != version:
            problems.append(f"{name}: installed {distribution.version}, locked {version}")
        location = str(distribution.locate_file(""))
        if location.rstrip("/") != purelib.rstrip("/"):
            problems.append(f"{name}: loaded from {location}, expected {purelib}")
    if problems:
        raise SystemExit("\n".join(problems))
    for module in modules:
        importlib.import_module(module)
    print(f"{len(pins)} locked packages verified, {len(modules)} modules imported")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
