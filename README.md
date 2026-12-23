# claude

Personal archive of Claude context (memory, project guides, docs), so it survives
machines and sessions. Personal GitHub only (`jbovio <jbovio001@gmail.com>`);
work code repos stay on the office git — never mix them.

## Layout

- `memory/<project>/` — mirror of `%USERPROFILE%\.claude\projects\<project>\memory`
  for **every** project that has memory. Folder name = Claude's project id (the original
  path with `\` and `:` turned into `-`). Each has a `MEMORY.md` index.
- `Asset_Library/` — Steamroller asset database / asset_library: CLAUDE.md copies + docs.
  See `Asset_Library/CLAUDE.md`.
- `UE SRS/` — Unreal DevJam notes and guides.

## Updating

```powershell
.\sync.ps1                 # copy only
.\sync.ps1 -Commit         # copy + commit if anything changed
.\sync.ps1 -Commit -Push   # ... and push
```

`sync.ps1` discovers new projects automatically (add names to `$Exclude` to skip one),
removes folders of projects whose memory is gone, runs every `*/sync_context.ps1`,
and refuses to commit if it finds something that looks like a secret.

To add another topic folder with external docs, create `<Folder>/sync_context.ps1`
(copy `Asset_Library/sync_context.ps1` as a template).

Not stored here on purpose: `.credentials.json`, `.env` files, session transcripts (`*.jsonl`).
