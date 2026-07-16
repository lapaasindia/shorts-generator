"""Make this checkout importable as ``shorts_generator`` from any folder name.

The repository is also the Python package.  Production containers copy it to
``/app`` and local checkouts are often renamed, so relying on the parent folder
being literally named ``shorts_generator`` makes both entry points fail before
the web server starts.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def ensure_package_alias() -> None:
    if "shorts_generator" in sys.modules:
        return

    root = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location(
        "shorts_generator",
        root / "__init__.py",
        submodule_search_locations=[str(root)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not initialize the shorts_generator package")

    module = importlib.util.module_from_spec(spec)
    sys.modules["shorts_generator"] = module
    spec.loader.exec_module(module)
