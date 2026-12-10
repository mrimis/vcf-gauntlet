"""Run the existing CLI against files on the browser worker's filesystem."""

from collections.abc import Sequence
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from .checker import vcf_stream
from .cli import main


def run(args: Sequence[str]) -> tuple[int, str, str]:
    """Capture both console streams, including argparse help and errors."""
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            status = main(args)
        except SystemExit as exit_request:
            code = exit_request.code
            if isinstance(code, str):
                print(code, file=stderr)
                status = 1
            else:
                status = code or 0
    return status, stdout.getvalue(), stderr.getvalue()


def unpacked_size_exceeds(path: str | Path, limit: int) -> bool:
    """Stop after at most limit + 1 unpacked bytes, even within a long line."""
    with vcf_stream(Path(path)) as stream:
        remaining = limit
        while remaining >= 0:
            chunk = stream.read(min(64 * 1024, remaining + 1))
            if not chunk:
                return False
            remaining -= len(chunk)
    return True
