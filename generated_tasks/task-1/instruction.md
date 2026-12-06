# Add click.validate_range() utility

Add a `validate_range(value, validator, ctx=None, param=None)` function to `src/click/utils.py`. It calls `validator(value)` and raises `click.BadParameter` with a descriptive message if the validator returns False. Returns `value` unchanged on success. Export it from `src/click/__init__.py`.
