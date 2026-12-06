#!/bin/bash
set -e
CLICK_SRC="/app/click/src/click"

cat >> "$CLICK_SRC/core.py" << 'PYEOF'


_orig_group_init = Group.__init__


def _group_init_with_hooks(self, *args, **kwargs):
    _orig_group_init(self, *args, **kwargs)
    self.before_invoke_hooks = []
    self.after_invoke_hooks = []


def _add_before_invoke_hook(self, fn):
    self.before_invoke_hooks.append(fn)


def _add_after_invoke_hook(self, fn):
    self.after_invoke_hooks.append(fn)


Group.__init__ = _group_init_with_hooks
Group.add_before_invoke_hook = _add_before_invoke_hook
Group.add_after_invoke_hook = _add_after_invoke_hook

_orig_multicommand_invoke = MultiCommand.invoke


def _multicommand_invoke_with_hooks(self, ctx):
    if isinstance(self, Group):
        for hook in getattr(self, 'before_invoke_hooks', []):
            hook(ctx)
    result = _orig_multicommand_invoke(self, ctx)
    if isinstance(self, Group):
        for hook in getattr(self, 'after_invoke_hooks', []):
            hook(ctx)
    return result


MultiCommand.invoke = _multicommand_invoke_with_hooks
PYEOF
