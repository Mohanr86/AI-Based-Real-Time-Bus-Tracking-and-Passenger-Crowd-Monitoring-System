"""Verify the APK's first connection and real-time stream without modifying data."""

import argparse
import json
import ssl
from urllib.parse import urlsplit

import httpx
from websockets.sync.client import connect

parser = argparse.ArgumentParser()
parser.add_argument("origin")
parser.add_argument("--ca", help="CA certificate for isolated local TLS tests")
args = parser.parse_args()
url = urlsplit(args.origin)
if (
    url.scheme != "https"
    or not url.hostname
    or url.username is not None
    or url.path not in ("", "/")
    or url.query
    or url.fragment
):
    parser.error("Provide an HTTPS origin without credentials or path")
context = ssl.create_default_context(cafile=args.ca)
response = httpx.get(
    f"https://{url.netloc}/api/v1/buses/live", verify=context, timeout=120
)
response.raise_for_status()
if not isinstance(response.json(), list):
    raise ValueError("The fleet endpoint must return a JSON array")
with connect(
    f"wss://{url.netloc}/ws/buses/live", ssl=context, open_timeout=10
) as stream:
    if not isinstance(json.loads(stream.recv(timeout=10)), list):
        raise ValueError("The live stream must return a JSON array")
print("PASS: HTTPS fleet endpoint and WSS live snapshot")
