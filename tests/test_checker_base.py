from bibcheck.checkers.base import Checker
from bibcheck.models import Citation, Entry, Finding


class DummyChecker:
    name = "dummy"

    def run(self, entries: list[Entry], citations: list[Citation]) -> list[Finding]:
        return []


def test_dummy_checker_satisfies_checker_protocol():
    checker: Checker = DummyChecker()

    assert checker.name == "dummy"
    assert checker.run([], []) == []
