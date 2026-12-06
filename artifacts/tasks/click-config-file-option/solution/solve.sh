#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/__init__.py b/src/click/__init__.py
index a34ab02..04b46e8 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -17,6 +17,7 @@ from .core import Parameter as Parameter
 from .core import ParameterSource as ParameterSource
 from .decorators import argument as argument
 from .decorators import command as command
+from .decorators import config_option as config_option
 from .decorators import confirmation_option as confirmation_option
 from .decorators import custom_version_option as custom_version_option
 from .decorators import group as group
diff --git a/src/click/decorators.py b/src/click/decorators.py
index 0c7b6c4..6b8a8d3 100644
--- a/src/click/decorators.py
+++ b/src/click/decorators.py
@@ -1,16 +1,20 @@
 from __future__ import annotations
 
+import collections.abc as cabc
 import inspect
+import os
 import typing as t
 from functools import update_wrapper
 from gettext import gettext as _
 
+from . import types
 from .core import Argument
 from .core import Command
 from .core import Context
 from .core import Group
 from .core import Option
 from .core import Parameter
+from .exceptions import BadParameter
 from .globals import get_current_context
 from .utils import echo
 
@@ -623,3 +627,91 @@ def help_option(*param_decls: str, **kwargs: t.Any) -> t.Callable[[FC], FC]:
     kwargs.setdefault("callback", show_help)
 
     return option(*param_decls, **kwargs)
+
+
+def _load_json_config(path: str) -> cabc.Mapping[str, t.Any]:
+    import json
+
+    with open(path, encoding="utf-8") as f:
+        return json.load(f)  # type: ignore[no-any-return]
+
+
+def _merge_defaults(
+    base: cabc.Mapping[str, t.Any], extra: cabc.Mapping[str, t.Any]
+) -> dict[str, t.Any]:
+    merged = dict(base)
+    for key, value in extra.items():
+        current = merged.get(key)
+        if isinstance(value, cabc.Mapping) and isinstance(current, cabc.Mapping):
+            merged[key] = _merge_defaults(current, value)
+        else:
+            merged[key] = value
+    return merged
+
+
+def config_option(
+    *param_decls: str,
+    loader: t.Callable[[str], cabc.Mapping[str, t.Any]] | None = None,
+    **kwargs: t.Any,
+) -> t.Callable[[FC], FC]:
+    """Pre-configured ``--config`` option that reads default values for the
+    command's options from a configuration file.
+
+    The file is read when the option is processed, before any other option, and
+    its contents are merged into :attr:`Context.default_map`. Keys are parameter
+    names; a nested mapping provides the defaults of the subcommand with that
+    name. Values given on the command line or in environment variables still take
+    precedence, and file values take precedence over option defaults and over
+    values already in the context's ``default_map``.
+
+    :param param_decls: One or more option names. Defaults to the single
+        value ``"--config"``.
+    :param loader: A function that takes the file path and returns a mapping.
+        The default loader reads JSON.
+    :param kwargs: Extra arguments are passed to :func:`option`.
+
+    .. versionadded:: 8.6
+    """
+
+    def load_config(ctx: Context, param: Parameter, value: t.Any) -> t.Any:
+        if value is None or ctx.resilient_parsing:
+            return value
+
+        path = os.fspath(value)
+        read = loader or _load_json_config
+
+        try:
+            data = read(path)
+        except Exception as e:
+            raise BadParameter(
+                _("Could not load configuration from {path!r}: {error}").format(
+                    path=path, error=e
+                ),
+                ctx=ctx,
+                param=param,
+            ) from e
+
+        if not isinstance(data, cabc.Mapping):
+            raise BadParameter(
+                _(
+                    "Configuration in {path!r} must be a mapping of option names"
+                    " to values."
+                ).format(path=path),
+                ctx=ctx,
+                param=param,
+            )
+
+        ctx.default_map = _merge_defaults(ctx.default_map or {}, data)
+        return value
+
+    if not param_decls:
+        param_decls = ("--config",)
+
+    kwargs.setdefault("type", types.Path(exists=True, dir_okay=False))
+    kwargs.setdefault("metavar", "FILE")
+    kwargs.setdefault("expose_value", False)
+    kwargs.setdefault("is_eager", True)
+    kwargs.setdefault("help", _("Read default option values from this file."))
+    kwargs.setdefault("callback", load_config)
+
+    return option(*param_decls, **kwargs)
PRISM_REFERENCE_PATCH
