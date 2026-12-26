"""Compatibility entry point; implementation lives in evaluation.evaluators.benchmark."""
from evaluation.evaluators.benchmark import *  # noqa: F401,F403

if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.evaluators.benchmark", run_name="__main__")
