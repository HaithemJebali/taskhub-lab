"""Shared helpers for Nordlicht services."""
import datetime


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)
