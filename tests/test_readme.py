"""Run every Python example in the README and compare the documented output.

Expected output is either a ``text`` block right after the example or
``# value`` comments after its ``print`` calls.
"""

import re
from pathlib import Path

import matplotlib.pyplot as plt
import pytest

README = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
EXAMPLES = re.findall(r"```python\n(.*?)```\n(?:\n```text\n(.*?)```)?", README, re.DOTALL)


def test_readme_has_examples():
    assert len(EXAMPLES) >= 10


@pytest.mark.parametrize("code, output", EXAMPLES, ids=range(len(EXAMPLES)))
def test_readme_example(code, output, capsys, tmp_path, monkeypatch):
    if "import seaborn" in code:
        pytest.importorskip("seaborn")
    monkeypatch.chdir(tmp_path)
    exec(compile(code, "README.md", "exec"), {})
    plt.close("all")
    expected = output.splitlines() or re.findall(r"^\s*print\(.*\)  # (.+)$", code, re.MULTILINE)
    assert expected, "example documents no output"
    assert capsys.readouterr().out.splitlines() == expected
