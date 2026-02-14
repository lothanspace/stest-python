"""
Random number generation with seed management for reproducible tests.

Mirrors the C++ STest::Random class behavior:
- Seeds from system time by default
- Reads from a `seed` file if present
- Writes to `seed-history` for replay
- Reports how seed was chosen
"""

import os
import random
import time
from pathlib import Path
from typing import Optional


class Random:
    """Manages random number generation with reproducible seeding."""

    _seed_value: Optional[int] = None
    _seed_source: Optional[str] = None
    _rng: random.Random = random.Random()

    @classmethod
    def seed(cls, directory: str = ".") -> int:
        """
        Seed the random number generator.

        If a file named 'seed' exists in `directory`, reads the seed from it.
        Otherwise, uses the current system time.

        Writes the chosen seed to 'seed-history' in `directory`.

        Args:
            directory: Directory to look for seed/seed-history files.

        Returns:
            The seed value used.
        """
        seed_file = Path(directory) / "seed"
        history_file = Path(directory) / "seed-history"

        if seed_file.exists():
            cls._seed_value = int(seed_file.read_text().strip())
            cls._seed_source = f"read from {seed_file}"
        else:
            cls._seed_value = int(time.time() * 1000) & 0xFFFFFFFF
            cls._seed_source = "generated from system time"

        cls._rng = random.Random(cls._seed_value)

        # Append to history
        with open(history_file, "a") as f:
            f.write(f"{cls._seed_value}\n")

        print(f"[STest] Random seed = {cls._seed_value} ({cls._seed_source})")
        return cls._seed_value

    @classmethod
    def get_rng(cls) -> random.Random:
        """Get the seeded Random instance."""
        if cls._seed_value is None:
            cls.seed()
        return cls._rng

    @classmethod
    def in_range(cls, low: int, high: int) -> int:
        """Return a random integer in [low, high] inclusive."""
        return cls.get_rng().randint(low, high)

    @classmethod
    def random_float(cls) -> float:
        """Return a random float in [0.0, 1.0)."""
        return cls.get_rng().random()
