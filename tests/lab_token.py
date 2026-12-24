"""Prints an access token for a lab account: python tests/lab_token.py carol"""
import sys

import test_security

print(test_security.token(*test_security.USERS[sys.argv[1]]).json()["access_token"])
