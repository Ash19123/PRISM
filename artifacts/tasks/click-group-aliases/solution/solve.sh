#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'PRISM_REFERENCE_PATCH'
diff --git a/src/click/core.py b/src/click/core.py
index e4b6b57..d330b26 100644
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1750,6 +1750,10 @@ class Group(Command):
         #: The registered subcommands by their exported names.
         self.commands = commands
 
+        #: Alternative names for registered subcommands, mapping each alias to
+        #: the exported name of the command it refers to.
+        self.aliases: dict[str, str] = {}
+
         if no_args_is_help is None:
             no_args_is_help = not invoke_without_command
 
@@ -1800,15 +1804,46 @@ class Group(Command):
         info_dict.update(commands=commands, chain=self.chain)
         return info_dict
 
-    def add_command(self, cmd: Command, name: str | None = None) -> None:
+    def add_command(
+        self,
+        cmd: Command,
+        name: str | None = None,
+        *,
+        aliases: cabc.Iterable[str] | None = None,
+    ) -> None:
         """Registers another :class:`Command` with this group.  If the name
         is not provided, the name of the command is used.
+
+        :param aliases: Additional names that invoke the same command. Aliases
+            are not listed as separate commands in the help output; they are
+            shown next to the command's name instead.
+        :raises ValueError: If an alias is empty, repeated, or already used as
+            the name or alias of another command in this group.
+
+        .. versionchanged:: 8.6
+            Added the ``aliases`` parameter.
         """
         name = name or cmd.name
         if name is None:
             raise TypeError("Command has no name.")
+
+        alias_names = list(aliases or ())
+        for alias in alias_names:
+            if not alias:
+                raise ValueError("Command aliases must not be empty.")
+            if alias == name:
+                raise ValueError(f"Alias {alias!r} is the same as the command name.")
+            if alias in self.commands or alias in self.aliases:
+                raise ValueError(
+                    f"Alias {alias!r} conflicts with an existing command or alias."
+                )
+        if len(set(alias_names)) != len(alias_names):
+            raise ValueError("Command aliases must be unique.")
+
         _check_nested_chain(self, name, cmd, register=True)
         self.commands[name] = cmd
+        for alias in alias_names:
+            self.aliases[alias] = name
 
     @t.overload
     def command(self, __func: t.Callable[..., t.Any]) -> Command: ...
@@ -1837,6 +1872,7 @@ class Group(Command):
         """
         from .decorators import command
 
+        aliases = kwargs.pop("aliases", None)
         func: t.Callable[..., t.Any] | None = None
 
         if args and callable(args[0]):
@@ -1851,7 +1887,7 @@ class Group(Command):
 
         def decorator(f: t.Callable[..., t.Any]) -> Command:
             cmd: Command = command(*args, **kwargs)(f)
-            self.add_command(cmd)
+            self.add_command(cmd, aliases=aliases)
             return cmd
 
         if func is not None:
@@ -1886,6 +1922,7 @@ class Group(Command):
         """
         from .decorators import group
 
+        aliases = kwargs.pop("aliases", None)
         func: t.Callable[..., t.Any] | None = None
 
         if args and callable(args[0]):
@@ -1903,7 +1940,7 @@ class Group(Command):
 
         def decorator(f: t.Callable[..., t.Any]) -> Group:
             cmd: Group = group(*args, **kwargs)(f)
-            self.add_command(cmd)
+            self.add_command(cmd, aliases=aliases)
             return cmd
 
         if func is not None:
@@ -1958,12 +1995,18 @@ class Group(Command):
 
     def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
         """Given a context and a command name, this returns a :class:`Command`
-        object if it exists or returns ``None``.
+        object if it exists or returns ``None``. Aliases registered with
+        :meth:`add_command` resolve to the command they refer to.
         """
-        return self.commands.get(cmd_name)
+        cmd = self.commands.get(cmd_name)
+        if cmd is None and cmd_name in self.aliases:
+            cmd = self.commands.get(self.aliases[cmd_name])
+        return cmd
 
     def list_commands(self, ctx: Context) -> list[str]:
-        """Returns a list of subcommand names in the order they should appear."""
+        """Returns a list of subcommand names in the order they should appear.
+        Aliases are not included.
+        """
         return sorted(self.commands)
 
     def collect_usage_pieces(self, ctx: Context) -> list[str]:
@@ -1997,7 +2040,9 @@ class Group(Command):
             rows = []
             for subcommand, cmd in commands:
                 help = cmd.get_short_help_str(limit)
-                rows.append((subcommand, help))
+                aliases = [a for a, target in self.aliases.items() if target == subcommand]
+                label = f"{subcommand} ({', '.join(aliases)})" if aliases else subcommand
+                rows.append((label, help))
 
             if rows:
                 with formatter.section(_("Commands")):
@@ -2109,6 +2154,8 @@ class Group(Command):
             if _split_opt(cmd_name)[0]:
                 self.parse_args(ctx, args)
             raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
+        if cmd is not None and cmd_name not in self.commands:
+            cmd_name = self.aliases.get(cmd_name, cmd_name)
         return cmd_name if cmd else None, cmd, args[1:]
 
     def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]:
PRISM_REFERENCE_PATCH
