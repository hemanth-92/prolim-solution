"""Sinks: where finalized records are written."""

from ci_scraper.sinks.base import Sink
from ci_scraper.sinks.jsonl import JsonlSink

__all__ = ["Sink", "JsonlSink"]
