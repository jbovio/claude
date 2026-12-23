# Permissions

**What this is about.** Who may see and change what in the asset database, how
the API decides it on every request, where each rule is stored, and the exact
commands to grant and revoke access (scripts and SQL), with or without the
ShotGrid sync.

**When you need it.** Someone cannot see or publish something they should (or
can when they should not); a new person or show starts; you switch a
permission mode on an environment; you want to test the rules with your own
account.

The reference of every variable and route is in the package `README.md`
("Authentication", "Authorization", "ShotGrid sync"). This guide is the
operator's view.

## Open questions

- Who besides the pipeline lead holds the global role `admin` on each
  environment? As of 2026-11-09 the sandbox has **no admin at all** (the only
  one was revoked for a test): admin-only routes are closed there until
  `grant_role.sql` is run. Keep at least two admins per environment.
- Which environments run `AUTHZ_MODE=enforce`, and since when? Record it in
  [ENVIRONMENTS.md](ENVIRONMENTS.md).
- Is the `sgsync` service running on each Stack (`docker compose --profile
  sgsync up -d`)? Without it the ShotGrid memberships only change when someone
  runs the sync by hand.
- The shared project: on which environments was `SHARE` created and then
  renamed `public` (`_support_009/rename_share_to_public.sql`, migration 009)?
  On 2026-11-09 the sandbox had migration 005 applied but no `SHARE` project;
  whether 009 is applied on `asset_sandbox` is unconfirmed (2026-12-15, see
  [MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)).

---

## 1. The model in one page

Every request answers three questions, in this order:

| # | Question | Decided by | Stored in | Fails with |
|---|---|---|---|---|
| 1 | **Who are you?** | the SRA token (`app/auth.py`, `AUTH_MODE`) | SRA auth server + `"user"."user"` (email) | `401` |
| 2 | **What may you do in this project?** | your role in the project, or global admin (`app/authz.py`, `AUTHZ_MODE`) | `project.project_user`, `"user".user_global_role` | `403` |
| 3 | **May this go into / come from this library?** | the library rules | `library.library_project` (`AUTHZ_LIBRARY_MODE`), `library.library_user` (`AUTHZ_MODE`) | `403` |

Two more layers protect the service itself and are the same for every person:
the PostgreSQL user of the API ([section 9](#9-layer-3--postgresql-user)) and
the file shares mounted in the container ([section 10](#10-layer-4--filesystem)).

### Roles

Lowest to highest: **`viewer`** < **`publisher`** < **`supervisor`** < **`admin`**.

| Role | In a project it allows |
|---|---|
| `viewer` | read the project's assets, assemblies, shots... (catalog, entity `GET` routes) |
| `publisher` | the above + publish and change them (entity `PUT`/`POST`/`DELETE`, every `/publish/*`), except the fields below |
| `supervisor` | the above + curate its assets and assemblies: edit their **description**, **type** (asset only), **tags** and **version status**, and **link** them to / unlink them from other projects where the person is also `supervisor` (see [Supervisor](#supervisor)) |
| `admin` (project) | the above + the structural fields of an asset / assembly / version (`name`, `library_id`, `version`) |
| `admin` (**global**, `"user".user_global_role`) | everything, in every project, plus the admin-only routes; not affected by library exceptions |

A person's role in a project is the **highest** of their rows for it. An
unknown role (the seed's legacy `artist`) counts as `viewer`.

### Supervisor

`supervisor` is given **by hand only** (a `manual` row; the ShotGrid sync
gives `publisher`), per project:

```bash
rez env client_database -- assetdb_manager project add --email X --project Olivia --role supervisor --apply
```

| Action | Needs |
|---|---|
| Change `description` / `asset_type_id` (`PUT /assets/<id>`, `PUT /assemblies/<id>` description) | `supervisor` in any project of the entity |
| Set the tags (`PUT /assets/<id>/tags`, `PUT /assemblies/<id>/tags`, body `{"tags": [...]}` replaces them; migration 007) | `supervisor` in any project of the entity |
| Rename / delete a tag everywhere (`PUT /tags/<name>` body `{"name": ...}`, `DELETE /tags/<name>`) | global `admin` (closed while `AUTH_MODE=off`) |
| Set a version status (`PUT /variant-versions/<id>`, `PUT /assembly-variant-versions/<id>`, `{"status": ...}`): one of `GET /version-statuses` (`type.version_status`: `wip`, `review`, `approved`, `published`, `deprecated`) | `supervisor` in any project of the version's asset / assembly |
| Change `sg_id` / `modified_by` (written by the publish tools) | `publisher`, as before |
| Change `name` / `library_id` / a version's `version` | `admin` (project or global) |
| Link to project B (`POST /asset-projects`, `POST /assemblies/<id>/projects`) | `supervisor` in any project of the entity **and** in B, **and** the pair B -> the entity's library (`library.library_project`, applies to admins too). When B is the shared project (`public`): only `supervisor` in the entity, see [Public / Private](#public--private-the-shared-project-renamed-public) |
| Delete an EMPTY assembly (`DELETE /assemblies/<id>`: no variant, no motion; undoes a reserved name) | its creator (`created_by`), else `supervisor` in any of its projects. With variants or motions: `409`, never deleted |
| Unlink from project B (`DELETE /asset-projects/<id>`, `DELETE /assemblies/<id>/projects/<B>`) | `supervisor` in any project of the entity and in B (the last project cannot be removed: trigger for assets, `409` for assemblies) |
| Link / unlink MANY to project B (`POST /project-links`, the Asset Library's multi-selection) | the same rules, checked **per item**: what passes is applied, the rest is reported with its reason (`forbidden`, `last_project`, ...); `dry_run: true` only reports |

An asset / assembly without project (shared) is curated by global admins
only. `GET /asset-database/me` lists the caller's `curate_projects` (where
they are `supervisor` or more) for the Asset Library, and `library_access`:
every library with what the caller gets there (`read`: `all` = admin or
member, `projects` = their projects' entries only, `hidden` = a `none` row or
a private library they are not in; `publish_projects`: their projects that may
publish into it). The Asset Library's user panel shows it.

### Where access comes from

| Source | Table / setting | Written by | Removed by |
|---|---|---|---|
| ShotGrid membership | `project.project_user`, `source='shotgrid'` | the ShotGrid sync, from `HumanUser.projects` | the sync, when ShotGrid no longer has it |
| Manual membership | `project.project_user`, `source='manual'` | an admin (script, API or SQL) | an admin; **the sync never touches it** |
| Global admin | `"user".user_global_role` | SQL only (`grant_role.sql`) | SQL only (`revoke_role.sql`) |
| Library of a project | `library.library_project` (migration 004) | an admin (`assetdb_manager library link`, or `assign_project.sql`) | an admin (`library unlink`, or `unassign_project.sql`) |
| Library exception / member of a person | `library.library_user` (migration 005) | an admin (script, API or SQL) | an admin |
| Library public / private | `library.library.visibility` (migration 006) | an admin (script, API or SQL) | an admin |
| Shared project | `AUTHZ_SHARED_PROJECT=public` on the API (`SHARE` before migration 009's rename) | `.env` of the Stack | `.env` of the Stack |

Rule of thumb: **normal access comes from ShotGrid** (add the person to the
show there); everything else is an exception kept by hand.

### Libraries

A library is where files live (`library.library`, e.g. `steamroller`). Every
asset, assembly, shot and sequence belongs to one library. A library is
**public** or **private** (`library.library.visibility`, migration 006):

| Visibility | Who sees the library |
|---|---|
| `public` (default) | everybody, through their projects (plus the exceptions below) |
| `private` | **only its members** (a `viewer` row in `library.library_user`) and the global admins. For everybody else it does not exist: nothing in the catalog, `403` on its entities, publishing into it refused, whatever their projects say. Members read **everything** of it |

Use `private` for "only these people" (e.g. the `pipeline` library): list the
members, make it private. Publishing into a private library still needs, as
in any library, `publisher` in a project paired with it.

Two more rules use libraries:

- **Project -> library** (`library.library_project`): *where a project may
  publish*. A publish whose project has no pair with the destination library is
  refused. It is a rule on the data, so it applies to **admins too**. It does
  not decide what anybody sees.
- **Person -> library** (`library.library_user`): an *exception* for one person:
  - `none`: the library is **hidden** from them: nothing of it in the catalog,
    `403` on its entities, publishing into it refused, even when their projects
    are in it;
  - `viewer`: they may **read everything** of the library, whatever project it
    belongs to (writing and publishing still need the project role);
  - no row: the normal rules.
  Global admins are not affected by these rows.

What a person sees is the sum of their projects' assets, the shared assets,
and their `viewer` libraries, minus their `none` libraries and the private
libraries they are not a member of. In a private library a `viewer` row *is*
the membership.

### Shared assets and the SHARE project

An asset or assembly with **no project at all** is *shared*: every identified
user may read it, only admins may change it.

The shared project gives those assets an owner. It was created as `SHARE`
(migration 005) and is renamed `public` with migration 009 (next section);
below, "SHARE" means whichever name `AUTHZ_SHARED_PROJECT` gives. With it set:

- every identified user is `viewer` in SHARE without any row (it shows in
  `whoami.py`);
- a publish **without `project_id`** goes into SHARE (the schema needs a project
  on every published version);
- publishing into SHARE needs `publisher` there, given by hand;
- SHARE is not a ShotGrid project (`sg_id = -1`); the sync never deletes it.

### Public / Private (the shared project renamed `public`)

PIPELINE-2277: the shared project is renamed **`public`**
(`_support_009/rename_share_to_public.sql`, then `AUTHZ_SHARED_PROJECT=public`)
and the Asset Library shows its link as a **Visibility** switch in Details,
never as a project chip:

- **Public** = linked to `public`: every identified user reads it.
  **Private** = not linked: only the members of its projects.
- Switching needs `supervisor` in one of the entity's projects (admins: any).
  No role in `public` and no library pair are needed for it
  (`authz.require_link`); the library's own visibility and the per-user
  exceptions still apply to readers.
- An entity keeps at least one project: when `public` is its only project,
  "Make private" asks for the project that keeps it, links that one first and
  then removes `public`. A supervisor of nothing but `public` cannot change it
  (only admins).
- `GET /me` returns `shared_project` so the page knows which project is the
  switch.
- Migration 009 adds `asset.asset.is_public` / `assembly.assembly.is_public`,
  a **record only**, kept by triggers on the link tables (TRUE while linked to
  the project `project.shared_project_name()` names, `'public'`). Nothing reads
  it for access. After a rename: `SELECT project.refresh_is_public();`.

---

## 2. How a request is decided

```mermaid
flowchart TD
    A[Request] --> B{Valid SRA token?}
    B -- "no (AUTH_MODE=enforce)" --> X401[401]
    B -- yes --> C{Email in user table?}
    C -- no --> XNO[no identity: every check denies in enforce]
    C -- yes --> D{Global admin?}
    D -- yes --> LIBPAIR
    D -- no --> E{"Library exception for the target library? (a private library without a row counts as none)"}
    E -- none --> X403a[403 hidden]
    E -- "viewer and a read" --> OK[allowed]
    E -- "no row / viewer and a write" --> F{Role in ANY project of the entity >= needed?}
    F -- yes --> LIBPAIR
    F -- no --> G{Entity without project and a read?}
    G -- yes --> OK
    G -- no --> X403b[403 needs role in project]
    LIBPAIR{Publish? Is project -> library pair there?}
    LIBPAIR -- "not a publish, or pair ok" --> OK
    LIBPAIR -- no pair --> X403c[403 may not publish into library, rolled back]
```

What each route checks:

| Route | Needs |
|---|---|
| `GET /asset-database/library/assets` (Asset Library catalog) | identified user; lists their projects' entries + shared + `viewer` libraries, minus `none` libraries; tags of other projects removed. A version published with a project the caller is not in keeps its row but not that project (`published_project_hidden: true`, the Asset Library shows `****`). Admins: everything. Anonymous: `403` |
| `GET`/`HEAD /asset-database/<kind>/<id>/...` | `viewer` in any project of the entity (or a `viewer` library exception) |
| other methods on `/asset-database/<kind>/<id>/...` | `publisher` in any project of the entity; `PUT /assets/<id>` and `/assemblies/<id>` more for some fields ([Supervisor](#supervisor)) |
| `POST /asset-database/asset-projects`, `DELETE /asset-database/asset-projects/<id>`, `POST /asset-database/assemblies/<id>/projects`, `DELETE /asset-database/assemblies/<id>/projects/<project_id>`, `POST /asset-database/project-links` (batch, per item) | `supervisor` in the entity and in the project (+ the library pair to link), see [Supervisor](#supervisor) |
| `GET /asset-database/asset-projects/asset/<id>` / `.../project/<id>` | `viewer` in the asset / in the project |
| `GET /asset-database/assembly-variant-versions/<id>/items` (an assembly recipe) | `viewer` on the assembly (the row above). A **member** the caller may not read (the catalog's rule: its projects, the shared-entity rule, library exceptions) comes back **masked**: names, ids, versions, looks and instance name `null`, `masked: true`, its transform kept. `log`: served in full, the hiding logged |
| `GET /asset-database/assemblies/where-used` | identified user; only the assemblies the caller may read are listed (same rule). Nested assemblies are followed (`transitive`, default on). `log`: served in full, the hiding logged |
| `/asset-database/publish/*` and `.../validate` | `publisher` in the body's `project_id` (SHARE when missing) + the project->library pair + no `none` exception on the destination library. A recipe (assembly / shot / sequence items) may only place members **the caller may read** (the catalog's rule: one of the member's projects, the shared-entity rule, a `viewer` library exception; never a `none` / private library): else `403` naming the members, the publish rolled back. To let someone place it: link the member to one of their projects (Details > Projects, `supervisor`), make it public, add them to its project, or give them `viewer` on its library. Admins: anything |
| `POST /asset-database/assets`, `/assemblies`, `/shots`, `/sequences`, `/episodes` (create outside a publish), `/assets/get-or-create`, `/assemblies/get-or-create` (also when the entry exists) | the same as a publish: `publisher` in the body's `project_id` + (with a `library_id`) the project->library pair and no `none` exception on it; an asset / assembly without `project_id` (a shared entry): global `admin` only |
| `/admin/sync/shotgrid`, `/users/<id>/access`, `/users/<id>/projects`, `/users/<id>/libraries`, `/libraries/<id>/access`, `/libraries/<id>/visibility`, `/libraries/<id>/projects`, `/projects/<id>/members` | global `admin` on a **verified** token |
| `GET /asset-database/me` | nothing (never 403): reports what the API sees for you |
| `GET /asset-database/media/<id>` (thumbnails, GLB, preview USDZ, `.mtlx`) | `MEDIA_AUTH=enforce`: the signature the catalog put on the URL, **or** a verified token with `viewer` in any project of the resource's asset / assembly (follows `AUTHZ_MODE`; a texture set's `.mtlx` resolves through its texture set version). `401` unsigned without token, `403` bad / expired signature or not allowed. `MEDIA_AUTH=off`: public |
| `GET /asset-database/media/<id>/files/<token>/<name>` (textures of a `.mtlx`) | The same rule **for the `.mtlx`'s id**: the served `.mtlx` writes each texture URL with a fresh signature of itself, so whoever may read the material file may read its textures (from loaders that cannot send the token). Files outside the allowed roots, or not png / jpg / webp / exr / hdr: `404` |
| `GET /asset-database/publish-log` (+ `/<request_id>`) | identified user; the rows of their projects (any role) plus their own publishes, minus `none` libraries. The `request_body` (detail route only): admins, whoever published it, `supervisor` of its project. Admins: everything. Anonymous: `403`. `log`: served in full, the hiding logged |

**Not filtered yet** (anybody with access to the API reads them): the general
lists (`/assets`, `/shots`, `/libraries`, ...) and the by-name routes.

### Media: signed URLs

`<img>` and `<model-viewer>` cannot send the token, so the catalog, which only
lists what its caller may see, hands out each thumbnail / GLB / preview USDZ
URL (`thumbnail`, `viewer3d`, `viewer3d_usdz`) signed:
`/asset-database/media/123?exp=<unix time>&sig=<HMAC>` (`app/media_sign.py`).
The signature is for that one resource id and lasts 1 to 2 ×
`MEDIA_URL_TTL_SECONDS` (default 1 h). The URL stays the same within a TTL
window, so the browser cache keeps working. Reopening the Asset Library gets
fresh ones.

- Protects private projects only together with `AUTH_MODE=enforce` and
  `AUTHZ_MODE=enforce`: otherwise the catalog itself (and so its signatures)
  is served to anybody.
- A signed URL works for whoever holds it until it expires (a link pasted in a
  chat, for at most two hours). It is not tied to the user.
- Changing `MEDIA_SIGNING_KEY` invalidates every URL handed out. Every worker
  and replica of one API needs the same key; DEV and production use different
  ones.
- A `.gltf` with external textures would not load: its relative URIs carry no
  signature. The publishes write `.glb` (self-contained). The preview `.usdz`
  is self-contained too (textures packed inside).

---

## 3. Modes and settings

Read at startup from the Stack's `.env`; an unknown value stops the API.

| Variable | Values | Effect |
|---|---|---|
| `AUTH_MODE` | `off` (default) / `log` / `enforce` | **authentication**: is there a valid token? `enforce`: `401` without one |
| `AUTHZ_MODE` | `off` (default) / `log` / `enforce` | **authorization**: roles, library exceptions, catalog filter. `log`: served, `would deny` / `would hide` in the log. `enforce`: `403` and a filtered catalog |
| `AUTHZ_LIBRARY_MODE` | same; default = `AUTHZ_MODE` | the project -> library publish rule only |
| `AUTHZ_SHARED_PROJECT` | a project name: `public` (after migration 009's rename; `SHARE` before); unset = none | see [Shared assets](#shared-assets-and-the-share-project) |
| `AUTHZ_CACHE_SECONDS` | default `60` | how long each worker keeps a person's access |
| `MEDIA_AUTH` | `off` (default) / `log` / `enforce` | **media**: signed URLs, see [Media](#media-signed-urls). `log`: the catalog signs, unsigned requests are served and logged (`would deny: GET /asset-database/media/...`). `enforce`: `401` / `403` |
| `MEDIA_SIGNING_KEY` | secret, at least 32 characters | the HMAC key; required unless `MEDIA_AUTH=off` (the API does not start without it). Generate: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never committed |
| `MEDIA_URL_TTL_SECONDS` | default `3600`, minimum `60` | signed URLs are valid 1 to 2 × this |

`AUTH_MODE` and `AUTHZ_MODE` differ by one letter and are often confused:
`AUTH_MODE=enforce` alone checks **who** you are but filters nothing.

Changing `.env` needs the container **recreated** (`docker compose up -d
--force-recreate assetdatabase`, Komodo "Redeploy"): `restart` keeps the old
environment. The catalog's filters live in `core_database/` (inside the image):
after a code change there, rebuild (`docker compose up -d --build
assetdatabase`).

Caches (per worker): a person's projects, library exceptions and the shared
project id 60 s; library pairs 60 s; admin emails 60 s; token email -> user id
5 min. A change applies within about a minute, at once in the worker that
served an admin route. The Asset Library loads its catalog on opening: reopen
it to see a change.

---

## 4. Tools

Everything below runs against the database the API uses (sandbox or
production). Pick one of:

| Tool | Where | Needs |
|---|---|---|
| **`assetdb_manager`** (recommended) | `rez env client_database -- assetdb_manager ...` | the API with the PIPELINE-2277 code, a **global admin** token |
| `user_manager` scripts (examples of the client) | `database_examples/9.9.99_dev/python/steamroller/tools/user_manager/` | same |
| SQL | `psql` connected to the database | the database credentials (DBA / pipeline lead); no admin role needed |
| API routes | any HTTP client | a global admin token |

### `assetdb_manager`

The rez package sets the API (sandbox) and sends your token. Every command
that writes is a dry run unless `--apply`; `assetdb_manager <command> --help`
lists the options.

| Task | Command |
|---|---|
| Who am I for the API | `assetdb_manager whoami` |
| What a person can reach | `assetdb_manager user show --email X` |
| Who is in a project | `assetdb_manager project members --project Olivia` |
| Give / take a manual project role | `assetdb_manager project add --email X --project Olivia --role viewer --apply` / `project remove ...` |
| Libraries and their visibility | `assetdb_manager library list` / `library show --library pipeline` |
| Members of a library | `assetdb_manager library add --library pipeline --emails-file pipeline_members.txt --apply` / `library remove ...` |
| Hide a library from someone | `assetdb_manager library hide --library steamroller --email X --apply` |
| Private / public | `assetdb_manager library private --library pipeline --apply` / `library public ...` |
| Let a project publish into a library | `assetdb_manager library link --library pipeline --project Pipeline --apply` / `library unlink ...` |
| ShotGrid sync now | `assetdb_manager sync-shotgrid --steps memberships --apply` |

Reference: `client_database/README.md`. The sections below also give the
`user_manager` script and the SQL for each task.

### `user_manager` scripts

Before the scripts, in the same PowerShell window:

```powershell
cd D:\steamroller_pipeline\packages\steamroller\database_examples\9.9.99_dev\python\steamroller\tools\user_manager
$env:API_BASE_URL = "http://10.100.0.43:82"
$env:API_AUTH_ENABLED = "1"
python .\whoami.py          # who am I for the API, admin?, authz_mode, projects, library exceptions
```

Every script that writes is a **dry run unless `--apply`**.

SQL commands are typed **inside `psql`** (prompt `asset_sandbox=>`). The
`psql -h ... -f file.sql` lines are for the PowerShell prompt; inside `psql`
use `\set name value` and `\i <path>` instead. Support scripts:
`api_database/database_GunicornDocker/core_database/migrations/_support_003/`,
`_support_004/`, `_support_005/`, `_support_006/` (paths in `\i` use `/`).

---

## 5. Procedures: people and projects

### Check what a person can do

```powershell
python .\user_access.py --email ana.lopez@steamrollerstudios.com     # admins: global roles, projects + rows, libraries, exceptions
python .\whoami.py                                                    # the person themself
```

```sql
SELECT p.name, pu.role, pu.source
FROM project.project_user pu
JOIN project.project p ON p.id = pu.project_id
JOIN "user"."user" u ON u.id = pu.user_id
WHERE lower(u.email) = 'ana.lopez@steamrollerstudios.com'
ORDER BY p.name;
```

### Give a person access to a show (normal case)

1. Add them to the project **in ShotGrid** (Project > People, or the
   HumanUser's *Projects* field).
2. Run the sync ([section 7](#7-the-shotgrid-sync)) or wait for the `sgsync`
   pass (10 min).
3. Check with `user_access.py`.

### Give or take access by hand (manual row)

For people or access ShotGrid does not give (a freelancer, read access for a
supervisor). Roles: `viewer`, `publisher` (default), `supervisor`, `admin`.

```powershell
python .\user_project.py add    --email ana.lopez@steamrollerstudios.com --project Olivia --role viewer --apply
python .\user_project.py remove --email ana.lopez@steamrollerstudios.com --project Olivia --apply
```

```sql
-- add (or change the role)
INSERT INTO project.project_user (project_id, user_id, role, source)
SELECT p.id, u.id, 'publisher', 'manual'
FROM project.project p, "user"."user" u
WHERE lower(p.name) = 'olivia' AND lower(u.email) = 'ana.lopez@steamrollerstudios.com'
ON CONFLICT (project_id, user_id, source) DO UPDATE SET role = EXCLUDED.role;

-- remove the manual row
DELETE FROM project.project_user pu
USING project.project p, "user"."user" u
WHERE pu.project_id = p.id AND pu.user_id = u.id AND pu.source = 'manual'
  AND lower(p.name) = 'olivia' AND lower(u.email) = 'ana.lopez@steamrollerstudios.com';
```

`p.sg_id = 3060` works instead of the name.

### Take away access that comes from ShotGrid

Removing the manual row does not remove a `shotgrid` row. Remove the person
from the project **in ShotGrid**, then run the sync. Deleting the `shotgrid` row
with SQL works only until the next sync pass, which puts it back.

### Someone not in ShotGrid

People without an active ShotGrid user (with an email of `SG_SYNC_EMAIL_DOMAINS`,
default `steamrollerstudios.com`) have no identity: create them with
`create_user.py`, then give manual rows.

### Global admin

```sql
-- grant (the user must exist in "user"."user")
INSERT INTO "user".user_global_role (user_id, role)
SELECT id, 'admin' FROM "user"."user" WHERE lower(email) = 'ana.lopez@steamrollerstudios.com'
ON CONFLICT (user_id, role) DO NOTHING;

-- revoke
DELETE FROM "user".user_global_role r
USING "user"."user" u
WHERE u.id = r.user_id AND r.role = 'admin'
  AND lower(u.email) = 'ana.lopez@steamrollerstudios.com';

-- who is admin
SELECT u.email FROM "user".user_global_role r JOIN "user"."user" u ON u.id = r.user_id;
```

Same as `_support_003/grant_role.sql` / `revoke_role.sql`. Keep the list short
and written down in [ENVIRONMENTS.md](ENVIRONMENTS.md).

---

## 6. Procedures: libraries

### A library only some people may see (private)

Example: only these people in `pipeline`. Put the emails in a text file, one
per line (`#` comments allowed; `user_manager/pipeline_members.txt` is the
real list), **add the members first**, then make it private:

```powershell
python .\library_access.py show    --library pipeline
python .\library_access.py add     --library pipeline --emails-file pipeline_members.txt            # dry run: who is added, who is not in the user table
python .\library_access.py add     --library pipeline --emails-file pipeline_members.txt --apply
python .\library_access.py private --library pipeline --apply
python .\library_access.py add     --library pipeline --email new.person@steamrollerstudios.com --apply
python .\library_access.py remove  --library pipeline --email new.person@steamrollerstudios.com --apply
python .\library_access.py public  --library pipeline --apply                                       # back to normal
```

```sql
-- members (a person must exist in "user"."user": sync users first)
INSERT INTO library.library_user (library_id, user_id, role)
SELECT l.id, u.id, 'viewer'
FROM library.library l, "user"."user" u
WHERE lower(l.name) = 'pipeline'
  AND lower(u.email) IN ('ana.lopez@steamrollerstudios.com', 'kevin.burns@steamrollerstudios.com')
ON CONFLICT (library_id, user_id) DO UPDATE SET role = EXCLUDED.role;

-- private / public
UPDATE library.library SET visibility = 'private' WHERE lower(name) = 'pipeline';
UPDATE library.library SET visibility = 'public'  WHERE lower(name) = 'pipeline';

-- remove a member: the DELETE of library.library_user below
```

Same as `_support_006/add_members.sql` (lists the emails not found),
`set_visibility.sql`, `list_library_access.sql` (every library with its
visibility, publish projects, members and hidden-from). Check:
`library_access.py show`, and a member's `whoami.py`. Global admins see the
library whether they are members or not. For members to publish there, pair
a project with the library ([below](#let-a-project-publish-into-a-library))
and give them `publisher` in it.

### Hide a library from one person, or let them read all of it

```powershell
python .\user_library.py hide   --email ana.lopez@steamrollerstudios.com --library steamroller --apply   # none
python .\user_library.py view   --email ana.lopez@steamrollerstudios.com --library steamroller --apply   # viewer
python .\user_library.py remove --email ana.lopez@steamrollerstudios.com --library steamroller --apply   # back to normal
```

```sql
-- hide ('none') or read all ('viewer')
INSERT INTO library.library_user (library_id, user_id, role)
SELECT l.id, u.id, 'none'
FROM library.library l, "user"."user" u
WHERE lower(l.name) = 'steamroller' AND lower(u.email) = 'ana.lopez@steamrollerstudios.com'
ON CONFLICT (library_id, user_id) DO UPDATE SET role = EXCLUDED.role;

-- remove the exception
DELETE FROM library.library_user lu
USING library.library l, "user"."user" u
WHERE lu.library_id = l.id AND lu.user_id = u.id
  AND lower(l.name) = 'steamroller' AND lower(u.email) = 'ana.lopez@steamrollerstudios.com';

-- every exception
SELECT l.name AS library, u.email, lu.role
FROM library.library_user lu
JOIN library.library l ON l.id = lu.library_id
JOIN "user"."user" u ON u.id = lu.user_id
ORDER BY 1, 2;
```

Same as `_support_005/set_library_user.sql`, `unset_library_user.sql`,
`list_library_users.sql`. Shows only with `AUTHZ_MODE=enforce`, for non-admins.

### Let a project publish into a library

Affects every member of the project.

```bash
rez env client_database -- assetdb_manager library link   --library pipeline --project Pipeline            # dry run
rez env client_database -- assetdb_manager library link   --library pipeline --project Pipeline --apply
rez env client_database -- assetdb_manager library unlink --library pipeline --project-sg-id 1234 --apply
```

Or by SQL:

```sql
\set library steamroller
\set project 3060
\i D:/steamroller_pipeline/packages/steamroller/api_database/database_GunicornDocker/core_database/migrations/_support_004/assign_project.sql
```

`unassign_project.sql` takes it away, `list_library_projects.sql` lists every
pair and the projects in no library, `seed_from_history.sql` proposes the pairs
from what was already published. Published data is never touched: only new
publishes are refused.

### Rename SHARE to public (once per environment)

```sql
\i D:/steamroller_pipeline/packages/steamroller/api_database/database_GunicornDocker/core_database/migrations/_support_009/rename_share_to_public.sql
\set apply 1
\i D:/steamroller_pipeline/packages/steamroller/api_database/database_GunicornDocker/core_database/migrations/_support_009/rename_share_to_public.sql
```

The first run only reports (the projects, how many entities are linked); the
second renames the row (same id: links, pairs, members and published versions
are kept) and recomputes `is_public` when 009 is applied. Refused when a
project named `public` already exists. Then, **right away**,
`AUTHZ_SHARED_PROJECT=public` in the Stack's `.env` and recreate the
container: until then the API finds no shared project and public entities are
seen only through their other projects.

### Set up SHARE (once per environment, before migration 009)

On a new environment, create it as `SHARE` and rename it right after (above),
or pass the final name: `\set name public` before the `\i` lines, then
`AUTHZ_SHARED_PROJECT=public`.

```sql
\i D:/steamroller_pipeline/packages/steamroller/api_database/database_GunicornDocker/core_database/migrations/_support_005/create_share_project.sql
\set apply 1
\i D:/steamroller_pipeline/packages/steamroller/api_database/database_GunicornDocker/core_database/migrations/_support_005/create_share_project.sql
```

The first run already creates `SHARE` (sg_id `-1`) and its pair with
`steamroller`, and lists the assets and assemblies of that library without
project; the second links them to SHARE. Then `AUTHZ_SHARED_PROJECT=SHARE` in
the Stack's `.env` and recreate the container. Who may publish shared assets:

```powershell
python .\user_project.py add --email ana.lopez@steamrollerstudios.com --project SHARE --role publisher --apply
```

---

## 7. The ShotGrid sync

Copies from ShotGrid what the permissions need, in one pass:

1. **projects**: active ShotGrid projects -> `project.project` (created, never
   deleted; `SG_SYNC_PROJECT_STATUSES`, default `Active*`);
2. **users**: active `HumanUser`s of `SG_SYNC_EMAIL_DOMAINS` -> `"user"."user"`
   (created, name and email kept equal, a hand-made user with the same email is
   linked; never deleted);
3. **memberships**: `HumanUser.projects` -> `project.project_user` rows with
   `source='shotgrid'` (added and removed). A pass that would delete more than
   half of them is refused (`SG_SYNC_MAX_DELETE_RATIO`; `--force` skips it).

It never touches manual rows, global roles, library pairs or library
exceptions. The API never asks ShotGrid at request time.

Every way of running it needs `SG_SCRIPT_NAME` / `SG_SCRIPT_KEY` (a ShotGrid
script with read access to `HumanUser` and `Project`) in the environment that
runs it. Without them: `HTTP 502: ShotGrid sync not run, nothing written:
SG_SCRIPT_NAME and SG_SCRIPT_KEY must be set`.

**a) The `sgsync` service (recommended).** On the Stack's host, next to
`docker-compose.yml`; one pass every `SG_SYNC_INTERVAL` seconds (600):

```bash
docker compose --profile sgsync up -d sgsync
docker compose logs -f sgsync
docker compose --profile sgsync stop sgsync
```

**b) On demand through the API (global admin).** With `assetdb_manager`:

```bash
rez env client_database -- assetdb_manager sync-shotgrid -v                       # dry run: what would change
rez env client_database -- assetdb_manager sync-shotgrid --apply
rez env client_database -- assetdb_manager sync-shotgrid --steps memberships --apply
```

or from `user_manager`:

```powershell
python .\sync_users_from_shotgrid.py -v                              # dry run: what would change
python .\sync_users_from_shotgrid.py --apply
python .\sync_users_from_shotgrid.py --only memberships --apply
```

The summary reads `memberships ok +2 -1 (shotgrid memberships: 490 -> 491;
unmatched users: 0, unmatched projects: 111, ...)`. *Unmatched projects* are
ShotGrid projects that do not exist in the database (inactive or never
created): their memberships are skipped, nothing is wrong.

**c) Directly against the database (no API, no admin).** From
`api_database/database_GunicornDocker/`, Python 3.12 with `shotgun_api3` and
`psycopg`, the `DB_*` and `SG_*` variables of the `.env` set in the shell:

```bash
python -m core_database.sync --dry-run
python -m core_database.sync
python -m core_database.sync --steps memberships
python -m core_database.sync --interval 600      # keep running, like the service
```

---

## 8. Testing the rules with your own account

### View as (no role change needed)

A global admin can see the library exactly as somebody else, without touching
any role: in the Asset Library, **View as** (top right, admins only):

| Option | What it does |
|---|---|
| *Artist*, *Supervisor…* + a project (second select) | **UI preview**: the page behaves as that role (no Edit / Edit only in the picked project). The catalog is still the admin's. Changes are disabled |
| *As user…* (an email) | **Exactly as that person**: every API call carries `X-View-As: <email>` and the API answers with their access (catalog, projects, Edit buttons, admin routes). **Read-only**: the API refuses any `POST` / `PUT` / `DELETE` with the header |

A yellow banner shows the active view; **Back to admin** leaves it. The
choice is remembered in that browser, and dropped if the user is no longer a
global admin. On the API (`app/authz.py` `_view_as`): only a verified global
admin may send the header (`403` otherwise), an unknown email is `400`, and
every use is logged (`view-as: <admin> reads as <user>`). `GET /me` returns
`viewing_as_by` with the real caller. Scripts can send the header too, e.g.
`curl -H "X-View-As: ana.lopez@steamrollerstudios.com" .../asset-database/me`.

Use it first for "Ana cannot see X". Only test the other way below when you
need to check a WRITE as a non-admin.

### Without admin role

A global admin sees everything and ignores library exceptions, so a test of
what an artist may WRITE needs a non-admin account. Make sure someone else can
give the role back, or keep `psql` at hand.

1. `whoami.py` shows `authz_mode : enforce` (otherwise nothing is filtered).
2. Revoke your admin role (SQL in [section 5](#global-admin)).
3. Change your data with SQL (the admin scripts are closed to you now):
   a manual row, a library exception, or remove yourself from a show in
   ShotGrid and run the sync with way **a** or **c**.
4. Wait about a minute, reopen the Asset Library, run `whoami.py`.
5. Grant the admin role back with SQL.

Your access to a show can come from ShotGrid **and** a manual row: the highest
wins, and removing one leaves the other. `user_access.py` / the `SELECT` above
show both.

---

## 9. Layer 3 — PostgreSQL user

- The API, the migration runner and the sync all connect with the single
  `DB_USER` / `DB_PASSWORD` from `.env` (`core_database/connection.py`,
  `db_setup.py`). `001_baseline.sql` creates no roles and no `GRANT`s: that user
  must own the schemas or have full rights on them, and today it is the only
  database principal the stack knows.
- `.env` is not committed and must not be copied into tickets, chats or
  documentation. See [ENVIRONMENTS.md](ENVIRONMENTS.md) for who holds it.
- The health check reports `current_user` next to `DB_NAME`/`DB_HOST`
  (`GET /asset-database/health/volumes`, key `database`), so a stale `.env` or
  a Komodo override is visible without a shell.
- Connection budget: Hypercorn runs 4 workers and each worker opens a pool of
  up to 10 connections (`AsyncConnectionPool(max_size=10)`), so one API instance
  can hold up to 40 connections, plus the sync job and anyone on `psql` /
  pgAdmin. Keep that below the server's `max_connections`.

Open questions:
- Should read-only tooling (pgAdmin, reports, the load tests) get its own
  PostgreSQL role instead of the API's credentials? Recommended: yes, a
  `readonly` role with `SELECT` on every schema, so a leaked reporting password
  cannot write.
- Password rotation: credentials are **not rotated** today (2026-11-10). The
  order to follow when one must change (the server, the Environment of both
  Komodo Stacks, redeploy) is in [DEPLOY_KOMODO.md](DEPLOY_KOMODO.md)
  "Credentials". Whether to adopt a rotation schedule is still undecided.

## 10. Layer 4 — Filesystem

The media route serves files as `library.root_path + resource.path`, resolved
**inside** the container. Access needs three things at once: the host has the
share mounted, Docker Compose mounts it at the path `root_path` points to, and
the container's user can read it. `volume_check.py` tells the three cases
apart (`does not exist inside the container (missing mount?)`, `permission
denied (container user vs host ownership?)`). Details and procedures:
[STORAGE_VOLUMES.md](STORAGE_VOLUMES.md).

All volumes are mounted `:ro`; the API never writes to the storage, the
pipeline tools do (through Nextcloud).

---

## 11. Rollout order (new environment or a mode change)

1. `AUTH_MODE=log`, read the warnings until only expected callers lack a token.
2. `AUTH_MODE=enforce` on DEV, then production.
3. Start the `sgsync` service; check that the memberships look right
   (`user_access.py` for a few people).
4. `AUTHZ_MODE=log`, read the `would deny` / `would hide` lines, fix the data
   (missing ShotGrid memberships, manual rows).
5. Migration 004: `seed_from_history.sql` read-only, review, apply, assign the
   projects still in no library, `AUTHZ_LIBRARY_MODE=log`.
6. Migration 005: `create_share_project.sql` (read-only, then `-v apply=1`),
   `AUTHZ_SHARED_PROJECT=SHARE`, rebuild the image. Migration 006 (all
   libraries stay public); make the restricted ones private after adding
   their members. Migrations 007 and 008; migration 009 +
   `rename_share_to_public.sql` + `AUTHZ_SHARED_PROJECT=public`, recreate the
   container at once; migration 010 (publish log).
7. `AUTHZ_MODE=enforce`, then `AUTHZ_LIBRARY_MODE=enforce`.
8. `MEDIA_SIGNING_KEY` + `MEDIA_AUTH=log`; open the Asset Library and check
   that thumbnails and the 3D viewer still load and that no `would deny:
   GET /asset-database/media/` lines come from it; then `MEDIA_AUTH=enforce`.
   Needs no image rebuild (`app/` only), but the container must be recreated.

**Production skips the `log` steps** (decided 2026-11-10): DEV went through
this order, production goes straight to `enforce` on its next deploy. The
data the `log` steps would reveal (memberships, library pairs, `SHARE`, an
admin) must therefore be prepared before that deploy; the checklist is in
[DEPLOY_KOMODO.md](DEPLOY_KOMODO.md) "Production is NOT running what its
Environment says".

Migrations are applied by hand ([MIGRATIONS_PROCEDURE.md](MIGRATIONS_PROCEDURE.md)).

## 12. Quick diagnosis

| Symptom | Look at |
|---|---|
| `401` on every call | `AUTH_MODE=enforce` and the client has no token: `API_AUTH_ENABLED=1`, `python -m steamroller.tools.client.login` |
| `503` on every call, API up | SRA auth server unreachable from the container |
| A person sees a show they were removed from | `whoami.py`: `authz_mode` must be `enforce`; `user_access.py`: a `manual` row or a `shotgrid` row still there (ShotGrid not changed, or the sync did not run); reopen the Asset Library |
| `authz_mode : off` although `.env` was changed | the variable is `AUTHZ_MODE` (with Z); the container was restarted, not recreated; Komodo overrides `.env` (`docker compose exec assetdatabase env \| grep AUTHZ`) |
| `403 forbidden: ... needs publisher in project N` | the person's rows (`user_access.py`); wrong `project_id`; for SHARE, give `publisher` there |
| `403 ... project P may not publish into library` | `assetdb_manager library show --library <name>` (publish projects); `library link` |
| `403 ... library N is hidden from this user` / a library missing for one person | `library_access.py show --library <name>`: private and not a member (`library_access.py add`), or a `none` row (`user_library.py remove`) |
| Nobody (but admins) sees a library any more | it was made private without members: `library_access.py show`, add them or make it `public` |
| A library exception has no effect | the person is a global admin; `AUTHZ_MODE` is not `enforce`; the image predates 005 (log: `library.library_user exceptions NOT applied`, rebuild); migration 005 not applied (log: `apply migration 005`) |
| Catalog not filtered at all | log `library catalog NOT filtered: the image predates the scoped catalog`: rebuild the image |
| `403` on `/admin/...` or an admin script | no verified token, or no global role (`grant_role.sql`) |
| `HTTP 502 ... SG_SCRIPT_NAME and SG_SCRIPT_KEY must be set` | add them to the Stack's `.env`, recreate the container |
| `Nothing to remove: no manual row` from `user_project.py` | the access comes from ShotGrid: remove it there and sync |
| `ERROR: syntax error at or near "psql"` | a `psql -h ... -f` line typed inside `psql`: use `\set` + `\i`, or run it from PowerShell |
| User publishes but `created_by` is the client's `user_id` | token email not in `"user"."user"`: run the user sync |
| API will not start, log names a `*_MODE` | typo in `.env` |
| API up, `psycopg` auth error in the log | `DB_USER` / `DB_PASSWORD`, `pg_hba.conf` (layer 3) |
| Thumbnails 404 / health `503` | [STORAGE_VOLUMES.md](STORAGE_VOLUMES.md) (layer 4) |

## Reference: tables

| Table | Migration | Key | Columns that matter |
|---|---|---|---|
| `"user"."user"` | 001 | `email` (case ignored) | `full_name`, `sg_id` |
| `project.project` | 001 | `sg_id` unique | `name` |
| `project.project_user` | 002 | `(project_id, user_id, source)` | `role`, `source` (`shotgrid` / `manual`) |
| `"user".user_global_role` | 003 | `(user_id, role)` | `role` (`admin`) |
| `library.library_project` | 004 | `(library_id, project_id)` | `created_by` |
| `library.library_user` | 005 | `(library_id, user_id)` | `role` (`none` / `viewer`; `viewer` = member of a private library) |
| `library.library.visibility` | 006 | column | `public` (default) / `private` |
| `asset.asset_project` / `assembly.assembly_project` | 001 | `(asset_id, project_id)` | which projects an asset belongs to (several allowed); since 008 the ONLY record of it (`belongs_project_id` dropped) |
| `type.tag`, `asset.asset_tag`, `assembly.assembly_tag` | 007 | `name`; `(asset_id, tag_id)` | tags, set by supervisors |
| `type.version_status` | 007 | `name` | allowed version statuses (add one with an `INSERT`) |
| `asset.asset.is_public` / `assembly.assembly.is_public` | 009 | column | TRUE while linked to the shared project; a **record only**, kept by triggers, never read for access |
| `audit.publish_event` | 010 | `request_id` | the publish log (`GET /publish-log`); `request_body` shown to admins, the publisher, `supervisor` of the project |

Code: `app/auth.py` (identity, admins), `app/authz.py` (roles, exceptions,
shared project), `app/authz_scope.py` (entity -> projects / library),
`routes/publish.py` (publish checks), `routes/library_catalog.py` +
`core_database/repositories/library/library_catalog_repo.py` (catalog filter),
`routes/user_access.py` + `routes/library_access.py` (admin routes),
`core_database/sync/` (ShotGrid sync). Tests: `test/test_authz*.py`,
`test/test_user_access.py`, `test/test_library_access.py`,
`test/test_library_catalog.py`.
