#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/types.py b/src/click/types.py
index b6e98a9..16bbc96 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -1115,7 +1115,16 @@ class Path(ParamType[_PathT_co, str | os.PathLike[str]], t.Generic[_PathT_co]):
         allow_dash: bool = False,
         path_type: type[_PathT_co] | None = None,
         executable: bool = False,
+        constraints: t.Any = (),
     ) -> None:
+        if callable(constraints):
+            constraints = (constraints,)
+
+        self.constraints = tuple(constraints)
+
+        for check in self.constraints:
+            if not callable(check):
+                raise TypeError(f"constraints must be callable, got {check!r}.")
         self.exists = exists
         self.file_okay = file_okay
         self.dir_okay = dir_okay
@@ -1250,6 +1259,25 @@ class Path(ParamType[_PathT_co, str | os.PathLike[str]], t.Generic[_PathT_co]):
         type = "dir" if self.dir_okay and not self.file_okay else "file"
         return [CompletionItem(incomplete, type=type)]
 
+    def __call__(
+        self,
+        value: t.Any,
+        param: Parameter | None = None,
+        ctx: Context | None = None,
+    ) -> t.Any:
+        result: t.Any = super().__call__(value, param, ctx)
+
+        if result is None:
+            return None
+
+        for check in self.constraints:
+            message = check(result)
+
+            if message is not None:
+                self.fail(message, param, ctx)
+
+        return result
+
 
 class TupleInfoDict(ParamTypeInfoDict):
     types: cabc.Sequence[ParamTypeInfoDict]
PRISM_REFERENCE_PATCH
