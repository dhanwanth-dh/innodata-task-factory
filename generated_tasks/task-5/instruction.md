# Add before_invoke / after_invoke hooks to Group

Add `before_invoke_hooks` and `after_invoke_hooks` lists to `click.Group.__init__` in `src/click/core.py`. Each is a list of callables that receive `(ctx)`. Call `before_invoke_hooks` just before the resolved subcommand's `invoke()`, and `after_invoke_hooks` just after, inside `MultiCommand.invoke`.
