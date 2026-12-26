"""Compatibility entry point for evaluation.targets.graph."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.targets.graph", run_name="__main__")
else:
    from evaluation.targets.graph import *  # noqa: F401,F403
