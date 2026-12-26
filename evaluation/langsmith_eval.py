"""Preserve the existing Northstar LangSmith experiment entry point."""
import runpy

if __name__ == "__main__":
    runpy.run_module("evaluation.experiment", run_name="__main__")
