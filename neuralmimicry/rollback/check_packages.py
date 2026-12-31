"""Do the packages baked into the rollback image load on this architecture?

Usage, inside the image: python check_packages.py MACHINE COUNT
Checks the number of packages, loads every compiled module among them, and
makes sure that the ones OctoBot asks for come from the baked directory.
"""
import importlib
import importlib.metadata
import importlib.machinery
import pathlib
import platform
import sys

BAKED = pathlib.Path("/opt/octobot-python")


def compiled_modules():
    for file in sorted(BAKED.rglob("*.so")):
        name = file.name.split(".")[0]
        if not any(file.name == name + suffix for suffix in importlib.machinery.EXTENSION_SUFFIXES):
            raise SystemExit(f"{file} is not built for this Python on {platform.machine()}")
        yield ".".join((*file.relative_to(BAKED).parent.parts, name))


def main(machine, count):
    assert platform.machine() == machine, f"runs on {platform.machine()}, expected {machine}"
    packages = list(importlib.metadata.distributions(path=[str(BAKED)]))
    assert len(packages) == int(count), f"{len(packages)} packages, the lock file has {count}"
    compiled = list(compiled_modules())
    assert compiled, "no compiled module found"
    for name in compiled:
        importlib.import_module(name)
    for name in ("langchain_openai", "openai", "websockets"):
        module = importlib.import_module(name)
        assert pathlib.Path(module.__file__).is_relative_to(BAKED), module.__file__
    print(f"{machine}: {len(packages)} packages, {len(compiled)} compiled modules load from the image")


if __name__ == "__main__":
    main(*sys.argv[1:])
