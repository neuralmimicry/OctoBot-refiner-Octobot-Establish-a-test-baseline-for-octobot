"""Fail unless the installed Python packages are exactly the listed ones.

Usage: python verify_packages.py LIST [SITE_PACKAGES]
Every package must be there once, at the listed version, and nothing else.
"""
import importlib.metadata
import re
import sys
import sysconfig


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def listed(path: str) -> dict[str, str]:
    pins = {}
    with open(path, encoding="utf-8") as lines:
        for line in filter(None, (text.split("#")[0].strip() for text in lines)):
            name, separator, version = line.partition("==")
            if not separator or not version or normal(name) in pins:
                raise SystemExit(f"{path}: not one exact version per package: {line}")
            pins[normal(name)] = version
    if not pins:
        raise SystemExit(f"{path}: no package found")
    return pins


def main(path: str, directory: str) -> None:
    pins = listed(path)
    installed: dict[str, list[str]] = {}
    for package in importlib.metadata.distributions(path=[directory]):
        installed.setdefault(normal(package.metadata["Name"]), []).append(package.version)
    problems = [
        f"{name}: installed {' and '.join(installed.get(name, ['not']))}, listed {pins.get(name, 'not')}"
        for name in sorted(pins.keys() | installed.keys())
        if installed.get(name) != [pins.get(name)]
    ]
    if problems:
        raise SystemExit("\n".join([f"{len(problems)} packages differ from {path}", *problems]))
    print(f"{len(pins)} packages, all at the listed version, no other one")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else sysconfig.get_path("purelib"))
