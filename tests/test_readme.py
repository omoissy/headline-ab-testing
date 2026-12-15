"""The README is checked like code: its CLI examples must match what the CLI prints,
and it must not hard-code numbers that CI already reports (such as a test count)."""
import re
import shlex
from pathlib import Path

import pytest

from abtest import cli

README = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


def cli_examples():
    """(command, shown output lines) for every `$ abtest ...` line inside a fenced block."""
    examples = []
    for block in re.findall(r"```(?:bash|console|text)?\n(.*?)```", README, flags=re.S):
        current = None
        for line in block.splitlines():
            if line.startswith("$ abtest "):
                current = (line[2:], [])
                examples.append(current)
            elif current is not None and line.strip():
                current[1].append(line)
    return examples


EXAMPLES = cli_examples()


def test_readme_has_cli_examples():
    assert len(EXAMPLES) >= 2


@pytest.mark.parametrize("command, shown", EXAMPLES, ids=[c for c, _ in EXAMPLES])
def test_readme_cli_example_matches_real_output(command, shown, capsys):
    assert cli.main(shlex.split(command)[1:]) == 0
    actual = capsys.readouterr().out.splitlines()
    for line in shown:
        if line.strip() == "...":
            continue
        if " ..." in line:                 # README shortens long lines: compare the shown start
            prefix = line.split(" ...")[0]
            assert any(a.startswith(prefix) for a in actual), f"no output line starts with {prefix!r}"
        else:
            assert line in actual, f"README shows {line!r}, the CLI does not print it"


def test_readme_does_not_hard_code_test_counts():
    # "1,825 tests" (experiments) is data; "37 tests:" or a tests-37 badge is a count of this suite.
    stale = re.findall(r"tests-\d+%20passing|(?<![\d,])\b\d{1,3} tests(?::| passing| in total)|#\s*\d+ tests", README)
    assert not stale, f"test counts go stale; CI reports them: {stale}"
