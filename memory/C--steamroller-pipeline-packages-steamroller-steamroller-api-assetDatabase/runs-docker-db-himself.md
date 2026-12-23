---
name: runs-docker-db-himself
description: User runs Docker / DB commands himself; assistant should not execute them
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 958c55f1-20fe-41a3-b57c-49df501c1eaa
---

The user prefers to run **Docker and database commands himself** (migrations, psql/pgAdmin,
spinning containers, even ephemeral verification containers). He repeatedly interrupts
assistant attempts to run `docker`/DB commands.

**Why:** He wants control over what touches his environment (the real DB is external at
`10.100.0.43`) and over when/how things run.

**How to apply:** Produce the files/SQL/commands and hand them over with clear run
instructions; do NOT execute `docker`, `run_migrations.py`, psql, or DB-touching commands
yourself. For syntax/import verification, describe how he can run it (or do a pure
read-only static review) rather than launching containers. Reading code with Read/Grep is fine.

See [[step-layer-migration]].
