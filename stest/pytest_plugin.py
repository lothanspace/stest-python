"""
STest pytest plugin.

Provides:
  - --stest-seed CLI option for reproducible runs in CI
  - --stest-show-rules CLI flag to trace rule applications
  - @pytest.mark.scenario marker for scenario tests
  - `stest_seed` fixture for per-test seed access
  - `stest_rng` fixture for the seeded Random instance
  - Automatic seed reporting in test output and JUnit XML
"""

import os
import time
import pytest
from stest.random import Random
from stest.scenario import Scenario


def pytest_addoption(parser):
    group = parser.getgroup("stest", "Scenario-based testing (STest)")
    group.addoption(
        "--stest-seed",
        action="store",
        default=None,
        type=int,
        help="Fixed random seed for STest scenarios. "
        "If not set, uses system time (logged for replay).",
    )
    group.addoption(
        "--stest-show-rules",
        action="store_true",
        default=False,
        help="Print each rule application during scenario execution.",
    )
    group.addoption(
        "--stest-seed-dir",
        action="store",
        default=".",
        help="Directory for seed/seed-history files (default: cwd).",
    )


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "scenario(steps=100): mark a test as a scenario-based test with configurable step count",
    )
    config.addinivalue_line(
        "markers",
        "stest_seed(value): override the random seed for a specific test",
    )


def pytest_sessionstart(session):
    """Initialize STest random seed at session start."""
    config = session.config
    seed_val = config.getoption("--stest-seed", default=None)
    seed_dir = config.getoption("--stest-seed-dir", default=".")

    if seed_val is not None:
        os.makedirs(seed_dir, exist_ok=True)
        seed_file = os.path.join(seed_dir, "seed")
        with open(seed_file, "w") as f:
            f.write(str(seed_val))
        actual_seed = Random.seed(seed_dir)
        os.remove(seed_file)
    else:
        os.makedirs(seed_dir, exist_ok=True)
        actual_seed = Random.seed(seed_dir)

    config._stest_seed = actual_seed

    # Set global show-rules if CLI flag is set
    if config.getoption("--stest-show-rules", default=False):
        Scenario.set_global_show_rules(True)


@pytest.fixture
def stest_seed(request) -> int:
    """Fixture: returns the current STest seed value."""
    return request.config._stest_seed


@pytest.fixture
def stest_rng():
    """Fixture: returns the seeded Random instance for direct use."""
    return Random.get_rng()


@pytest.fixture
def show_rules(request) -> bool:
    """Fixture: whether to show rule applications."""
    return request.config.getoption("--stest-show-rules")


def pytest_report_header(config):
    """Add STest seed info to the pytest header."""
    seed = getattr(config, "_stest_seed", None)
    if seed is not None:
        return [
            f"stest seed: {seed}",
            f"stest replay: pytest --stest-seed={seed}",
        ]


def pytest_runtest_makereport(item, call):
    """Attach seed info to test reports for JUnit XML / CI visibility."""
    if call.when == "call" and call.excinfo is not None:
        seed = getattr(item.config, "_stest_seed", "unknown")
        # Append replay command to the failure message
        item.add_report_section(
            "call",
            "stest-replay",
            f"To replay this failure: pytest --stest-seed={seed} {item.nodeid}",
        )
