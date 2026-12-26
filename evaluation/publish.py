"""Compatibility entry point; implementation lives in evaluation.integrations.publish."""
from evaluation.integrations.publish import *  # noqa: F401,F403

if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.integrations.publish", run_name="__main__")
