from moffee import __version__
import click
import os
from functools import partial
from moffee.builder import build, read_options
from moffee.errors import MoffeeError
from livereload import Server
import tempfile


def run(md, output=None, live=False):
    """Process the markdown file to render slides."""
    if not os.path.exists(md):
        click.echo(f"Error: Markdown file '{md}' does not exist.", err=True)
        raise click.Abort()
    
    if not output:
        output = tempfile.mkdtemp()
    template_dir = os.path.join(os.path.dirname(__file__), "templates")
    try:
        options = read_options(md)
    except MoffeeError as e:
        raise click.ClickException(str(e))
    base_template_dir = os.path.join(template_dir, "base")
    theme_template_dir = os.path.join(template_dir, str(options.theme))
    
    if not os.path.exists(theme_template_dir):
        click.echo(f"Error: Theme '{options.theme}' not found in templates directory.", err=True)
        click.echo(f"Available themes: {', '.join(os.listdir(template_dir))}", err=True)
        raise click.Abort()
    render_handler = partial(
        build,
        document_path=md,
        output_dir=output,
        template_dir=base_template_dir,
        theme_dir=theme_template_dir,
    )

    try:
        render_handler()
    except MoffeeError as e:
        raise click.ClickException(str(e))
    print(f"Generated html written to {os.path.join(output, 'index.html')}")
    if live:

        def rebuild():
            # Keep showing the last good slides while a mistake is being fixed
            try:
                render_handler()
            except MoffeeError as e:
                click.echo(f"Error: {e}", err=True)

        server = Server()
        server.watch(md, rebuild)
        server.watch(base_template_dir, rebuild)
        if theme_template_dir:
            server.watch(theme_template_dir, rebuild)
        server.serve(root=output)


@click.group(
    help="""
Render markdown file into slides.

This tool allows you to convert markdown files into HTML slides,
either generating them once or launching a live server to continuously
update the output as changes are made to the markdown file.
""",
    context_settings={"help_option_names": ["-h", "--help"]},
)
@click.version_option(__version__, prog_name="moffee")
def cli():
    pass


@cli.command(
    help="""
Generate slides from a markdown file.

This command takes a markdown file as input and produces a set of slides
formatted as an HTML file. You can specify an output directory where the
HTML will be saved.

Example usage:

\b
  python moffee.py make example.md -o output/
"""
)
@click.argument("markdown", metavar="<markdown-file>")
@click.option(
    "-o",
    "--output",
    metavar="<output-path>",
    default=None,
    help="Output directory. If not specified, a temporary directory will be used. "
    "Files already in it that moffee did not make are left alone.",
)
def make(markdown, output):
    """Generate slides from a markdown file."""
    run(markdown, output, live=False)


@cli.command(
    help="""
Launch live mode to update HTML outputs.

This command starts a live server that watches for changes to the specified
markdown file. As changes are made, the slides are automatically updated and
reflected in the browser.

Example usage:

\b
  python moffee.py live example.md
"""
)
@click.argument("markdown", metavar="<markdown-file>")
def live(markdown):
    """Launch live mode to update html outputs."""
    run(markdown, output=None, live=True)


if __name__ == "__main__":
    cli()
