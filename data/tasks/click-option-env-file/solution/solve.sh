#!/bin/bash
set -euo pipefail

cat > /tmp/reference.patch <<'CODETASK_FACTORY_PATCH_EOF'
diff --git a/src/click/core.py b/src/click/core.py
index e630501..fe68b63 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -2530,6 +2530,7 @@ class Option(Parameter):
         hidden: bool = False,
         show_choices: bool = True,
         show_envvar: bool = False,
+        env_file: t.Union[str, "os.PathLike[str]", None] = None,
         **attrs: t.Any,
     ) -> None:
         if help:
@@ -2608,6 +2609,19 @@ class Option(Parameter):
         self.show_choices = show_choices
         self.show_envvar = show_envvar
 
+        self.env_file = env_file
+
+        if __debug__ and env_file is not None:
+            if self.envvar is None:
+                raise TypeError(
+                    "'env_file' requires 'envvar' to be set."
+                )
+
+            if self.is_flag:
+                raise TypeError(
+                    "'env_file' is not valid for flags."
+                )
+
         if __debug__:
             if self.nargs == -1:
                 raise TypeError("nargs=-1 is not supported for options.")
@@ -2915,6 +2929,23 @@ class Option(Parameter):
             if rv:
                 return rv
 
+        if self.env_file is not None:
+            try:
+                file_values = _parse_env_file(self.env_file)
+            except OSError:
+                file_values = {}
+
+            names = self.envvar
+
+            if isinstance(names, str):
+                names = [names]
+
+            for name in names or ():
+                file_value = file_values.get(name)
+
+                if file_value:
+                    return file_value
+
         return None
 
     def value_from_envvar(self, ctx: Context) -> t.Optional[t.Any]:
@@ -3045,3 +3076,41 @@ class Argument(Parameter):
 
     def add_to_parser(self, parser: OptionParser, ctx: Context) -> None:
         parser.add_argument(dest=self.name, nargs=self.nargs, obj=self)
+
+
+def _parse_env_file(path):
+    """Read a shell-style ``KEY=value`` file into a dictionary.
+
+    Blank lines and ``#`` comments are ignored, an optional leading ``export``
+    prefix is dropped, the first ``=`` splits key from value, and a surrounding
+    matching quote pair is removed from the value.
+    """
+    values = {}
+
+    with open(path, encoding="utf-8") as fh:
+        for raw in fh:
+            line = raw.strip()
+
+            if not line or line.startswith("#"):
+                continue
+
+            if line.startswith("export "):
+                line = line[len("export ") :].lstrip()
+
+            if "=" not in line:
+                continue
+
+            key, _, value = line.partition("=")
+            key = key.strip()
+
+            if not key:
+                continue
+
+            value = value.strip()
+
+            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
+                value = value[1:-1]
+
+            values[key] = value
+
+    return values
\ No newline at end of file
CODETASK_FACTORY_PATCH_EOF

cd /app
git apply --whitespace=nowarn /tmp/reference.patch
