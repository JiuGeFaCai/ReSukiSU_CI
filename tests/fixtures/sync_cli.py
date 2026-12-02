#!/usr/bin/env python3
"""Offline gh and curl stubs. Every request must have an explicit response."""

import io
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlencode
import zipfile

args = sys.argv[1:]
is_curl = Path(sys.argv[0]).name == "curl"
state_file = Path(os.environ["MANAGER_SYNC_TEST_STATE"])
state = json.loads(state_file.read_text())
state["calls"].append(args)
if is_curl:
    key = args[-1]
    params = [
        tuple(args[index + 1].split("=", 1))
        for index, arg in enumerate(args) if arg == "--data-urlencode"
    ]
    if params:
        key += "?" + urlencode(params)
elif args[0] == "api":
    key = next(arg for arg in args if arg.startswith("repos/") or arg == "graphql")
else:
    key = " ".join(args[:3])
responses = state["routes"].get(key, [])
if not responses:
    state_file.write_text(json.dumps(state))
    sys.exit("Unexpected sync request: " + repr(args))
response = responses.pop(0)
state_file.write_text(json.dumps(state))

status = response.get("status", 200)
if "--include" in args:
    sys.stdout.write(f"HTTP/2.0 {status} Test\r\nContent-Type: application/json\r\n\r\n")
    sys.stdout.flush()
destination = sys.stdout.buffer
if is_curl and "--output" in args:
    destination = Path(args[args.index("--output") + 1]).open("wb")
if "zip" in response:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in response["zip"].items():
            archive.writestr(name, content)
    destination.write(output.getvalue())
elif "pages" in response or "json" in response:
    pages = response.get("pages", [response.get("json")])
    if "--paginate" not in args:
        pages = pages[:1]
    for page in pages:
        if "--jq" in args:
            query = args[args.index("--jq") + 1]
            result = subprocess.run(["jq", "-r", query], input=json.dumps(page), text=True)
            if result.returncode:
                sys.exit(result.returncode)
        else:
            destination.write((json.dumps(page) + "\n").encode())
else:
    destination.write(response.get("stdout", "").encode())
if destination is not sys.stdout.buffer:
    destination.close()
if is_curl and "--write-out" in args:
    sys.stdout.write(str(status))
if response.get("stderr"):
    print(response["stderr"], file=sys.stderr)
fail_http = not is_curl or "--fail" in args
sys.exit(response.get("exit", 1 if fail_http and status >= 400 else 0))
