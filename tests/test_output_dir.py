import os
import pytest
from click.testing import CliRunner
from moffee.cli import cli


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pic.png").write_bytes(b"picture")
    (tmp_path / "deck.md").write_text("# Title\n![](pic.png)\n", encoding="utf8")
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "todo.txt").write_text("keep me", encoding="utf8")
    return tmp_path


def make(output):
    return CliRunner().invoke(cli, ["make", "deck.md", "-o", output])


@pytest.mark.parametrize("output", [".", "notes"])
def test_other_files_in_the_output_directory_are_kept(folder, output):
    for _ in range(2):
        result = make(output)
        assert result.exit_code == 0, result.output
        assert (folder / "deck.md").is_file()
        assert (folder / "pic.png").read_bytes() == b"picture"
        assert (folder / "notes" / "todo.txt").read_text() == "keep me"
        html = (folder / output / "index.html").read_text(encoding="utf8")
        assert 'href="css/styles.css"' in html
        (asset,) = (folder / output / "assets").iterdir()
        assert f"assets/{asset.name}" in html


def test_files_of_the_previous_build_are_removed(folder):
    assert make("out").exit_code == 0
    (old,) = (folder / "out" / "assets").iterdir()
    (folder / "out" / "assets" / "mine.txt").write_text("mine")
    (folder / "deck.md").write_text("# Title\nNo picture\n", encoding="utf8")
    assert make("out").exit_code == 0
    assert not old.exists()
    assert os.listdir(folder / "out" / "assets") == ["mine.txt"]


def test_files_with_the_same_name_are_not_overwritten(folder):
    (folder / "index.html").write_text("my own page", encoding="utf8")
    result = make(".")
    assert result.exit_code == 1
    assert "already has files that moffee did not make: index.html" in result.output
    assert (folder / "index.html").read_text(encoding="utf8") == "my own page"
    assert not (folder / "css").exists()


def test_edited_list_cannot_remove_files_elsewhere(folder):
    assert make("out").exit_code == 0
    with open(folder / "out" / ".moffee-files", "a", encoding="utf8") as f:
        f.write(f"../deck.md\n{folder / 'pic.png'}\n")
    assert make("out").exit_code == 0
    assert (folder / "deck.md").is_file()
    assert (folder / "pic.png").is_file()
