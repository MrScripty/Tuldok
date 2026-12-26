# Optional record of where Tuldok's time goes

Off unless you turn it on. It records how long each `python -m tuldok_project`
command and each request to a served project folder took, and what the time was
spent on, so that you can see what is worth making faster.

## Record

Set `TULDOK_USAGE_LOG` to an absolute path in a directory of your own, for the
app and for the shells or agents that run commands:

```sh
export TULDOK_USAGE_LOG=~/.local/share/tuldok/usage.jsonl
```

Unset it to stop. An app reads its environment when it starts, so restart it
after either. Recording skips an unwritable path, a pipe, a symbolic link or
an existing file that you do not own or that grants access to others. Use a
private regular file (mode `0600`). Recording failures leave the call unchanged.

## See

```sh
python -m tuldok_project.usage_report ~/.local/share/tuldok/usage.jsonl -o usage.html
```

The page is one local file and uses no network. Choose a period and a caller at
the top. The commands that builds run are left out until you include them.

## What a line holds

| Field | Meaning |
| --- | --- |
| `at`, `ms` | when the call started, and how long it took |
| `surface`, `name` | `command` or `app`, and which command or operation |
| `caller` | `agent`, `person`, `script` or `unknown` |
| `session` | a short digest that tells one caller's calls from another's |
| `outcome` | `done`, `refused` or `failed` |
| `stages` | milliseconds in `startup`, `database`, `files` (file verification and hashing), `git`, `waiting` (for another request) and `command` (what a build ran); the rest is Tuldok's own work |

No arguments, paths, definition names, results or messages are kept. The file is
readable by you alone. At 16 MB it becomes `<name>.1`, replacing the one before.

## Limits

- A command counts as an agent's when Claude Code or Codex set their variables,
  as a person's when it has a terminal, and otherwise as a script's. A request
  counts as a person's when it used the owner's sign-in, whoever sent it.
- A process's start is known to 10 ms.
- `serve.predict` never names the model. The app without a project folder, its
  page files and its background work are not recorded. A command stopped by
  `kill -9` leaves no line.
- The [MCP observer](mcp-observer.md) is separate. It records the protocol
  exchange of one bridge, not what Tuldok did with the time.
