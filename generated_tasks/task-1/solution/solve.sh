#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/utils.py" << 'PYEOF'


def validate_range(value, validator, ctx=None, param=None):
    if validator is not None and value is not None and not validator(value):
        from .exceptions import BadParameter
        raise BadParameter(
            "Value {!r} did not pass the range_validator check.".format(value),
            ctx=ctx, param=param,
        )
    return value
PYEOF

echo "from .utils import validate_range as validate_range" >> "$CLICK_SRC/__init__.py"
