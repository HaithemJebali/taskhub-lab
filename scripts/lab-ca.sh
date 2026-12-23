#!/bin/sh
# Creates a private CA for the lab and a TLS certificate for TaskHub (localhost and api).
# Output in .secrets/tls/ - never commit it. In production, certificates come from your PKI or ACME.
set -eu
dir=.secrets/tls
mkdir -p "$dir" && chmod 700 .secrets "$dir"
cd "$dir"
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 365 \
    -keyout ca.key -out ca.crt -subj "/CN=TaskHub Lab CA" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
    -keyout server.key -out server.csr -subj "/CN=localhost"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 90 -out server.crt \
    -extfile /dev/stdin <<EXT
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,DNS:api,IP:127.0.0.1
EXT
rm server.csr
chmod 600 ca.key
chmod 640 server.key                # group-readable: the API container joins your group (Chapter 11)
chmod 644 ca.crt server.crt
openssl x509 -in server.crt -noout -subject -ext subjectAltName -enddate
