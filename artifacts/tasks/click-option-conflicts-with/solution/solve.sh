#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..f3f435e 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1393,10 +1393,38 @@ class Command:
                 ).format(args=" ".join(map(str, args)))
             )
 
+        if not ctx.resilient_parsing:
+            self._check_option_conflicts(ctx)
+
         ctx.args = args
         ctx._opt_prefixes.update(parser._opt_prefixes)
         return args
 
+    def _check_option_conflicts(self, ctx: Context) -> None:
+        """Fail if two options that declare a conflict were both provided."""
+        params = self.get_params(ctx)
+        by_name = {p.name: p for p in params if p.name is not None}
+        provided = (ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT)
+
+        for param in params:
+            for other_name in getattr(param, "conflicts_with", ()):
+                other = by_name.get(other_name)
+                if other is None:
+                    raise TypeError(
+                        f"Option {param.name!r} conflicts with unknown parameter"
+                        f" {other_name!r}."
+                    )
+                if (
+                    ctx.get_parameter_source(param.name) in provided
+                    and ctx.get_parameter_source(other_name) in provided
+                ):
+                    raise UsageError(
+                        _("Option {a} cannot be used together with {b}.").format(
+                            a=param.get_error_hint(ctx), b=other.get_error_hint(ctx)
+                        ),
+                        ctx,
+                    )
+
     def invoke(self, ctx: Context) -> t.Any:
         """Given a context, this invokes the attached callback (if it exists)
         in the right way.
@@ -2932,8 +2960,16 @@ class Option(Parameter):
                                context.
     :param help: the help string.
     :param hidden: hide this option from help outputs.
+    :param conflicts_with: the name (or a sequence of names) of other parameters
+        of the same command that cannot be given together with this option. If
+        this option and any of them are both provided by the user, on the
+        command line or through an environment variable, parsing fails with a
+        usage error. Values that come from defaults do not count.
     :param attrs: Other command arguments described in :class:`Parameter`.
 
+    .. versionchanged:: 8.6
+        Added the ``conflicts_with`` parameter.
+
     .. versionchanged:: 8.4.0
         Non-basic ``flag_value`` types (not ``str``, ``int``, ``float``, or
         ``bool``) are passed through unchanged instead of being stringified.
@@ -2999,6 +3035,7 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        conflicts_with: str | cabc.Sequence[str] | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3028,6 +3065,14 @@ class Option(Parameter):
         self.hide_input = hide_input
         self.hidden = hidden
 
+        if conflicts_with is None:
+            conflicts_with = ()
+        elif isinstance(conflicts_with, str):
+            conflicts_with = (conflicts_with,)
+        self.conflicts_with: tuple[str, ...] = tuple(conflicts_with)
+        if self.name is not None and self.name in self.conflicts_with:
+            raise TypeError(f"Option {self.name!r} cannot conflict with itself.")
+
         # Phase 2: flag-kind inference.
         self.is_flag, self._flag_needs_value = self._infer_flag_kind(
             is_flag, flag_value
PRISM_REFERENCE_PATCH
