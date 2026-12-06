#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/decorators.py" << 'PYEOF'


def envvar_default(envvar, default=None):
    import os as _os
    def _default():
        return _os.environ.get(envvar, default)
    return _default
PYEOF

echo "from .decorators import envvar_default as envvar_default" >> "$CLICK_SRC/__init__.py"
