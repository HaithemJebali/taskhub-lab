#!/bin/sh
# Creates the SBOMs of a TaskHub release (Chapter 15). Needs syft on the PATH.
#   sbom/make-sbom.sh 1.7.0   ->  sbom/out/taskhub-api-1.7.0.cdx.json, sbom/out/taskhub-cli-1.7.0.cdx.json
set -eu
export SYFT_FILE_METADATA_SELECTION=none     # packages only, not every file in the image
export SYFT_CHECK_FOR_APP_UPDATE=false     # no calls home (Chapter 14)
version=${1:?usage: make-sbom.sh <version>}
mkdir -p sbom/out
# what customers run: the container image, with every package in it - Python and Debian
syft scan "docker:taskhub-api:$version" -q --source-name taskhub-api --source-version "$version" \
     -o "cyclonedx-json=sbom/out/taskhub-api-$version.cdx.json"
# what customers install on their machines: the CLI with the dependencies pip resolves today
venv=$(mktemp -d)
python3 -m venv "$venv" && "$venv/bin/pip" install -q ./cli && "$venv/bin/pip" uninstall -q --yes pip
syft scan "dir:$venv" -q --source-name taskhub-cli --source-version "$version" \
     -o "cyclonedx-json=sbom/out/taskhub-cli-$version.cdx.json"
rm -rf "$venv"
ls -l sbom/out/*-"$version".cdx.json
