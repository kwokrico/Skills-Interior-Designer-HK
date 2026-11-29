"""Generate the bilingual atlas from the reviewed content catalogue."""

import argparse
from pathlib import Path, PurePosixPath
from shutil import copyfile, rmtree
from tempfile import mkdtemp

from catalogue import load_catalogue
from pages import generate_pages
from release_checks import validate_pages, validate_pilot


SITE_ROOT = Path(__file__).resolve().parent
ASSETS = ("atlas.css", "discovery.mjs", "explore.mjs", "diagrams/atlas-diagrams.css", "progress.mjs", "study.mjs")


def check_output(output_dir: Path, expected_files: set[PurePosixPath], *, complete: bool = False) -> None:
    if output_dir.is_symlink() or output_dir.is_junction() or (output_dir.exists() and not output_dir.is_dir()):
        raise ValueError(f"Expected a regular site output directory: {output_dir}")
    expected_dirs = {parent for file in expected_files for parent in file.parents}
    unexpected = []
    found = set()
    for path in output_dir.rglob("*"):
        relative = PurePosixPath(path.relative_to(output_dir).as_posix())
        if path.is_symlink() or path.is_junction():
            unexpected.append(str(relative))
        elif path.is_file() and relative in expected_files:
            found.add(relative)
        elif not (path.is_dir() and relative in expected_dirs):
            unexpected.append(str(relative))
    if unexpected:
        entries = ", ".join(sorted(unexpected))
        raise ValueError(f"Unexpected paths in site output: {entries}. Choose an empty --output directory.")
    if complete and (missing := expected_files - found):
        raise ValueError(f"Incomplete site output: missing {', '.join(map(str, sorted(missing)))}")


def write_site(output_dir, pages):
    for relative_path, html in pages.items():
        destination = output_dir / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(html, encoding="utf-8", newline="\n")

    for asset in ASSETS:
        destination = output_dir / "assets" / asset
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(SITE_ROOT / "assets" / asset, destination)


def promote_release(output_dir, pages, expected_files):
    parent = output_dir.parent.resolve()
    output = parent / output_dir.name
    parent.mkdir(parents=True, exist_ok=True)
    staging = Path(mkdtemp(prefix=".atlas-release-", dir=parent))
    candidate = staging / "candidate"
    previous = staging / "previous"
    preserve_previous = False
    try:
        write_site(candidate, pages)
        check_output(candidate, expected_files, complete=True)
        check_output(output, expected_files)
        if output.exists():
            output.rename(previous)
        try:
            candidate.rename(output)
        except OSError:
            if previous.exists():
                try:
                    previous.rename(output)
                except OSError as error:
                    preserve_previous = True
                    raise OSError(f"The previous build is preserved at {previous}") from error
            raise
    finally:
        if not preserve_previous and staging.resolve().parent == parent and not (staging.is_symlink() or staging.is_junction()):
            rmtree(staging)


def build_site(content_dir: Path, output_dir: Path, *, release: bool = False) -> None:
    if output_dir.name in {"", ".", ".."}:
        raise ValueError("Choose a named site output directory")
    catalogue = load_catalogue(content_dir, SITE_ROOT.parent, release=release)
    if release:
        validate_pilot(catalogue)
    pages = generate_pages(catalogue)
    assets = {PurePosixPath("assets", asset) for asset in ASSETS}
    expected_files = pages.keys() | assets
    check_output(output_dir, expected_files)
    if release:
        validate_pages(catalogue, pages, assets)
        promote_release(output_dir, pages, expected_files)
    else:
        write_site(output_dir, pages)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SITE_ROOT / "public")
    parser.add_argument("--release", action="store_true", help="Validate and stage the local release candidate before replacing output")
    args = parser.parse_args()
    try:
        build_site(SITE_ROOT / "content", args.output, release=args.release)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Build error: {error}\n")
    if args.release:
        print(f"Validated and built the bilingual local release candidate in {args.output.resolve()}")
    else:
        print(f"Built English and Traditional Chinese pages in {args.output.resolve()}")


if __name__ == "__main__":
    main()
