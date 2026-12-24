import pytest
from moffee.builder import render_jinja2
from moffee.compositor import composite
from moffee.utils.md_helper import extract_title, mark_code_lines, rm_comments
from .test_builder import template_dir

CODE = """{fence}python
# a comment, not a heading
@(also=code)
<!-- html -->
%% matlab
---
===
<->
print("hi")
{fence}"""


@pytest.mark.parametrize("fence", ["```", "~~~", "````", "  ```"])
def test_code_block_is_kept_whole(fence):
    code = CODE.format(fence=fence).strip()
    pages = composite(f"# Title\n{code}\n\n## Next\ntext")
    assert [page.title for page in pages] == ["Title", "Next"]
    assert pages[0].raw_md == code
    assert pages[0].chunk.children == []
    assert pages[0].option.styles == {}


def test_longer_fence_can_hold_a_shorter_one():
    code = "````md\n```\n# x\n```\n---\n````"
    pages = composite(f"# Title\n{code}\n---\nmore")
    assert [page.raw_md for page in pages] == [code, "more"]


def test_fences_inside_a_comment_do_not_start_code():
    document = "a\n<!--\n```\n-->\n%% gone\nb"
    assert "gone" not in rm_comments(document)


def test_mark_code_lines():
    assert mark_code_lines("a\n```\nb\n```\nc") == [False, True, True, True, False]
    assert mark_code_lines("```inline``` text\nb") == [False, False]
    assert mark_code_lines("a\n~~~\nnever closed") == [False, True, True]
    assert mark_code_lines("") == [False]


def test_title_is_not_taken_from_code_or_settings():
    assert extract_title("```\n# code\n```\n# Real") == "Real"
    html = render_jinja2("---\n# setting\ntheme: beam\n---\n# Real\n", template_dir())
    assert "<title>Real</title>" in html
