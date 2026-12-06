#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/__init__.py b/src/click/__init__.py
index a34ab02..1b30a79 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -56,6 +56,8 @@ from .termui import unstyle as unstyle
 from .types import BOOL as BOOL
 from .types import Choice as Choice
 from .types import DateTime as DateTime
+from .types import DURATION as DURATION
+from .types import Duration as Duration
 from .types import File as File
 from .types import FLOAT as FLOAT
 from .types import FloatRange as FloatRange
diff --git a/src/click/types.py b/src/click/types.py
index b6e98a9..c87eff1 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -4,11 +4,13 @@ import abc
 import collections.abc as cabc
 import enum
 import os
+import re
 import stat
 import sys
 import typing as t
 import uuid
 from datetime import datetime
+from datetime import timedelta
 from gettext import gettext as _
 from gettext import ngettext
 
@@ -907,6 +909,121 @@ class UUIDParameterType(ParamType[uuid.UUID]):
         return "UUID"
 
 
+class DurationInfoDict(ParamTypeInfoDict):
+    min: float | None
+    max: float | None
+
+
+_DURATION_UNITS_US: dict[str, int] = {
+    "w": 7 * 24 * 3600 * 1_000_000,
+    "d": 24 * 3600 * 1_000_000,
+    "h": 3600 * 1_000_000,
+    "m": 60 * 1_000_000,
+    "s": 1_000_000,
+    "ms": 1_000,
+}
+_DURATION_TOKEN = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|[wdhms])?", re.IGNORECASE)
+
+
+class Duration(ParamType[timedelta]):
+    """Parses a human-friendly duration such as ``90``, ``30s``, ``1h30m`` or
+    ``1.5h`` into a :class:`datetime.timedelta`.
+
+    A duration is one or more ``<number><unit>`` terms, optionally separated by
+    whitespace. The units are ``w`` (weeks), ``d`` (days), ``h`` (hours), ``m``
+    (minutes), ``s`` (seconds) and ``ms`` (milliseconds), case-insensitive. A
+    bare number with no unit means seconds. Numbers may be fractional, and each
+    unit may be used at most once. Negative durations are not accepted.
+
+    :param min: The shortest accepted duration, as a :class:`~datetime.timedelta`.
+    :param max: The longest accepted duration, as a :class:`~datetime.timedelta`.
+
+    .. versionadded:: 8.6
+    """
+
+    name = "duration"
+
+    def __init__(self, min: timedelta | None = None, max: timedelta | None = None):
+        self.min = min
+        self.max = max
+
+    def to_info_dict(self) -> DurationInfoDict:
+        info_dict = t.cast("DurationInfoDict", super().to_info_dict())
+        info_dict["min"] = None if self.min is None else self.min.total_seconds()
+        info_dict["max"] = None if self.max is None else self.max.total_seconds()
+        return info_dict
+
+    def _parse(self, text: str) -> timedelta | None:
+        stripped = text.strip()
+        if not stripped:
+            return None
+
+        total_us = 0
+        seen: set[str] = set()
+        pos = 0
+        while pos < len(stripped):
+            match = _DURATION_TOKEN.match(stripped, pos)
+            if match is None:
+                return None
+            number, unit = match.groups()
+            unit = (unit or "s").lower()
+            if unit in seen or (match.group(2) is None and pos != 0):
+                return None
+            if match.group(2) is None and match.end() != len(stripped):
+                return None
+            seen.add(unit)
+            whole, _sep, fraction = number.partition(".")
+            denominator = 10 ** len(fraction)
+            numerator = int(whole + fraction) * _DURATION_UNITS_US[unit]
+            # Integer arithmetic, rounding half up to whole microseconds.
+            total_us += (2 * numerator + denominator) // (2 * denominator)
+            pos = match.end()
+            while pos < len(stripped) and stripped[pos].isspace():
+                pos += 1
+
+        return timedelta(microseconds=total_us)
+
+    def convert(
+        self, value: timedelta | str, param: Parameter | None, ctx: Context | None
+    ) -> timedelta:
+        if isinstance(value, timedelta):
+            duration = value
+        else:
+            parsed = self._parse(str(value))
+            if parsed is None:
+                self.fail(
+                    _("{value!r} is not a valid duration.").format(value=value),
+                    param,
+                    ctx,
+                )
+            duration = parsed
+
+        if self.min is not None and duration < self.min:
+            self.fail(
+                _("{value!r} is shorter than the minimum duration of {min}.").format(
+                    value=value, min=self.min
+                ),
+                param,
+                ctx,
+            )
+
+        if self.max is not None and duration > self.max:
+            self.fail(
+                _("{value!r} is longer than the maximum duration of {max}.").format(
+                    value=value, max=self.max
+                ),
+                param,
+                ctx,
+            )
+
+        return duration
+
+    def __repr__(self) -> str:
+        if self.min is None and self.max is None:
+            return "DURATION"
+        return f"Duration(min={self.min!r}, max={self.max!r})"
+
+
 class FileInfoDict(ParamTypeInfoDict):
     mode: str
     encoding: str | None
@@ -1381,6 +1498,9 @@ def convert_type(
     if guessed is bool:
         return BOOL
 
+    if guessed is timedelta:
+        return DURATION
+
     if is_guessed:
         return STRING
 
@@ -1429,6 +1549,13 @@ BOOL: t.Final[BoolParamType] = BoolParamType()
 #: A UUID parameter.
 UUID: t.Final[UUIDParameterType] = UUIDParameterType()
 
+#: A parameter type that parses durations such as ``1h30m`` into
+#: :class:`datetime.timedelta`. It is selected automatically for
+#: ``type=datetime.timedelta`` and for ``timedelta`` defaults.
+#:
+#: .. versionadded:: 8.6
+DURATION: t.Final[Duration] = Duration()
+
 
 class OptionHelpExtra(t.TypedDict, total=False):
     envvars: tuple[str, ...]
PRISM_REFERENCE_PATCH
