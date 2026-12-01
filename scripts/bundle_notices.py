"""Retain license notices shipped with the Python runtime and installed wheels."""
from importlib.metadata import distributions
from pathlib import Path
from shutil import copyfile
import sys


def main():
    output = Path(sys.argv[1]) / "licenses"
    output.mkdir(parents=True, exist_ok=True)
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        python_license = Path(sys.base_prefix) / "LICENSE"
    copyfile(python_license, output / "Python.txt")
    for distribution in distributions():
        for file in distribution.files or ():
            if not file.name.lower().startswith(("license", "licence", "copying", "notice")):
                continue
            if not any(part.endswith(".dist-info") for part in file.parts):
                continue
            source = Path(distribution.locate_file(file))
            if source.is_file():
                destination = output / file
                destination.parent.mkdir(parents=True, exist_ok=True)
                copyfile(source, destination)


if __name__ == "__main__":
    main()
