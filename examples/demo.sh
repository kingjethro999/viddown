#!/bin/sh
# VidDown demo against a LOCAL stub server (no internet, nothing downloaded
# for real beyond localhost). Usage: sh examples/demo.sh
set -eu
python3 - <<'PY'
import subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, ".")
from tests.server_fixture import StubServer
with StubServer() as s, tempfile.TemporaryDirectory() as d:
    def run(*args):
        print("\n$ viddown", " ".join(args))
        subprocess.run([sys.executable, "-m", "viddown", *args], check=False)
    run("-F", s.url("/page.html"))
    run("-P", d, "--no-progress", s.url("/master.m3u8"))
    run("-P", d, "--no-progress", "--all", "--max-downloads", "1", s.url("/page.html"))
    print("\nFiles:", sorted(p.name for p in Path(d).iterdir()))
PY
