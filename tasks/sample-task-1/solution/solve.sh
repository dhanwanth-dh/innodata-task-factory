#!/bin/bash
set -e

CLICK_SRC="/app/click/src/click"

# 1. Add echo_error to utils.py (before the final newline at end of file)
cat >> "$CLICK_SRC/utils.py" << 'PYEOF'


def echo_error(
    message: t.Optional[t.Any] = None,
    file: t.Optional[t.TextIO] = None,
    nl: bool = True,
    err: bool = True,
    color: t.Optional[bool] = None,
) -> None:
    """Print a message to stderr by default. Wraps :func:`echo` with ``err=True``."""
    echo(message, file=file, nl=nl, err=err, color=color)
PYEOF

# 2. Export echo_error from __init__.py
echo "from .utils import echo_error as echo_error" >> "$CLICK_SRC/__init__.py"
