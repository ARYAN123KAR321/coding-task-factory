#!/bin/bash
set -euo pipefail

cat > /tmp/reference.patch <<'CODETASK_FACTORY_PATCH_EOF'
diff --git a/src/click/core.py b/src/click/core.py
index e630501..f6fb25b 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1841,9 +1841,25 @@ class Group(MultiCommand):
         #: The registered subcommands by their exported names.
         self.commands: t.MutableMapping[str, Command] = commands
 
-    def add_command(self, cmd: Command, name: t.Optional[str] = None) -> None:
+        #: Maps an alias to the real name of the command it stands for.
+        self.command_aliases: t.Dict[str, str] = {}
+
+        for cmd_name, cmd in list(self.commands.items()):
+            for alias in getattr(cmd, "aliases", ()) or ():
+                self.command_aliases[alias] = cmd_name
+
+    def add_command(
+        self,
+        cmd: Command,
+        name: t.Optional[str] = None,
+        aliases: t.Optional[t.Sequence[str]] = None,
+    ) -> None:
         """Registers another :class:`Command` with this group.  If the name
         is not provided, the name of the command is used.
+
+        :param aliases: Extra names that resolve to this command when typed on
+            the command line. Aliases are never shown in help output or listed
+            by :meth:`list_commands`.
         """
         name = name or cmd.name
         if name is None:
@@ -1851,6 +1867,15 @@ class Group(MultiCommand):
         _check_multicommand(self, name, cmd, register=True)
         self.commands[name] = cmd
 
+        for alias in aliases or ():
+            if alias in self.commands:
+                raise TypeError(
+                    f"Alias {alias!r} for command {name!r} collides with an"
+                    " existing command name."
+                )
+
+            self.command_aliases[alias] = name
+
     @t.overload
     def command(self, __func: t.Callable[..., t.Any]) -> Command: ...
 
@@ -1953,7 +1978,17 @@ class Group(MultiCommand):
         return decorator
 
     def get_command(self, ctx: Context, cmd_name: str) -> t.Optional[Command]:
-        return self.commands.get(cmd_name)
+        cmd = self.commands.get(cmd_name)
+
+        if cmd is not None:
+            return cmd
+
+        alias_target = self.command_aliases.get(cmd_name)
+
+        if alias_target is not None:
+            return self.commands.get(alias_target)
+
+        return None
 
     def list_commands(self, ctx: Context) -> t.List[str]:
         return sorted(self.commands)
CODETASK_FACTORY_PATCH_EOF

cd /app
git apply --whitespace=nowarn /tmp/reference.patch
