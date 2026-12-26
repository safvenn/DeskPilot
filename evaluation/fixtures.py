"""Compatibility entry point; implementation lives in evaluation.utils.fixtures."""
from evaluation.utils.fixtures import *  # noqa: F401,F403

if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.utils.fixtures", run_name="__main__")
