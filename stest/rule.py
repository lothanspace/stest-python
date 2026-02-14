"""
Rule - the fundamental unit of scenario-based testing.

A Rule has:
  - A name for identification/debugging
  - A precondition: predicate on system state (when can this rule fire?)
  - An action: exercise the system and check results

In C++ STest, Rule is a template parameterized over State.
In Python, we just pass state as a generic argument.
"""

from abc import ABC, abstractmethod
from typing import TypeVar, Generic

State = TypeVar("State")


class Rule(ABC, Generic[State]):
    """
    Abstract base class for a test rule.

    Subclass this and implement `precondition()` and `action()`.

    Example::

        class AllocateBuffer(Rule[BufferAllocatorState]):
            def __init__(self):
                super().__init__("AllocateBuffer")

            def precondition(self, state):
                return state.buffers_available > 0

            def action(self, state):
                buf = state.allocator.allocate()
                assert buf is not None
                state.buffers_available -= 1
    """

    def __init__(self, name: str):
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @abstractmethod
    def precondition(self, state: State) -> bool:
        """
        Return True if this rule can be applied in the given state.

        This is a read-only predicate — it should not modify state.
        """
        ...

    @abstractmethod
    def action(self, state: State) -> None:
        """
        Apply this rule: exercise the system under test and check results.

        May modify state to reflect changes.
        """
        ...

    def apply(self, state: State) -> bool:
        """
        Check precondition and apply action if met.

        Returns:
            True if the rule was applied, False if precondition was not met.
        """
        if self.precondition(state):
            self.action(state)
            return True
        return False

    def __repr__(self) -> str:
        return f"Rule({self._name})"
