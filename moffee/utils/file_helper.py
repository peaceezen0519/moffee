import os
import re
import shutil
from urllib.parse import unquote, urlparse, quote
from pathlib import Path
import uuid
from typing import List

from bs4 import BeautifulSoup

from moffee.errors import MoffeeError


MANIFEST = ".moffee-files"


def list_files(directory: str) -> List[str]:
    """Paths of all files under directory, relative to it"""
    return sorted(
        path.relative_to(directory).as_posix()
        for path in Path(directory).rglob("*")
        if path.is_file()
    )


def read_manifest(output_dir: str) -> List[str]:
    """Paths of the files that an earlier build wrote to output_dir"""
    path = Path(output_dir, MANIFEST)
    if not path.is_file():
        return []
    names = path.read_text(encoding="utf8").splitlines()
    # Never follow an edited list out of the output directory
    return [n for n in names if n and not os.path.isabs(n) and ".." not in Path(n).parts]


def write_manifest(output_dir: str, files: List[str]):
    """Remember which files in output_dir were written by moffee"""
    text = "".join(f"{name}\n" for name in sorted(files))
    Path(output_dir, MANIFEST).write_text(text, encoding="utf8")


def clear_output(output_dir: str, new_files: List[str]):
    """
    Remove the files of an earlier build from output_dir and leave all others alone.

    :param output_dir: Directory to prepare, created if missing
    :param new_files: Relative paths of the files that are about to be written
    :raises MoffeeError: One of new_files exists and does not come from moffee
    """
    root = Path(output_dir)
    old_files = read_manifest(output_dir)
    taken = [n for n in new_files if (root / n).exists() and n not in old_files]
    if taken:
        raise MoffeeError(
            f"'{output_dir}' already has files that moffee did not make: "
            f"{', '.join(taken[:3])}{', ...' if len(taken) > 3 else ''}. "
            "Move them, or choose another output directory."
        )

    root.mkdir(parents=True, exist_ok=True)
    folders = set()
    for name in old_files:
        (root / name).unlink(missing_ok=True)
        folders.update(root / parent for parent in Path(name).parents)
    for folder in sorted(folders - {root}, key=lambda f: len(f.parts), reverse=True):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def redirect_paths(document: str, document_path: str, resource_dir: str = ".") -> str:
    """
    Redirect all relative paths in a document to absolute paths with some guessing.
    Following possible base paths will be tried:
    - The original path itself maybe a valid absolute url (Absolute path or http)
    - The direct parent dir of the document
    - The resource dir (if it exists as an absolute path)
    - The resource dir relative to the document (Otherwise)

    :param document: HTML document string
    :param document_path: Path to the document
    :param resource_dir: Optional resource path
    :return: Document string with all urls redirected.
    """

    def is_absolute_url(url):
        return bool(urlparse(url).netloc) or (
            os.path.isabs(url) and os.path.exists(url)
        )

    def make_absolute(base, relative):
        return os.path.abspath(os.path.normpath(os.path.join(base, relative)))

    def redirect_url(url):
        if is_absolute_url(url):
            return url

        # Try different base paths to make the URL absolute
        base_paths = [
            os.path.dirname(document_path),
            os.path.abspath(resource_dir),
            os.path.join(os.path.dirname(document_path), resource_dir),
        ]

        for base in base_paths:
            absolute_url = make_absolute(base, url)
            if os.path.exists(absolute_url) or is_absolute_url(absolute_url):
                return absolute_url

        return url

    soup = BeautifulSoup(document, "html.parser")

    # Tags and attributes to check for URLs
    tag_attr_pairs = [
        ("img", "src"),
        ("link", "href"),
        ("script", "src"),
        ("a", "href"),
    ]

    for tag, attr in tag_attr_pairs:
        for element in soup.find_all(tag):
            if element.has_attr(attr):
                original_url = element[attr]
                decoded_url = unquote(original_url)
                redirected_url = redirect_url(decoded_url)
                element[attr] = redirected_url

    return str(soup)


def copy_assets(document: str, target_dir: str) -> str:
    """
    Copy all asset resources in an HTML document to target_dir, then update URLs to target_dir/uuid_originalname.ext
    Handles encoded URLs.

    :param document: HTML document to process
    :param target_dir: Target directory
    :return: Updated document with URLs redirected
    """
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)

    soup = BeautifulSoup(document, "html.parser")

    # Dictionary to store original path to new path mapping
    path_mapping = {}

    # Tags and attributes to check for URLs
    tag_attr_pairs = [
        ("img", "src"),
        ("link", "href"),
        ("script", "src"),
        ("a", "href"),
    ]

    for tag, attr in tag_attr_pairs:
        for element in soup.find_all(tag):
            if element.has_attr(attr):
                original_path = element[attr]

                # Decode the URL
                decoded_path = unquote(original_path)

                # Skip if it's an external URL
                if urlparse(decoded_path).scheme:
                    continue

                # Convert to absolute path if it's relative
                absolute_path = os.path.abspath(decoded_path)

                # Skip if it's not a file
                if not os.path.isfile(absolute_path):
                    continue

                if original_path not in path_mapping:
                    # Generate a new filename
                    original_filename = os.path.basename(absolute_path)
                    name, ext = os.path.splitext(original_filename)
                    new_filename = f"{str(uuid.uuid4())[:8]}_{name}{ext}"
                    new_path = os.path.join(target_dir, new_filename)

                    # Copy the file
                    shutil.copy2(absolute_path, new_path)

                    # Store the mapping
                    path_mapping[original_path] = new_path

                # Update the attribute with the new path
                element[attr] = quote(path_mapping[original_path])

    return str(soup)
