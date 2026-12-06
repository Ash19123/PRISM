#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..0809791 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1294,17 +1294,31 @@ class Command:
                 formatter.write_text(text)
 
     def format_options(self, ctx: Context, formatter: HelpFormatter) -> None:
-        """Writes all the options into the formatter if they exist."""
+        """Writes all the options into the formatter if they exist.
+
+        Options declared with ``help_group`` are written in a section of their
+        own, after the default "Options" section.
+        """
         opts = []
+        grouped: dict[str, list[tuple[str, str]]] = {}
         for param in self.get_params(ctx):
             rv = param.get_help_record(ctx)
-            if rv is not None and not isinstance(param, Argument):
+            if rv is None or isinstance(param, Argument):
+                continue
+            group = getattr(param, "help_group", None)
+            if group is None:
                 opts.append(rv)
+            else:
+                grouped.setdefault(group, []).append(rv)
 
         if opts:
             with formatter.section(_("Options")):
                 formatter.write_dl(opts)
 
+        for title, records in grouped.items():
+            with formatter.section(title):
+                formatter.write_dl(records)
+
     def format_arguments(self, ctx: Context, formatter: HelpFormatter) -> None:
         """Writes all arguments into the formatter, if at least one is documented.
 
@@ -2932,8 +2946,14 @@ class Option(Parameter):
                                context.
     :param help: the help string.
     :param hidden: hide this option from help outputs.
+    :param help_group: show this option in its own help section with this
+        title, instead of the default "Options" section. Sections are listed
+        after "Options", in the order in which their first option is declared.
     :param attrs: Other command arguments described in :class:`Parameter`.
 
+    .. versionchanged:: 8.6
+        Added the ``help_group`` parameter.
+
     .. versionchanged:: 8.4.0
         Non-basic ``flag_value`` types (not ``str``, ``int``, ``float``, or
         ``bool``) are passed through unchanged instead of being stringified.
@@ -2999,8 +3019,12 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        help_group: str | None = None,
         **attrs: t.Any,
     ) -> None:
+        if help_group is not None and not help_group.strip():
+            raise ValueError("'help_group' must be a non-empty string.")
+
         super().__init__(
             param_decls,
             type=type,
@@ -3027,6 +3051,7 @@ class Option(Parameter):
         self.prompt_required = prompt_required
         self.hide_input = hide_input
         self.hidden = hidden
+        self.help_group = help_group
 
         # Phase 2: flag-kind inference.
         self.is_flag, self._flag_needs_value = self._infer_flag_kind(
PRISM_REFERENCE_PATCH
