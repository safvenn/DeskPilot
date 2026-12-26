"""Compatibility entry point for evaluation.integrations.experiment."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("evaluation.integrations.experiment", run_name="__main__")
else:
    from evaluation.integrations.experiment import *  # noqa: F401,F403
