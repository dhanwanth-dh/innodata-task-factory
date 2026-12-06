#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/types.py" << 'PYEOF'


class CSVParamType(ParamType):
    name = "csv"

    def convert(self, value, param, ctx):
        if isinstance(value, list):
            return value
        return [item.strip() for item in value.split(",")]

    def __repr__(self):
        return "CSV"


CSV = CSVParamType()
PYEOF

echo "from .types import CSV as CSV" >> "$CLICK_SRC/__init__.py"
