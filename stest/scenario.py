"""
Scenario classes for composing rules into tests.

Mirrors all scenario types from the C++ STest framework:

- RuleSequenceScenario: Apply rules in a fixed sequence
- RandomScenario: Randomly pick and apply rules
- RepeatedRuleScenario: Repeat a single rule
- ConditionalScenario: Run a scenario while a condition holds
- SequenceScenario: Run scenarios in sequence
- SelectedScenario: Randomly select one scenario from a set
- InterleavedScenario: Randomly interleave multiple scenarios
- IteratedScenario: Iterate over a collection of scenarios
- ConditionalIteratedScenario: Iterate while condition holds
- BoundedIteratedScenario: Iterate with a fixed bound
- BoundedScenario: Run for a fixed number of steps
- RandomlyBoundedScenario: Run for a random number of steps
"""

from abc import ABC, abstractmethod
from typing import TypeVar, Generic, Callable, Optional
import os
import logging

from stest.rule import Rule
from stest.random import Random

State = TypeVar("State")

logger = logging.getLogger("stest")


class ScenarioStats:
    """Tracks rule application statistics for reporting."""

    def __init__(self):
        self.total_steps: int = 0
        self.rule_counts: dict[str, int] = {}
        self.early_stop: bool = False
        self.early_stop_reason: str = ""

    def record(self, rule_name: str) -> None:
        self.total_steps += 1
        self.rule_counts[rule_name] = self.rule_counts.get(rule_name, 0) + 1

    def summary(self) -> str:
        parts = [f"{self.total_steps} total steps"]
        for name, count in sorted(self.rule_counts.items()):
            parts.append(f"  {name}: {count}")
        if self.early_stop:
            parts.append(f"  (early stop: {self.early_stop_reason})")
        return "\n".join(parts)


class Scenario(ABC, Generic[State]):
    """Abstract base class for all scenarios."""

    _global_show_rules: bool = False

    def __init__(self, name: str):
        self._name = name
        self._show_rules = False
        self.stats = ScenarioStats()

    @classmethod
    def set_global_show_rules(cls, show: bool) -> None:
        """Enable/disable rule tracing globally (used by pytest plugin)."""
        cls._global_show_rules = show

    @property
    def name(self) -> str:
        return self._name

    def set_show_rules(self, show: bool) -> "Scenario[State]":
        """Enable/disable printing of rule applications. Returns self for chaining."""
        self._show_rules = show
        return self

    def _log_rule(self, rule: Rule[State]) -> None:
        """Record and optionally print rule application."""
        self.stats.record(rule.name)
        if self._show_rules or self._global_show_rules or os.path.exists("show-rules"):
            msg = f"[{self._name}] step {self.stats.total_steps}: {rule.name}"
            logger.info(msg)
            print(f"  {msg}")

    @abstractmethod
    def run(self, state: State) -> None:
        """Run this scenario against the given state."""
        ...

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self._name})"


class RuleSequenceScenario(Scenario[State]):
    """
    Apply a fixed sequence of rules in order.

    Each rule's precondition must be satisfied when it's the rule's
    turn to fire; otherwise an AssertionError is raised.

    Example::

        scenario = RuleSequenceScenario("setup-then-test", [
            InitializeRule(),
            AllocateBufferRule(),
            CheckStateRule(),
        ])
        scenario.run(state)
    """

    def __init__(self, name: str, rules: list[Rule[State]]):
        super().__init__(name)
        self._rules = rules

    def run(self, state: State) -> None:
        for rule in self._rules:
            assert rule.precondition(state), (
                f"[{self._name}] Precondition failed for rule '{rule.name}'"
            )
            self._log_rule(rule)
            rule.action(state)


class RandomScenario(Scenario[State]):
    """
    Randomly pick and apply rules whose preconditions are met.

    On each step, filters rules to those whose preconditions are satisfied,
    then randomly picks one and applies it. Repeats for `num_steps` steps.

    If no rules have satisfied preconditions, the scenario ends early.

    Example::

        scenario = RandomScenario("random-alloc", [
            AllocateRule(),
            DeallocateRule(),
            CheckRule(),
        ], num_steps=1000)
        scenario.run(state)
    """

    def __init__(self, name: str, rules: list[Rule[State]], num_steps: int = 100):
        super().__init__(name)
        self._rules = rules
        self._num_steps = num_steps

    def run(self, state: State) -> None:
        for step in range(self._num_steps):
            applicable = [r for r in self._rules if r.precondition(state)]
            if not applicable:
                self.stats.early_stop = True
                self.stats.early_stop_reason = f"no applicable rules at step {step}"
                logger.info(f"[{self._name}] {self.stats.early_stop_reason}")
                return
            idx = Random.in_range(0, len(applicable) - 1)
            rule = applicable[idx]
            self._log_rule(rule)
            rule.action(state)


class RepeatedRuleScenario(Scenario[State]):
    """
    Repeatedly apply a single rule.

    Example::

        scenario = RepeatedRuleScenario("stress-alloc", AllocateRule(), count=500)
        scenario.run(state)
    """

    def __init__(self, name: str, rule: Rule[State], count: int):
        super().__init__(name)
        self._rule = rule
        self._count = count

    def run(self, state: State) -> None:
        for i in range(self._count):
            if not self._rule.precondition(state):
                self.stats.early_stop = True
                self.stats.early_stop_reason = f"precondition failed at iteration {i}"
                return
            self._log_rule(self._rule)
            self._rule.action(state)


class ConditionalScenario(Scenario[State]):
    """
    Run a scenario while a condition holds on the state.

    The condition is checked before each run of the inner scenario.

    Example::

        scenario = ConditionalScenario(
            "while-buffers-available",
            inner=AllocateRule_as_scenario,
            condition=lambda state: state.buffers_available > 0,
        )
        scenario.run(state)
    """

    def __init__(
        self,
        name: str,
        inner: Scenario[State],
        condition: Callable[[State], bool],
    ):
        super().__init__(name)
        self._inner = inner
        self._condition = condition

    def run(self, state: State) -> None:
        while self._condition(state):
            self._inner.run(state)


class SequenceScenario(Scenario[State]):
    """
    Run a sequence of scenarios in order.

    Example::

        scenario = SequenceScenario("full-test", [
            setup_scenario,
            stress_scenario,
            teardown_scenario,
        ])
        scenario.run(state)
    """

    def __init__(self, name: str, scenarios: list[Scenario[State]]):
        super().__init__(name)
        self._scenarios = scenarios

    def run(self, state: State) -> None:
        for s in self._scenarios:
            s.run(state)


class SelectedScenario(Scenario[State]):
    """
    Randomly select one scenario from a set and run it.

    Example::

        scenario = SelectedScenario("pick-one", [
            nominal_scenario,
            error_scenario,
            edge_case_scenario,
        ])
        scenario.run(state)
    """

    def __init__(self, name: str, scenarios: list[Scenario[State]]):
        super().__init__(name)
        self._scenarios = scenarios

    def run(self, state: State) -> None:
        assert len(self._scenarios) > 0, "Must have at least one scenario"
        idx = Random.in_range(0, len(self._scenarios) - 1)
        self._scenarios[idx].run(state)


class InterleavedScenario(Scenario[State]):
    """
    Randomly interleave steps from multiple scenarios.

    Each inner scenario is wrapped so it yields control after each rule
    application, and the interleaved scenario randomly picks which one
    to advance on each step.

    For simplicity, this takes a list of (scenario, steps) pairs.
    It randomly picks a scenario on each step and runs one step of it.

    Example::

        scenario = InterleavedScenario("interleaved", [
            (alloc_scenario, 50),
            (dealloc_scenario, 50),
        ])
        scenario.run(state)
    """

    def __init__(
        self,
        name: str,
        scenario_steps: list[tuple[Scenario[State], int]],
    ):
        super().__init__(name)
        self._scenario_steps = scenario_steps

    def run(self, state: State) -> None:
        # Build a flat list of (scenario_index) entries, shuffle them
        entries = []
        for i, (_, steps) in enumerate(self._scenario_steps):
            entries.extend([i] * steps)

        # Shuffle using our seeded RNG
        rng = Random.get_rng()
        rng.shuffle(entries)

        # Now run each scenario's rules - for RandomScenario, each "step"
        # does one rule pick. For simpler scenarios we just run them.
        # We'll give each scenario a 1-step budget per entry.
        for scenario_idx in entries:
            scenario, _ = self._scenario_steps[scenario_idx]
            # Run one step: create a 1-step version
            if isinstance(scenario, RandomScenario):
                applicable = [
                    r for r in scenario._rules if r.precondition(state)
                ]
                if applicable:
                    idx = Random.in_range(0, len(applicable) - 1)
                    rule = applicable[idx]
                    self._log_rule(rule)
                    rule.action(state)
            else:
                scenario.run(state)


class IteratedScenario(Scenario[State]):
    """
    Iterate over a collection of scenarios, running each one.

    Example::

        scenario = IteratedScenario("all-tests", [
            test_scenario_1,
            test_scenario_2,
            test_scenario_3,
        ])
        scenario.run(state)
    """

    def __init__(self, name: str, scenarios: list[Scenario[State]]):
        super().__init__(name)
        self._scenarios = scenarios

    def run(self, state: State) -> None:
        for s in self._scenarios:
            s.run(state)


class ConditionalIteratedScenario(Scenario[State]):
    """
    Iterate a single scenario while a condition holds.

    Example::

        scenario = ConditionalIteratedScenario(
            "until-full",
            inner=alloc_scenario,
            condition=lambda state: state.buffers_available > 0,
        )
        scenario.run(state)
    """

    def __init__(
        self,
        name: str,
        inner: Scenario[State],
        condition: Callable[[State], bool],
    ):
        super().__init__(name)
        self._inner = inner
        self._condition = condition

    def run(self, state: State) -> None:
        while self._condition(state):
            self._inner.run(state)


class BoundedIteratedScenario(Scenario[State]):
    """
    Iterate a scenario for a specific number of iterations.

    Example::

        scenario = BoundedIteratedScenario("stress", inner_scenario, bound=1000)
        scenario.run(state)
    """

    def __init__(self, name: str, inner: Scenario[State], bound: int):
        super().__init__(name)
        self._inner = inner
        self._bound = bound

    def run(self, state: State) -> None:
        for _ in range(self._bound):
            self._inner.run(state)


class BoundedScenario(Scenario[State]):
    """
    Run a scenario for a fixed number of rule applications.

    This wraps a RandomScenario (or similar) and limits total steps.

    Example::

        scenario = BoundedScenario("bounded-random", rules, bound=500)
        scenario.run(state)
    """

    def __init__(self, name: str, rules: list[Rule[State]], bound: int):
        super().__init__(name)
        self._inner = RandomScenario(f"{name}_inner", rules, num_steps=bound)

    def run(self, state: State) -> None:
        self._inner.run(state)


class RandomlyBoundedScenario(Scenario[State]):
    """
    Run a scenario for a random number of steps in [low, high].

    Example::

        scenario = RandomlyBoundedScenario("fuzzy", rules, low=100, high=500)
        scenario.run(state)
    """

    def __init__(
        self,
        name: str,
        rules: list[Rule[State]],
        low: int,
        high: int,
    ):
        super().__init__(name)
        self._rules = rules
        self._low = low
        self._high = high

    def run(self, state: State) -> None:
        bound = Random.in_range(self._low, self._high)
        inner = RandomScenario(f"{self._name}_inner", self._rules, num_steps=bound)
        inner._show_rules = self._show_rules
        inner.run(state)
