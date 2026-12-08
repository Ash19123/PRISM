#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/termui.py b/src/click/termui.py
index 8fe0085..a3683f4 100644
--- a/src/click/termui.py
+++ b/src/click/termui.py
@@ -293,6 +293,7 @@ def confirm(
     prompt_suffix: str = ": ",
     show_default: bool = True,
     err: bool = False,
+    attempts: int | None = None,
 ) -> bool:
     """Prompts for confirmation (yes/no question).
 
@@ -318,6 +319,10 @@ def confirm(
     .. versionadded:: 4.0
         Added the ``err`` parameter.
     """
+    if attempts is not None and attempts < 1:
+        raise ValueError("attempts must be at least 1.")
+
+    rejected = 0
     prompt = _build_prompt(
         text,
         prompt_suffix,
@@ -338,6 +343,10 @@ def confirm(
             rv = default
         else:
             echo(_("Error: invalid input"), err=err)
+            rejected += 1
+
+            if attempts is not None and rejected >= attempts:
+                raise Abort()
             continue
         break
     if abort and not rv:
PRISM_REFERENCE_PATCH
