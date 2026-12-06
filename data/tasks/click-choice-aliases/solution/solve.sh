#!/bin/bash
set -euo pipefail

cat > /tmp/reference.patch <<'CODETASK_FACTORY_PATCH_EOF'
diff --git a/src/click/types.py b/src/click/types.py
index a70fd58..fa77b50 100644
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -243,10 +243,32 @@ class Choice(ParamType):
 
     name = "choice"
 
-    def __init__(self, choices: t.Sequence[str], case_sensitive: bool = True) -> None:
+    def __init__(
+        self,
+        choices: t.Sequence[str],
+        case_sensitive: bool = True,
+        aliases: t.Optional[t.Mapping[str, t.Union[str, t.Sequence[str]]]] = None,
+    ) -> None:
         self.choices = choices
         self.case_sensitive = case_sensitive
 
+        normalized: t.Dict[str, t.Tuple[str, ...]] = {}
+
+        for alias, target in (aliases or {}).items():
+            if isinstance(target, str):
+                targets: t.Tuple[str, ...] = (target,)
+            else:
+                targets = tuple(target)
+
+            if not any(choice in choices for choice in targets):
+                raise ValueError(
+                    f"Alias {alias!r} does not map to any declared choice."
+                )
+
+            normalized[alias] = targets
+
+        self.aliases: t.Dict[str, t.Tuple[str, ...]] = normalized
+
     def to_info_dict(self) -> t.Dict[str, t.Any]:
         info_dict = super().to_info_dict()
         info_dict["choices"] = self.choices
@@ -293,6 +315,11 @@ class Choice(ParamType):
         if normed_value in normed_choices:
             return normed_choices[normed_value]
 
+        alias_hit = self._match_alias(normed_value, ctx)
+
+        if alias_hit is not None:
+            return alias_hit
+
         choices_str = ", ".join(map(repr, self.choices))
         self.fail(
             ngettext(
@@ -306,6 +333,35 @@ class Choice(ParamType):
 
     def __repr__(self) -> str:
         return f"Choice({list(self.choices)})"
+    def _match_alias(self, normed_value: t.Any, ctx: t.Optional["Context"]) -> t.Optional[str]:
+        """Resolve an alias to a canonical choice, or ``None``.
+
+        The alias key is normalised with the same rules as a plain choice --
+        ``token_normalize_func`` first, then casefolding when
+        ``case_sensitive`` is false -- so aliases match exactly the way the
+        values they stand for would. When an alias maps to several choices the
+        first one that is actually declared wins.
+        """
+        if not self.aliases:
+            return None
+
+        for alias, targets in self.aliases.items():
+            key = alias
+
+            if ctx is not None and ctx.token_normalize_func is not None:
+                key = ctx.token_normalize_func(alias)
+
+            if not self.case_sensitive:
+                key = str(key).casefold()
+
+            if key == normed_value:
+                for canonical in targets:
+                    if canonical in self.choices:
+                        return canonical
+
+                return None
+
+        return None
 
     def shell_complete(
         self, ctx: "Context", param: "Parameter", incomplete: str
CODETASK_FACTORY_PATCH_EOF

cd /app
git apply --whitespace=nowarn /tmp/reference.patch
