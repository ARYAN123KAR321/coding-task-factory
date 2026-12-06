#!/bin/bash
set -euo pipefail

cat > /tmp/reference.patch <<'CODETASK_FACTORY_PATCH_EOF'
diff --git a/src/click/termui.py b/src/click/termui.py
index c084f19..abafde6 100644
--- a/src/click/termui.py
+++ b/src/click/termui.py
@@ -87,6 +87,7 @@ def prompt(
     show_default: bool = True,
     err: bool = False,
     show_choices: bool = True,
+    max_retries: t.Optional[int] = None,
 ) -> t.Any:
     """Prompts a user for input.  This is a convenience function that can
     be used to prompt a user for input later.
@@ -115,6 +116,15 @@ def prompt(
                          show_choices is true and text is "Group by" then the
                          prompt will be "Group by (day, week): ".
 
+    :param show_choices: Show or hide choices if the passed type is a Choice.
+                         For example if type is a Choice of either day or week,
+                         show_choices is true and text is "Group by" then the
+                         prompt will be "Group by (day, week): ".
+    :param max_retries: Maximum number of invalid inputs to tolerate before
+        giving up and raising :exc:`Abort`. ``None`` (the default) prompts
+        forever, which is the historical behaviour. Only conversion/validation
+        failures count; an empty input that falls back to ``default`` is not a
+        retry.
     .. versionadded:: 8.0
         ``confirmation_prompt`` can be a custom string.
 
@@ -159,6 +169,8 @@ def prompt(
 
         confirmation_prompt = _build_prompt(confirmation_prompt, prompt_suffix)
 
+    retries = 0
+
     while True:
         while True:
             value = prompt_func(prompt)
@@ -174,6 +186,12 @@ def prompt(
                 echo(_("Error: The value you entered was invalid."), err=err)
             else:
                 echo(_("Error: {e.message}").format(e=e), err=err)
+
+            retries += 1
+
+            if max_retries is not None and retries >= max_retries:
+                raise Abort()
+
             continue
         if not confirmation_prompt:
             return result
CODETASK_FACTORY_PATCH_EOF

cd /app
git apply --whitespace=nowarn /tmp/reference.patch
