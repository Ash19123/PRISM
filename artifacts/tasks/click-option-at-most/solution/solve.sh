#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..73c2424 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -2999,6 +2999,8 @@ class Option(Parameter):
         show_choices: bool = True,
         show_envvar: bool = False,
         deprecated: bool | str = False,
+        at_least: int | None = None,
+        at_most: int | None = None,
         **attrs: t.Any,
     ) -> None:
         super().__init__(
@@ -3027,6 +3029,17 @@ class Option(Parameter):
         self.prompt_required = prompt_required
         self.hide_input = hide_input
         self.hidden = hidden
+        self.at_least = at_least
+        self.at_most = at_most
+
+        if (at_least is not None or at_most is not None) and not self.multiple:
+            raise TypeError("at_least and at_most require multiple=True.")
+
+        if (at_least is not None and at_least < 0) or (at_most is not None and at_most < 0):
+            raise ValueError("at_least and at_most must not be negative.")
+
+        if at_least is not None and at_most is not None and at_least > at_most:
+            raise ValueError("at_least must not be greater than at_most.")
 
         # Phase 2: flag-kind inference.
         self.is_flag, self._flag_needs_value = self._infer_flag_kind(
@@ -3692,6 +3705,20 @@ class Option(Parameter):
             return value
 
         # in the normal case, rely on Parameter.process_value
+        countable = value is UNSET or isinstance(value, (list, tuple))
+
+        if self.multiple and countable and not ctx.resilient_parsing:
+            count = 0 if value is UNSET else len(value)
+
+            if self.at_least is not None and count < self.at_least:
+                raise BadParameter(
+                    f"expected at least {self.at_least} values, got {count}.", ctx=ctx, param=self
+                )
+
+            if self.at_most is not None and count > self.at_most:
+                raise BadParameter(
+                    f"expected at most {self.at_most} values, got {count}.", ctx=ctx, param=self
+                )
         return super().process_value(ctx, value)
 
 
PRISM_REFERENCE_PATCH
