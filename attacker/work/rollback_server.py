"""Chapter 16: plays a compromised TaskHub server that offers an OLD, genuinely signed CLI as an update.

    python rollback_server.py <directory with the old wheel and its .sigstore.json> <cert> <key>
"""
import http.server
import json
import os
import ssl
import sys

DIRECTORY, CERT, KEY = sys.argv[1:4]
OLD_WHEEL = next(f for f in os.listdir(DIRECTORY) if f.endswith(".whl"))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def do_GET(self):
        if self.path == "/api/client/latest":                 # "a much newer version is available"
            body = json.dumps({"version": "9.9.9",
                               "url": f"https://localhost:8443/{OLD_WHEEL}"}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        else:
            super().do_GET()                                   # the old wheel and its real signature


server = http.server.HTTPServer(("127.0.0.1", 8443), Handler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(CERT, KEY)
server.socket = context.wrap_socket(server.socket, server_side=True)
print(f"offering {OLD_WHEEL} as version 9.9.9 on https://localhost:8443")
server.serve_forever()
