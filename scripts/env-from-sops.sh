#!/bin/sh
# Decrypts the lab secrets into .env for Docker Compose. Needs your age key in ~/.config/sops/age/keys.txt.
set -eu
umask 077
sops decrypt secrets/lab.sops.env > .env
echo "LAB_GID=$(id -g)" >> .env              # for group_add in compose.yaml (Chapter 11)
echo "wrote .env ($(grep -c = .env) values)"
