import pytest
from click.testing import CliRunner
from moffee.cli import cli
from moffee.compositor import composite, parse_frontmatter


def make(tmp_path, text):
    path = tmp_path / "deck.md"
    path.write_text(text, encoding="utf8")
    return CliRunner().invoke(cli, ["make", str(path), "-o", str(tmp_path / "out")])


@pytest.mark.parametrize("ratio, height", [("4:3", 540), ("16:10", 450)])
@pytest.mark.parametrize("quote", ["", '"'])
def test_aspect_ratio_with_or_without_quotes(tmp_path, ratio, height, quote):
    result = make(tmp_path, f"---\naspect_ratio: {quote}{ratio}{quote}\n---\n# A\n")
    assert result.exit_code == 0, result.output
    html = (tmp_path / "out" / "index.html").read_text(encoding="utf8")
    assert f"--slide-height: {height}.0px" in html


def test_numbers_are_still_numbers():
    _, option = parse_frontmatter("---\nslide_width: 1000\nopacity: 0.5\n---\n")
    assert option.slide_width == 1000
    assert option.styles == {"opacity": 0.5}


@pytest.mark.parametrize(
    "text, message",
    [
        ("---\naspect_ratio: 0:3\n---\n# A", "Incorrect aspect ratio format: 0:3."),
        ("---\naspect_ratio: wide\n---\n# A", "Incorrect aspect ratio format: wide."),
        ("---\ntheme: beam\ncolor: [\n---\n# A", "not valid YAML on line 4"),
        ("---\ntheme: 5\n---\n# A", "Theme '5' not found"),
        (
            "# A\ntext\n# B\n@(layout=centred)\ntext",
            "Layout 'centred' on slide 2 not found. "
            "Available layouts: centered, content, product",
        ),
    ],
)
def test_mistakes_are_explained(tmp_path, text, message):
    result = make(tmp_path, text)
    assert result.exit_code == 1
    assert message in result.output
    assert "Traceback" not in result.output
    assert isinstance(result.exception, SystemExit)
    assert not (tmp_path / "out").exists()


def test_dashes_inside_a_setting():
    content, option = parse_frontmatter("---\ntheme: beam\nx: a---b\n---\n# A")
    assert content == "# A"
    assert option.theme == "beam"
    assert option.styles == {"x": "a---b"}


def test_leading_divider_does_not_hide_the_first_slide():
    pages = composite("---\nfirst\n---\n# Second\ntext")
    assert [page.raw_md for page in pages] == ["first", "text"]
