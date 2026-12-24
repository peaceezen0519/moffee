import pytest
from moffee.markdown import md


@pytest.mark.parametrize(
    "text",
    [
        "It costs $5 and then $10 today",
        "Between $5-$10",
        "Set A$ or B $ here",
        r"Escaped \$x\$",
    ],
)
def test_money_is_not_a_formula(text):
    assert r"\(" not in md(text)


def test_price_text_is_unchanged():
    text = "It costs $5 and then $10 today"
    assert md(text) == f"<p>{text}</p>"


def test_dollars_in_inline_code():
    assert md("`$a$` and `echo $HOME $PATH`") == (
        "<p><code>$a$</code> and <code>echo $HOME $PATH</code></p>"
    )
    assert md("$x$ and `$y`") == r"<p>\(x\) and <code>$y</code></p>"


def test_dollars_in_code_block():
    html = md("```\n$$\na<b\n$$\n```")
    assert "$$\na&lt;b\n$$" in html
    assert "math-escape" not in html


@pytest.mark.parametrize("formula", ["x", "a_1 + b_1", r"\frac{1}{2}", "x < y", "5"])
def test_formulas_still_work(formula):
    escaped = formula.replace("<", "&lt;")
    assert md(f"So ${formula}$, ok") == rf"<p>So \({escaped}\), ok</p>"
    assert md(f"$$\n{formula}\n$$").strip() == f"\\[\n{escaped}\n\\]"
