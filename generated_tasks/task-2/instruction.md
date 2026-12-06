# Add click.styled_error() helper

Add a `styled_error(message, fg='red', bold=True, **style_kwargs)` function to `src/click/utils.py` that styles the message using `click.style()` (imported from `.termui`) and writes it to stderr via `echo(..., err=True)`. Export it from `src/click/__init__.py`.
