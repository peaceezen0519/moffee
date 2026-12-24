from typing import List
import os
import shutil
from jinja2 import Environment, FileSystemLoader
from moffee.compositor import Page, PageOption, composite, parse_frontmatter
from moffee.errors import MoffeeError
from moffee.markdown import md
from moffee.utils.md_helper import extract_title, rm_comments
from moffee.utils.file_helper import (
    clear_output,
    copy_assets,
    list_files,
    redirect_paths,
    write_manifest,
)


def read_options(document_path) -> PageOption:
    """Read frontmatter options from the document path"""
    with open(document_path, "r", encoding="utf8") as f:
        document = f.read()
    _, options = parse_frontmatter(document)
    return options


def retrieve_structure(pages: List[Page]) -> dict:
    current_h1 = None
    current_h2 = None
    current_h3 = None
    last_h1_idx = -1
    last_h2_idx = -1
    last_h3_idx = -1
    page_meta = []
    headings = []
    for i, page in enumerate(pages):
        if page.h1 and page.h1 != current_h1:
            current_h1 = page.h1
            current_h2 = None
            current_h3 = None
            last_h1_idx = len(headings)
            headings.append({"level": 1, "content": page.h1, "page_ids": []})

        if page.h2 and page.h2 != current_h2:
            current_h2 = page.h2
            current_h3 = None
            last_h2_idx = len(headings)
            headings.append({"level": 2, "content": page.h2, "page_ids": []})

        if page.h3 and page.h3 != current_h3:
            current_h3 = page.h3
            last_h3_idx = len(headings)
            headings.append({"level": 3, "content": page.h3, "page_ids": []})

        if page.h1 or page.h2 or page.h3:
            headings[last_h1_idx]["page_ids"].append(i)
        if page.h2 or page.h3:
            headings[last_h2_idx]["page_ids"].append(i)
        if page.h3:
            headings[last_h3_idx]["page_ids"].append(i)

        page_meta.append({"h1": current_h1, "h2": current_h2, "h3": current_h3})

    return {"page_meta": page_meta, "headings": headings}


def check_layouts(pages: List[Page], env: Environment):
    """Raise a MoffeeError if a page uses a layout that has no template"""
    known = sorted(
        name[len("layouts/") : -len(".html")]
        for name in env.list_templates()
        if name.startswith("layouts/") and name.endswith(".html")
    )
    for i, page in enumerate(pages, 1):
        if page.option.layout not in known:
            raise MoffeeError(
                f"Layout '{page.option.layout}' on slide {i} not found. "
                f"Available layouts: {', '.join(known)}"
            )


def render_jinja2(document: str, template_dir) -> str:
    """
    Run jinja2 templating to create html

    :param template_dir: Template directory, or a list of them with the most specific first
    """
    # Setup Jinja 2
    env = Environment(loader=FileSystemLoader(template_dir))

    env.filters["markdown"] = md

    template = env.get_template("index.html")

    # Fill template
    pages = composite(document)
    slide_struct = retrieve_structure(pages)
    content, options = parse_frontmatter(rm_comments(document))
    title = extract_title(content) or "Untitled"
    width, height = options.computed_slide_size
    check_layouts(pages, env)

    data = {
        "title": title,
        "struct": slide_struct,
        "slide_width": width,
        "slide_height": height,
        "slides": [
            {
                "h1": page.h1,
                "h2": page.h2,
                "h3": page.h3,
                "chunk": page.chunk,
                "layout": page.option.layout,
                "styles": page.option.styles,
            }
            for page in pages
        ],
    }

    return template.render(data)


def build(
    document_path: str, output_dir: str, template_dir: str, theme_dir: str = None
):
    """Render document, create output directories and write result html."""
    with open(document_path, encoding="utf8") as f:
        document = f.read()
    asset_dir = os.path.join(output_dir, "assets")
    # Later directories overwrite files of earlier ones
    source_dirs = [template_dir] + ([theme_dir] if theme_dir else [])

    # Render before touching the output directory, so that a mistake in the
    # document leaves the previous result in place
    options = read_options(document_path)
    output_html = render_jinja2(document, source_dirs[::-1])

    template_files = sorted({name for d in source_dirs for name in list_files(d)})
    clear_output(output_dir, template_files)
    output_html = redirect_paths(
        output_html, document_path=document_path, resource_dir=options.resource_dir
    )
    assets_before = set(list_files(asset_dir)) if os.path.isdir(asset_dir) else set()
    output_html = copy_assets(output_html, asset_dir).replace(asset_dir, "assets")
    new_assets = set(list_files(asset_dir)) - assets_before
    write_manifest(
        output_dir, template_files + [f"assets/{name}" for name in new_assets]
    )

    for source_dir in source_dirs:
        shutil.copytree(source_dir, output_dir, dirs_exist_ok=True)

    output_file = os.path.join(output_dir, "index.html")
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(output_html)
