"""Regenerate docs/ROUTES.md from the route decorators of app/routes/*.py.

Usage, from the api_database repo root (any Python 3.8+, stdlib only):

    python docs/tools/gen_routes_md.py            # writes docs/ROUTES.md
    python docs/tools/gen_routes_md.py --check    # exit 1 if ROUTES.md is stale

The description of each route is the first sentence of its handler's
docstring; a handler without one gets a description from the shape of its
path (list, one by id, create, ...). Improve a description by writing the
docstring, not by editing ROUTES.md by hand.
"""
import argparse
import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
ROUTES_DIR = ROOT / "database_GunicornDocker" / "api_database" / "app" / "routes"
OUT = ROOT / "docs" / "ROUTES.md"
PREFIX = "/asset-database"

# (section title, blueprint files) in the order of app/__init__.py
SECTIONS = [
    ("Service, identity and administration",
     ["health.py", "me.py", "admin.py", "user_access.py", "library_access.py", "publish_log.py"]),
    ("People, projects, libraries, types",
     ["users.py", "projects.py", "libraries.py", "asset_types.py"]),
    ("Assets and project links",
     ["assets.py", "asset_projects.py", "project_links.py", "tags.py"]),
    ("Variants and the variant composition",
     ["variants.py", "variant_versions.py", "variant_summary.py", "representation_tree.py"]),
    ("Models", ["models.py", "model_versions.py", "model_representations.py",
                "representation_model_versions.py"]),
    ("Looks", ["looks.py", "look_versions.py", "look_variants.py", "look_variant_versions.py",
               "look_representations.py", "look_representation_versions.py"]),
    ("Textures and texture sets", ["textures.py", "texture_versions.py", "texture_sets.py"]),
    ("Lights", ["lights.py", "light_versions.py", "light_variants.py", "light_variant_versions.py"]),
    ("Motions", ["motions.py", "motion_versions.py"]),
    ("Assemblies", ["assemblies.py", "assembly_motions.py"]),
    ("Episodes, sequences, shots", ["episodes.py", "sequences.py", "shots.py"]),
    ("Resources, files and media",
     ["resources.py", "version_files.py", "library_catalog.py", "media.py"]),
    ("Publishing", ["publish.py"]),
    ("Compatibility", ["compatibility.py"]),
    ("ShotGrid links", ["shotgrid_links.py"]),
]

METHODS = ("get", "post", "put", "patch", "delete", "route")

# Routes whose handler has no docstring (or one whose first sentence says too
# little) and whose path says too little. An entry here wins over the
# docstring; prefer improving the docstring and removing the entry.
OVERRIDES = {
    ("GET", "/"): "Health check: `{\"status\": \"ok\", \"service\": ...}` (registered in `app/__init__.py`).",
    ("GET", "/health/volumes"): "Volume / DB-target diagnostics: the DB actually connected vs `.env`, every `library.root_path` and a sample of resource files resolved inside the container (`?list=N`); 503 when unreachable.",
    ("GET", "/me"): "The caller as the API sees it: email, user id, admin, `authz_mode`, projects + role, library exceptions, `library_access`, `curate_projects`, `shared_project`, `viewing_as_by`.",
    ("GET", "/users/<user_id>/access"): "Admins only: a user's global roles, projects (role + sources) and the libraries those projects may publish into.",
    ("POST", "/users/<user_id>/projects"): "Admins only: give a manual project role `{\"project_id\", \"role\"}`.",
    ("DELETE", "/users/<user_id>/projects/<project_id>"): "Admins only: remove the manual project row (ShotGrid rows stay).",
    ("POST", "/users/<user_id>/libraries"): "Admins only: set a library exception `{\"library_id\", \"role\": \"none\" | \"viewer\"}`.",
    ("DELETE", "/users/<user_id>/libraries/<library_id>"): "Admins only: remove the library exception.",
    ("GET", "/libraries/<library_id>/access"): "Admins only: visibility, publish projects, members and hidden-from of a library.",
    ("PUT", "/libraries/<library_id>/visibility"): "Admins only: `{\"visibility\": \"public\" | \"private\"}`.",
    ("POST", "/libraries/<library_id>/projects"): "Admins only: let a project publish into the library `{\"project_id\"}`.",
    ("DELETE", "/libraries/<library_id>/projects/<project_id>"): "Admins only: stop a project from publishing into the library (what is published stays).",
    ("GET", "/publish-log"): "The publish log (`audit.publish_event`, migration 010), newest first, with filters and keyset paging; 503 before 010. See `docs/ops/PUBLISH_LOG_GUIDE.md`.",
    ("GET", "/publish-log/<request_id>"): "One publish log row by its `X-Request-Id`, with its files and (for admin, the publisher or a supervisor of its project) its `request_body`.",
    ("GET", "/tags"): "Every tag with how many assets / assemblies use it.",
    ("GET", "/version-statuses"): "The allowed version statuses (`type.version_status`, migration 007).",
    ("GET", "/assets/<asset_id>/tags"): "The tags of an asset.",
    ("PUT", "/assets/<asset_id>/tags"): "Replace the tags of an asset `{\"tags\": [...]}` (`supervisor`; `a-z 0-9 _`).",
    ("GET", "/assemblies/<assembly_id>/tags"): "The tags of an assembly.",
    ("PUT", "/assemblies/<assembly_id>/tags"): "Replace the tags of an assembly `{\"tags\": [...]}` (`supervisor`; `a-z 0-9 _`).",
    ("GET", "/libraries/<library>/assets/<asset>/representation-tree"): "An asset's whole representation structure (variants -> model / look branches -> representations) in one answer; library and asset by name or id.",
    ("GET", "/summary/<library>/<asset>/<variant_name>"): "Summary tree of one variant (`?variant_version=N` for that version's composition); library and asset by name or id; 404 when missing.",
    ("GET", "/variant-versions/<version_id>/files"): "Every file a variant version needs on disk (its USDs plus every composed version's files, every UDIM tile): `{kind, version_id, count, hidden_members, files: [...]}` (PIPELINE-2324).",
    ("GET", "/assembly-variant-versions/<version_id>/files"): "Every file an assembly version needs, down every nested member; members the caller may not read are left out and counted in `hidden_members`.",
}


def read_routes(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
                continue
            if dec.func.attr not in METHODS or not dec.args:
                continue
            arg = dec.args[0]
            if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                continue
            methods = [dec.func.attr.upper()]
            if dec.func.attr == "route":
                methods = ["GET"]
                for kw in dec.keywords:
                    if kw.arg == "methods":
                        methods = [e.value for e in kw.value.elts]
            out.append({"methods": methods, "path": arg.value, "line": node.lineno,
                        "doc": ast.get_docstring(node) or ""})
    return sorted(out, key=lambda r: r["line"])


def first_sentence(doc, limit=240):
    text = " ".join(doc.strip().split("\n\n")[0].split())
    match = re.search(r"(?<!e\.g)(?<!i\.e)(?<=[a-z0-9)`'\"])\.(\s|$)", text)
    if match and match.end() <= limit:
        text = text[:match.start() + 1]
    elif len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + " ..."
    return text.replace("|", "\\|")


def short_path(path):
    path = path[len(PREFIX):] if path.startswith(PREFIX) else path
    return re.sub(r"<(?:int|string|path):", "<", path) or "/"


def singular(word):
    word = word.replace("-", " ")
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("previs"):
        return word
    return word[:-1] if word.endswith("s") else word


def guess(methods, path):
    """A description from the shape of an undocumented route."""
    parts = [p for p in path.strip("/").split("/") if p]
    last = parts[-1] if parts else ""
    param = last.startswith("<")
    verb = methods[0]
    if verb == "DELETE":
        return "Delete one by id" if len(parts) == 2 else "Remove that link"
    if verb in ("PUT", "PATCH"):
        return "Replace" if last == "tags" else ("Update one by id" if len(parts) == 2 else "Update")
    if verb == "POST":
        return "Create" if len(parts) == 1 else "Add / create under the parent"
    if len(parts) == 1:
        return "List"
    if len(parts) == 2 and param:
        return "One by id"
    if len(parts) == 3 and parts[1] in ("sg", "name", "email", "type", "by-name"):
        return {"sg": "By ShotGrid id", "email": "By email", "type": "By resource type"}.get(
            parts[1], "By name")
    if last == "latest":
        return "The latest version"
    if parts[-2] in ("versions", "binding-versions") and param:
        return "Version number N"
    if param:
        return "One %s of the %s, by name" % (singular(parts[-2]), singular(parts[0]))
    return "The %s of one %s" % (last.replace("-", " "), singular(parts[0]))


def render():
    files = {p.name: p for p in ROUTES_DIR.glob("*.py") if not p.name.startswith("_")}
    listed = {f for _, group in SECTIONS for f in group}
    missing = sorted(set(files) - listed - {"__init__.py"})
    sections = SECTIONS + ([("Other", missing)] if missing else [])
    lines = [
        "# Routes reference",
        "",
        "Every route of the API, generated from the code by",
        "`docs/tools/gen_routes_md.py`: **do not edit by hand**, write the handler's",
        "docstring and regenerate. Paths are shown without the `%s` prefix" % PREFIX,
        "every route has. The description is the first sentence of the handler's",
        "docstring, or (in *italics*) one guessed from the path when it has none.",
        "",
        "Who may call what is decided by `app/authz.py` for every route (project",
        "roles, library rules, admin-only routes): see the README \"Authorization\"",
        "and `docs/ops/PERMISSIONS.md`. Request and response bodies are described in",
        "the docstrings and in the design documents of each area.",
        "",
    ]
    total = 0
    for title, group in sections:
        rows = []
        if group is sections[0][1]:   # the root health route lives in app/__init__.py
            rows.append("| GET | `/` | %s | `__init__.py` |" % OVERRIDES[("GET", "/")])
        for name in group:
            if name not in files:
                continue
            for r in read_routes(files[name]):
                path = short_path(r["path"])
                key = (r["methods"][0], path)
                if key in OVERRIDES:
                    desc = OVERRIDES[key].replace("|", "\\|")
                elif r["doc"]:
                    desc = first_sentence(r["doc"])
                else:
                    desc = "*%s*" % guess(r["methods"], path)
                rows.append("| %s | `%s` | %s | `%s` |" % (
                    "/".join(r["methods"]), path, desc, name))
        if not rows:
            continue
        total += len(rows)
        lines += ["## %s" % title, "", "| Method | Path | What | File |",
                  "|---|---|---|---|"] + rows + [""]
    lines.insert(2, "%d routes." % total)
    lines.insert(3, "")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if ROUTES.md is stale")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current.replace("\r\n", "\n") != text:
            print("docs/ROUTES.md is stale: run python docs/tools/gen_routes_md.py")
            return 1
        print("docs/ROUTES.md is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print("wrote %s" % OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
