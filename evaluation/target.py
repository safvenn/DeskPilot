"""Compatibility entry point; implementation lives in evaluation.targets.api."""
from evaluation.targets.api import *  # noqa: F401,F403

if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.targets.api", run_name="__main__")
