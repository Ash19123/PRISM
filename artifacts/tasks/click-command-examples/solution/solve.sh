#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..844c083 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1047,6 +1047,7 @@ class Command:
         no_args_is_help: bool = False,
         hidden: bool = False,
         deprecated: bool | str = False,
+        examples: cabc.Sequence[tuple[str, str]] = (),
     ) -> None:
         #: the name the command thinks it has.  Upon registering a command
         #: on a :class:`Group` the group will default the command name
@@ -1076,6 +1077,15 @@ class Command:
         self.no_args_is_help = no_args_is_help
         self.hidden = hidden
         self.deprecated = deprecated
+        self.examples: list[tuple[str, str]] = []
+
+        for entry in examples:
+            pair = tuple(entry)
+
+            if len(pair) != 2 or pair[0] == "":
+                raise ValueError(f"examples entries must be (term, description), got {entry!r}.")
+
+            self.examples.append((pair[0], pair[1]))
 
     def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
         return {
@@ -1273,6 +1283,7 @@ class Command:
         self.format_help_text(ctx, formatter)
         self.format_arguments(ctx, formatter)
         self.format_options(ctx, formatter)
+        self.format_examples(ctx, formatter)
         self.format_epilog(ctx, formatter)
 
     def format_help_text(self, ctx: Context, formatter: HelpFormatter) -> None:
@@ -1652,6 +1663,12 @@ class Command:
         """Alias for :meth:`main`."""
         return self.main(*args, **kwargs)
 
+    def format_examples(self, ctx: Context, formatter: HelpFormatter) -> None:
+        """Writes the Examples section if there are entries."""
+        if self.examples:
+            with formatter.section(_('Examples')):
+                formatter.write_dl(self.examples)
+
 
 class _FakeSubclassCheck(type):
     def __subclasscheck__(cls, subclass: type) -> bool:
PRISM_REFERENCE_PATCH
