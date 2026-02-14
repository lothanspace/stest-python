# STest for Python

A Python port of the [F Prime STest](https://github.com/fprime-community/stest) C++ framework for **scenario-based testing**, with native **pytest integration** for CI pipelines.

## Install

```bash
pip install -e .
```

## Quick Start

### 1. Define rules

```python
from stest import Rule, Random

class AllocateBuffer(Rule[MyState]):
    def __init__(self):
        super().__init__("AllocateBuffer")

    def precondition(self, state):
        return state.buffers_available > 0

    def action(self, state):
        buf = state.allocator.allocate()
        assert buf is not None
        state.buffers_available -= 1
```

### 2. Compose into scenarios

```python
from stest import RandomScenario, RuleSequenceScenario, SequenceScenario

# Deterministic: fixed rule sequence
setup = RuleSequenceScenario("setup", [AllocateBuffer(), AllocateBuffer()])

# Random: 1000 steps picking from all rules
stress = RandomScenario("stress", all_rules(), num_steps=1000)

# Composed: setup → stress → check
full_test = SequenceScenario("full", [setup, stress, CheckInvariant()])
```

### 3. Run with pytest

```python
def test_my_component():
    state = MyState.create()
    scenario = RandomScenario("test", all_rules(), num_steps=1000)
    scenario.run(state)  # assertions happen inside rule actions
```

## pytest CLI Options

```bash
# Standard run — seed auto-generated from system time
pytest tests/ -v

# Replay a specific seed (printed in output and CI artifacts)
pytest tests/ -v --stest-seed=1497080593

# Trace every rule application
pytest tests/ -v --stest-show-rules -s

# JUnit XML for CI (GitHub Actions, Jenkins, etc.)
pytest tests/ -v --junitxml=results.xml

# Custom seed file directory
pytest tests/ --stest-seed-dir=./build
```

## CI Integration

The pytest header always prints:

```
stest seed: 1497080593
stest replay: pytest --stest-seed=1497080593
```

On failure, each test report includes the replay command. The GitHub Actions workflow (`.github/workflows/ci.yml`) shows the full pattern: run tests, upload `seed-history` as artifact, print replay command on failure.

### Seed Management

Exactly like the C++ version:

| Mechanism | Description |
|---|---|
| `--stest-seed=N` | Fix seed via CLI (highest priority) |
| `seed` file | Fix seed via file in seed-dir |
| System time | Default: auto-generate from time |
| `seed-history` | Append-only log of all seeds used |
| Replay | `pytest --stest-seed=$(tail -n 1 seed-history)` |

## Available Scenarios

| Scenario | What it does |
|---|---|
| `RuleSequenceScenario` | Fixed sequence of rules |
| `RandomScenario` | Randomly pick applicable rules for N steps |
| `RepeatedRuleScenario` | Apply one rule N times |
| `ConditionalScenario` | Run while a condition holds |
| `SequenceScenario` | Run scenarios in order |
| `SelectedScenario` | Randomly pick one scenario |
| `InterleavedScenario` | Randomly interleave multiple scenarios |
| `IteratedScenario` | Iterate over a list of scenarios |
| `ConditionalIteratedScenario` | Iterate while condition holds |
| `BoundedIteratedScenario` | Iterate with fixed bound |
| `BoundedScenario` | Random rules with fixed step limit |
| `RandomlyBoundedScenario` | Random rules with random step limit |

## Project Structure

```
stest/
├── stest/                  # The framework
│   ├── __init__.py
│   ├── rule.py             # Rule base class
│   ├── scenario.py         # All scenario types
│   ├── random.py           # Seed management
│   ├── pick.py             # Random value utilities
│   └── pytest_plugin.py    # pytest integration
├── tests/                  # Example tests
│   ├── conftest.py
│   ├── rules_buffer_allocator.py   # Reusable rules
│   └── test_buffer_allocator.py    # Scenario compositions
├── .github/workflows/ci.yml
└── pyproject.toml
```
