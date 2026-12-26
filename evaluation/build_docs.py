"""Compatibility entry point; implementation lives in evaluation.utils.build_docs."""
from evaluation.utils.build_docs import *  # noqa: F401,F403

if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.utils.build_docs", run_name="__main__")
