"""Reject staged credentials and executed notebooks without displaying their contents."""
import json
import os
from pathlib import PurePosixPath
import re
import subprocess
import sys


CREDENTIAL = re.compile(
    rb"gsk_[A-Za-z0-9_-]{30,}|"
    rb"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|"
    rb"sb_secret_[A-Za-z0-9_-]{20,}"
)


def check_file(name, data):
    path = PurePosixPath(name)
    if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
        return False
    if CREDENTIAL.search(data):
        return False
    if path.suffix == ".ipynb":
        try:
            notebook = json.loads(data)
            return all(not cell.get("outputs") for cell in notebook["cells"])
        except (ValueError, TypeError, KeyError, AttributeError):
            return False
    return True


def main():
    paths = subprocess.check_output([
        "git", "diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z",
    ]).split(b"\0")
    for path in filter(None, paths):
        name = os.fsdecode(path)
        data = subprocess.check_output(["git", "show", ":" + name])
        if not check_file(name, data):
            print("Commit blocked. Remove staged credentials, private environment files "
                  "and notebook outputs before committing.", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
