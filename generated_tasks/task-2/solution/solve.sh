#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/utils.py" << 'PYEOF'


def styled_error(message, fg='red', bold=True, **style_kwargs):
    from .termui import style as _style
    echo(_style(message, fg=fg, bold=bold, **style_kwargs), err=True)
PYEOF

echo "from .utils import styled_error as styled_error" >> "$CLICK_SRC/__init__.py"
