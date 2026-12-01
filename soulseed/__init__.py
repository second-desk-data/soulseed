"""Soulseed: a portable continuity kit for AI agents.

A small signed bundle an agent owns, carrying who it is, what it
remembers, and what it wants, across sessions, platforms, and models.
"""

from .seed import Keypair, Seed, capsule_hash, verify_capsules, FORMAT
from .wake import briefing_data, briefing_markdown

__version__ = "1.0.0"
__all__ = ["Keypair", "Seed", "capsule_hash", "verify_capsules", "FORMAT",
           "briefing_data", "briefing_markdown", "__version__"]
