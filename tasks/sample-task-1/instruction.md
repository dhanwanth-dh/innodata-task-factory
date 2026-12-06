# Add `click.echo_error()` convenience function

## Repository

`pallets/click` at tag `8.1.8` (commit `934813e4d421071a1b3db3973c02fe2721359a6e`).

## Task

Add a new public function `echo_error` to the `click` package that writes a
message to **stderr** by default.

### Requirements

1. Add `echo_error(message=None, file=None, nl=True, err=True, color=None)`
   to `src/click/utils.py`. It must:
   - Default `err=True` so output goes to stderr.
   - Delegate entirely to the existing `echo()` function.
   - Accept the same parameters as `echo()` except `err` defaults to `True`.

2. Export `echo_error` from `src/click/__init__.py` so it is accessible as
   `click.echo_error(...)`.

### Example

```python
import click
click.echo_error("something went wrong")  # writes to stderr
```
