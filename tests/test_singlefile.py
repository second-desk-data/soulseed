"""Run the whole Soulseed test battery against the single file build.

The single file soulseed.py is loaded as a module, then lightweight
shims are registered under the package names the test suite imports
(soulseed, soulseed.ed25519, soulseed.seed, soulseed.wake,
soulseed.reflect, soulseed.sealing, soulseed.loop, soulseed.introspect,
soulseed.mcp_server, soulseed.archive), each shim exposing the single
file's own names. The package test module is then imported fresh so
every one of its tests runs against the single file's code, not the
package's.

Run: python3 tests/test_singlefile.py
"""

import importlib
import importlib.util
import os
import sys
import types
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SINGLE = os.path.join(ROOT, "soulseed.py")


def load_single():
    spec = importlib.util.spec_from_file_location("soulseed_single",
                                                  SINGLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install_shims(single):
    names = {name: getattr(single, name) for name in dir(single)
             if not name.startswith("__")}

    def shim(modname, **extra):
        mod = types.ModuleType(modname)
        mod.__dict__.update(names)
        mod.__dict__.update(extra)
        sys.modules[modname] = mod
        return mod

    pkg = shim("soulseed", __path__=[])
    for sub in ("ed25519", "seed", "wake", "reflect", "sealing", "loop",
                "introspect", "mcp_server", "archive"):
        shim("soulseed." + sub)
    return pkg


def main():
    single = load_single()
    install_shims(single)
    sys.path.insert(0, ROOT)
    if "tests.test_soulseed" in sys.modules:
        del sys.modules["tests.test_soulseed"]
    test_mod = importlib.import_module("tests.test_soulseed")
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_mod)
    runner = unittest.TextTestRunner(verbosity=1)
    result = runner.run(suite)
    print("single file battery: %d tests run, %d failures, %d errors"
          % (result.testsRun, len(result.failures), len(result.errors)))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
