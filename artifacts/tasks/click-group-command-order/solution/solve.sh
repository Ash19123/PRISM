#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..cdb0276 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1738,6 +1738,7 @@ class Group(Command):
         subcommand_metavar: str | None = None,
         chain: bool = False,
         result_callback: t.Callable[..., t.Any] | None = None,
+        command_order: cabc.Sequence[str] = (),
         **kwargs: t.Any,
     ) -> None:
         super().__init__(name, **kwargs)
@@ -1771,6 +1772,13 @@ class Group(Command):
 
         self.subcommand_metavar = subcommand_metavar
         self.chain = chain
+        if isinstance(command_order, str):
+            raise TypeError("command_order must be a sequence of names, not a string.")
+
+        self.command_order = tuple(command_order)
+
+        if len(set(self.command_order)) != len(self.command_order):
+            raise ValueError("command_order contains a repeated name.")
         # The result callback that is stored. This can be set or
         # overridden with the :func:`result_callback` decorator.
         self._result_callback = result_callback
@@ -1964,7 +1972,9 @@ class Group(Command):
 
     def list_commands(self, ctx: Context) -> list[str]:
         """Returns a list of subcommand names in the order they should appear."""
-        return sorted(self.commands)
+        first = [name for name in self.command_order if name in self.commands]
+        rest = sorted(name for name in self.commands if name not in first)
+        return first + rest
 
     def collect_usage_pieces(self, ctx: Context) -> list[str]:
         rv = super().collect_usage_pieces(ctx)
PRISM_REFERENCE_PATCH
