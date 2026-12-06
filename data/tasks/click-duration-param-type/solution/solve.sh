#!/bin/bash
set -euo pipefail

cat > /tmp/reference.patch <<'CODETASK_FACTORY_PATCH_EOF'
diff --git a/src/click/__init__.py b/src/click/__init__.py
index 2610d0e..83d876c 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -64,6 +64,7 @@ from .types import Path as Path
 from .types import STRING as STRING
 from .types import Tuple as Tuple
 from .types import UNPROCESSED as UNPROCESSED
+from .types import Duration as Duration
 from .types import UUID as UUID
 from .utils import echo as echo
 from .utils import format_filename as format_filename
diff --git a/src/click/types.py b/src/click/types.py
index a70fd58..4d2de59 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -1091,3 +1091,187 @@ BOOL = BoolParamType()
 
 #: A UUID parameter.
 UUID = UUIDParameterType()
+
+
+class Duration(ParamType):
+    """Convert a human readable time span into a number of seconds.
+
+    A value is a sequence of ``<quantity><unit>`` pairs separated by
+    whitespace, for example ``1h30m``, ``2 days`` or ``500ms``. The
+    recognised units are:
+
+    =========  ==========
+    Unit       Seconds
+    =========  ==========
+    ``ns``     1e-9
+    ``us``     1e-6
+    ``ms``     1e-3
+    ``s``      1
+    ``m``      60
+    ``h``      3600
+    ``d``      86400
+    ``w``      604800
+    =========  ==========
+
+    Quantities may be integers or floats and may be signed. A bare number
+    with no unit is interpreted using ``default_unit``.
+
+    :param default_unit: Unit applied to a quantity that has none. Defaults
+        to ``"s"``, so ``90`` means ``90s``.
+    :param allow_negative: Whether a negative total is accepted. Defaults to
+        ``True``. When ``False`` a negative value fails validation.
+    :param name: Name of the type used in usage strings and error messages.
+
+    .. versionadded:: 8.2.0
+    """
+
+    #: Unit suffix mapped to its length in seconds.
+    units: t.ClassVar[t.Dict[str, float]] = {
+        "ns": 1e-9,
+        "us": 1e-6,
+        "ms": 1e-3,
+        "s": 1,
+        "m": 60,
+        "h": 3600,
+        "d": 86400,
+        "w": 604800,
+    }
+
+    name = "duration"
+
+    def __init__(
+        self,
+        default_unit: str = "s",
+        allow_negative: bool = True,
+    ) -> None:
+        if default_unit not in self.units:
+            raise ValueError(
+                f"Invalid default unit {default_unit!r}, must be one of"
+                f" {', '.join(sorted(self.units))}."
+            )
+
+        self.default_unit = default_unit
+        self.allow_negative = allow_negative
+
+    def to_info_dict(self) -> t.Dict[str, t.Any]:
+        info_dict = super().to_info_dict()
+        info_dict["default_unit"] = self.default_unit
+        info_dict["allow_negative"] = self.allow_negative
+        return info_dict
+
+    def convert(
+        self, value: t.Any, param: t.Optional["Parameter"], ctx: t.Optional["Context"]
+    ) -> t.Any:
+        if isinstance(value, bool):
+            self.fail(
+                _("{value!r} is not a valid duration.").format(value=value),
+                param,
+                ctx,
+            )
+
+        if isinstance(value, (int, float)):
+            seconds = float(value) * self.units[self.default_unit]
+        else:
+            text = "" if value is None else str(value)
+
+            if not text.strip():
+                self.fail(_("A duration cannot be empty."), param, ctx)
+
+            seconds = self._parse(text, param, ctx)
+
+        if seconds < 0 and not self.allow_negative:
+            self.fail(_("A duration cannot be negative."), param, ctx)
+
+        if seconds == int(seconds):
+            return int(seconds)
+
+        return seconds
+
+    def _parse(self, text: str, param, ctx) -> float:  # type: ignore[override]
+        import re
+
+        pair = re.compile(r"([+-]?\d+(?:\.\d+)?)([A-Za-z]*)")
+        total = 0.0
+        saw_any = False
+
+        for token in text.split():
+            # The whole token must be covered by (number + optional unit)
+            # pairs, or the value is not a duration.
+            covered = "".join(m.group(0) for m in pair.finditer(token))
+
+            if covered != token:
+                self.fail(
+                    _("{value!r} is not a valid duration.").format(value=text),
+                    param,
+                    ctx,
+                )
+
+            for number, unit in pair.findall(token):
+                saw_any = True
+                key = unit.lower() or self.default_unit
+
+                if key not in self.units:
+                    self.fail(
+                        ngettext(
+                            "{unit!r} is not a valid time unit.",
+                            "{unit!r} is not a valid time unit.",
+                            1,
+                        ).format(unit=unit),
+                        param,
+                        ctx,
+                    )
+
+                total += float(number) * self.units[key]
+
+        if not saw_any:
+            self.fail(
+                _("{value!r} is not a valid duration.").format(value=text),
+                param,
+                ctx,
+            )
+
+        return total
+
+    def get_metavar(self, param: "Parameter") -> str:
+        return "DURATION"
+
+    @classmethod
+    def format_duration(cls, seconds: t.Union[int, float]) -> str:
+        """Render *seconds* back into a compact human readable span.
+
+        Only the largest possible units are used and zero components are
+        omitted, so ``5400`` becomes ``1h30m`` and ``86400`` becomes ``1d``.
+        A sub-second remainder is rendered with ``ms``. ``0`` renders as
+        ``0s``.
+        """
+        if seconds == 0:
+            return "0s"
+
+        sign = "-" if seconds < 0 else ""
+        remaining = abs(float(seconds))
+
+        if remaining < 1:
+            milliseconds = round(remaining * 1000)
+            return f"{sign}{milliseconds}ms" if milliseconds else "0s"
+
+        parts = []
+        for key in ("w", "d", "h", "m"):
+            size = cls.units[key]
+            if remaining >= size:
+                count = int(remaining // size)
+                remaining -= count * size
+                parts.append(f"{count}{key}")
+
+        if remaining:
+            if remaining < 1:
+                milliseconds = round(remaining * 1000)
+                if milliseconds:
+                    parts.append(f"{milliseconds}ms")
+            else:
+                rounded = round(remaining, 6)
+                if rounded == int(rounded):
+                    parts.append(f"{int(rounded)}s")
+                else:
+                    parts.append(f"{rounded}s")
+
+        return sign + "".join(parts) if parts else "0s"
\ No newline at end of file
CODETASK_FACTORY_PATCH_EOF

cd /app
git apply --whitespace=nowarn /tmp/reference.patch
