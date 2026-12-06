# Add envvar_default() lazy default factory

Add an `envvar_default(envvar, default=None)` function to `src/click/decorators.py` that returns a zero-argument callable suitable as a `default=` value for `@click.option`. The callable reads the named environment variable at call time and returns its value, or `default` if the variable is unset. E
