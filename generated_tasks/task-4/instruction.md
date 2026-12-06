# Add click.CSV parameter type

Add a `CSVParamType(ParamType)` subclass to `src/click/types.py` that converts a comma-separated string into a Python list of stripped strings. Its `name` should be `'csv'`. Export a singleton `CSV = CSVParamType()` from `src/click/__init__.py` (like `INT`, `STRING`, etc.).
