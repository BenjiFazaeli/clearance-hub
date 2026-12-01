#!/usr/bin/env python3
"""Create or update the cross-repo GitHub project "DML Fall 2026 Project": one board over all ten repos (the eight clearance-* repos, clearance-workspace and clearance-videos).

Idempotent. A re-run creates only what is missing (project, repo links, fields,
views, milestones) and adds open issues and pull requests that are not on the
board yet. Fields, views and options that already exist are left as they are,
so changes made in the web UI stick.

Needs gh with the `project` scope. The owner adds it once, at a terminal:
    source clearance-hub/ops/env.sh && gh auth refresh -h github.com -s project

Usage (from the workspace root, after `source clearance-hub/ops/env.sh`):
    python3 clearance-hub/scripts/gh_project_setup.py [--dry-run]

See docs/github.md for how the board is used.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys

OWNER = "BenjiFazaeli"
TITLE = "DML Fall 2026 Project"
REPOS = [
    "clearance-hub",
    "clearance-core",
    "clearance-sim",
    "clearance-scoring",
    "clearance-policies",
    "clearance-runner",
    "clearance-vlm",
    "clearance-eval",
    "clearance-workspace",  # the workspace root itself: CLAUDE.md, setup/, onboarding
    "clearance-videos",  # curated failure-episode videos; checkout on team storage, not in repos.yaml
]
SHORT_DESCRIPTION = (
    "Issues, pull requests, milestones and sprints across the ten Clearance repos."
)
README = """\
One board for all ten repos: the eight `clearance-*` repos, `clearance-workspace` (the workspace root) and `clearance-videos` (failure-episode videos).

- **Status**: Backlog, Ready, In progress, Waiting on owner, In review, Done.
- **Milestone**: the execution step (1 to 8 in `docs/context/01-project-state.md`),
  with the same titles in every repo.
- **Sprint**: one week, starting on Monday.
- **Priority** and **Executor**.
- **Start date** and **Target date**: the planned window of each item, taken from the
  Schedule line of its issue. The Roadmap view draws items with these two fields.

All results, the analysis and the recorded presentation are due on 2026-12-01.

Discussion for every repo is in clearance-hub Discussions. How to use the board:
`clearance-hub/docs/github.md`. Set up by `clearance-hub/scripts/gh_project_setup.py`.
"""

# (name, color, description). Order is the board's column order.
STATUS = [
    ("Backlog", "GRAY", "Not planned for a sprint yet"),
    ("Ready", "BLUE", "Planned; can start"),
    ("In progress", "YELLOW", "Being worked on"),
    ("Waiting on owner", "ORANGE", "Needs a human decision, merge, token or setting"),
    ("In review", "PURPLE", "Pull request open, or result waiting for a check"),
    ("Done", "GREEN", "Checks pass"),
]
SINGLE_SELECT_FIELDS = {
    "Priority": [
        ("P0", "RED", "Blocks the critical path"),
        ("P1", "ORANGE", "Needed this sprint or next"),
        ("P2", "GRAY", "Later or nice to have"),
    ],
    "Executor": [
        ("pi0.5", "BLUE", "pi0.5 DROID checkpoint"),
        ("MolmoAct2", "PURPLE", "MolmoAct2 DROID checkpoint"),
        ("FLUX 3 Action", "PINK", "FLUX 3 Action DROID (flux3_action)"),
        ("AMP1", "GREEN", "AMP1 agentic executor"),
        ("all", "GRAY", "Every executor, or none in particular"),
    ],
}
SPRINT_FIELD = "Sprint"
SPRINT_START = dt.date(2026, 11, 16)  # a Monday
SPRINT_DAYS = 7
SPRINT_COUNT = 8
# Date fields the Roadmap view draws items with (start, target). The view's choice of date
# fields is a web-UI setting (Roadmap > Date fields); the API cannot set it.
DATE_FIELDS = ["Start date", "Target date"]

MILESTONES = [
    ("1 Tests and held-out assignments", "Execution step 1: priority tests in catalog/tests.yaml, held-out fields filled by a human."),
    ("2 Transforms and hooks", "Execution step 2: alteration transforms and hooks per platform (Blocks A, B, C)."),
    ("3 Baseline filter and priority rollouts", "Execution step 3: per-executor baseline filter, then priority-test rollouts with per-chunk margin logging."),
    ("4 Offline passes", "Execution step 4: VLM perception pass, J-family internals."),
    ("5 Analysis gate", "Execution step 5: five contrasts, diagnosis, frozen component selection."),
    ("6 Baselines (best-of-N, VLM stop, AEGIS)", "Execution step 6: reinstated baselines."),
    ("7 Layer core and adapters", "Execution step 7: runtime assurance layer core and adapters."),
    ("8 Calibration, certification, paper", "Execution step 8: calibration, comparison variants, certification; paper and talk."),
]

# (name, layout, filter, visible fields for a table or None for the default).
VIEWS = [
    ("Board", "BOARD_LAYOUT", "", None),
    ("Current sprint", "BOARD_LAYOUT", "sprint:@current", None),
    ("All items", "TABLE_LAYOUT", "",
     ["Title", "Status", "Repository", "Milestone", "Sprint", "Priority", "Executor", "Start date",
      "Target date", "Assignees"]),
    ("Roadmap", "ROADMAP_LAYOUT", "", None),  # roadmap views take no visible-field list
]
DEFAULT_VIEW_NAME = "View 1"  # what GitHub names the first view of a new project

FIELDS_QUERY = """
query($id: ID!) { node(id: $id) { ... on ProjectV2 {
  fields(first: 50) { nodes {
    ... on ProjectV2FieldCommon { id name dataType }
    ... on ProjectV2SingleSelectField { options { id name } }
  } }
} } }
"""


class GitHub:
    def __init__(self, dry_run: bool) -> None:
        self.dry_run = dry_run

    def run(self, *args: str, stdin: str | None = None) -> str:
        proc = subprocess.run(
            ["gh", *args], input=stdin, capture_output=True, text=True
        )
        if proc.returncode != 0:
            raise SystemExit(f"gh {' '.join(args[:3])} failed: {proc.stderr.strip()}")
        return proc.stdout

    def graphql(self, query: str, **variables: object) -> dict:
        body = json.dumps({"query": query, "variables": variables})
        out = json.loads(self.run("api", "graphql", "--input", "-", stdin=body))
        if out.get("errors"):
            raise SystemExit(f"GraphQL error: {out['errors']}")
        return out["data"]

    def mutate(self, what: str, query: str, **variables: object) -> dict | None:
        """Run a mutation, or only report it under --dry-run."""
        if self.dry_run:
            print(f"  would {what}")
            return None
        print(f"  {what}")
        return self.graphql(query, **variables)

    def rest(self, path: str, method: str = "GET", **fields: str) -> object:
        args = ["api", "-X", method, path]
        for key, value in fields.items():
            args += ["-f", f"{key}={value}"]
        return json.loads(self.run(*args))


def check_scope(gh: GitHub) -> None:
    headers = gh.run("api", "-i", "user")
    scopes = next(
        (line.split(":", 1)[1] for line in headers.splitlines()
         if line.lower().startswith("x-oauth-scopes:")),
        "",
    )
    if "project" not in [s.strip() for s in scopes.split(",")]:
        raise SystemExit(
            "gh token lacks the `project` scope. At your own terminal run:\n"
            "  source clearance-hub/ops/env.sh && gh auth refresh -h github.com -s project"
        )


def find_or_create_project(gh: GitHub) -> dict | None:
    data = gh.graphql(
        """query($login: String!, $q: String!) { user(login: $login) { id
             projectsV2(first: 50, query: $q) { nodes { id number title url } } } }""",
        login=OWNER, q=TITLE,
    )
    for node in data["user"]["projectsV2"]["nodes"]:
        if node["title"] == TITLE:
            print(f"project: exists, #{node['number']} {node['url']}")
            return node
    print("project: missing")
    out = gh.mutate(
        f"create project {TITLE!r}",
        """mutation($owner: ID!, $title: String!) { createProjectV2(input: {ownerId: $owner, title: $title}) {
             projectV2 { id number title url } } }""",
        owner=data["user"]["id"], title=TITLE,
    )
    return out["createProjectV2"]["projectV2"] if out else None


def set_description(gh: GitHub, project: dict) -> None:
    current = gh.graphql(
        "query($id: ID!) { node(id: $id) { ... on ProjectV2 { shortDescription readme } } }",
        id=project["id"],
    )["node"]
    if current["shortDescription"] == SHORT_DESCRIPTION and current["readme"] == README:
        return
    gh.mutate(
        "set the project description and readme",
        """mutation($id: ID!, $d: String!, $r: String!) {
             updateProjectV2(input: {projectId: $id, shortDescription: $d, readme: $r}) { projectV2 { id } } }""",
        id=project["id"], d=SHORT_DESCRIPTION, r=README,
    )


def link_repos(gh: GitHub, project: dict) -> None:
    linked = {
        n["name"]
        for n in gh.graphql(
            "query($id: ID!) { node(id: $id) { ... on ProjectV2 { repositories(first: 50) { nodes { name } } } } }",
            id=project["id"],
        )["node"]["repositories"]["nodes"]
    }
    for repo in REPOS:
        if repo in linked:
            continue
        repo_id = gh.graphql(
            "query($o: String!, $n: String!) { repository(owner: $o, name: $n) { id } }", o=OWNER, n=repo
        )["repository"]["id"]
        gh.mutate(
            f"link {repo}",
            """mutation($p: ID!, $r: ID!) { linkProjectV2ToRepository(input: {projectId: $p, repositoryId: $r}) {
                 repository { name } } }""",
            p=project["id"], r=repo_id,
        )
    print(f"repos: {len(linked & set(REPOS))} of {len(REPOS)} were linked")


def fields_by_name(gh: GitHub, project: dict) -> dict:
    nodes = gh.graphql(FIELDS_QUERY, id=project["id"])["node"]["fields"]["nodes"]
    return {n["name"]: n for n in nodes if n}


def option_input(options: list[tuple[str, str, str]], existing: list[dict]) -> list[dict]:
    ids = {o["name"]: o["id"] for o in existing}
    out = []
    for name, color, description in options:
        option = {"name": name, "color": color, "description": description}
        if name in ids:
            option["id"] = ids[name]  # keeps item values on a renamed or reordered list
        out.append(option)
    return out


def ensure_fields(gh: GitHub, project: dict) -> None:
    fields = fields_by_name(gh, project)

    status = fields["Status"]
    if [o["name"] for o in status["options"]] != [name for name, _, _ in STATUS]:
        gh.mutate(
            "set Status options: " + ", ".join(name for name, _, _ in STATUS),
            """mutation($f: ID!, $o: [ProjectV2SingleSelectFieldOptionInput!]) {
                 updateProjectV2Field(input: {fieldId: $f, singleSelectOptions: $o}) { projectV2Field { __typename } } }""",
            f=status["id"], o=option_input(STATUS, status["options"]),
        )
    else:
        print("field Status: options already set")

    for name, options in SINGLE_SELECT_FIELDS.items():
        if name in fields:
            print(f"field {name}: exists")
            continue
        gh.mutate(
            f"create field {name}",
            """mutation($p: ID!, $n: String!, $o: [ProjectV2SingleSelectFieldOptionInput!]) {
                 createProjectV2Field(input: {projectId: $p, dataType: SINGLE_SELECT, name: $n, singleSelectOptions: $o}) {
                 projectV2Field { __typename } } }""",
            p=project["id"], n=name, o=option_input(options, []),
        )

    for name in DATE_FIELDS:
        if name in fields:
            print(f"field {name}: exists")
            continue
        gh.mutate(
            f"create field {name} (date)",
            """mutation($p: ID!, $n: String!) {
                 createProjectV2Field(input: {projectId: $p, dataType: DATE, name: $n}) {
                 projectV2Field { __typename } } }""",
            p=project["id"], n=name,
        )

    if SPRINT_FIELD in fields:
        print(f"field {SPRINT_FIELD}: exists")
    else:
        iterations = [
            {
                "title": f"Sprint {i + 1}",
                "startDate": (SPRINT_START + dt.timedelta(days=SPRINT_DAYS * i)).isoformat(),
                "duration": SPRINT_DAYS,
            }
            for i in range(SPRINT_COUNT)
        ]
        gh.mutate(
            f"create field {SPRINT_FIELD} ({SPRINT_COUNT} iterations of {SPRINT_DAYS} days from {SPRINT_START})",
            """mutation($p: ID!, $n: String!, $c: ProjectV2IterationFieldConfigurationInput!) {
                 createProjectV2Field(input: {projectId: $p, dataType: ITERATION, name: $n, iterationConfiguration: $c}) {
                 projectV2Field { __typename } } }""",
            p=project["id"], n=SPRINT_FIELD,
            c={"startDate": SPRINT_START.isoformat(), "duration": SPRINT_DAYS, "iterations": iterations},
        )


def ensure_views(gh: GitHub, project: dict) -> None:
    views = {
        v["name"]: v
        for v in gh.graphql(
            "query($id: ID!) { node(id: $id) { ... on ProjectV2 { views(first: 30) { nodes { id name layout } } } } }",
            id=project["id"],
        )["node"]["views"]["nodes"]
    }
    fields = fields_by_name(gh, project)
    update = """mutation($v: ID!, $n: String!, $l: ProjectV2ViewLayout!, $f: String) {
                  updateProjectV2View(input: {viewId: $v, name: $n, layout: $l, filter: $f}) { projectV2View { id } } }"""
    for name, layout, view_filter, visible in VIEWS:
        if name in views:
            print(f"view {name}: exists")
            continue
        if name == VIEWS[0][0] and DEFAULT_VIEW_NAME in views:
            gh.mutate(f"turn {DEFAULT_VIEW_NAME!r} into {name!r} ({layout})", update,
                      v=views.pop(DEFAULT_VIEW_NAME)["id"], n=name, l=layout, f=view_filter)
            continue
        config = None
        if visible:
            config = {"visibleFieldIds": [fields[f]["id"] for f in visible if f in fields]}
        out = gh.mutate(
            f"create view {name!r} ({layout})",
            """mutation($p: ID!, $n: String!, $l: ProjectV2ViewLayout!, $c: ProjectV2ViewConfigurationInput) {
                 createProjectV2View(input: {projectId: $p, name: $n, layout: $l, configuration: $c}) {
                 projectV2View { id } } }""",
            p=project["id"], n=name, l=layout, c=config,
        )
        if out and view_filter:
            gh.mutate(f"set filter {view_filter!r} on {name!r}", update,
                      v=out["createProjectV2View"]["projectV2View"]["id"], n=name, l=layout, f=view_filter)


def ensure_milestones(gh: GitHub) -> None:
    for repo in REPOS:
        have = {m["title"] for m in gh.rest(f"repos/{OWNER}/{repo}/milestones?state=all&per_page=100")}
        missing = [(t, d) for t, d in MILESTONES if t not in have]
        for title, description in missing:
            if gh.dry_run:
                print(f"  would create milestone {title!r} in {repo}")
            else:
                gh.rest(f"repos/{OWNER}/{repo}/milestones", "POST", title=title, description=description)
        print(f"milestones {repo}: {len(MILESTONES) - len(missing)} existed, {len(missing)} created")


def project_items(gh: GitHub, project: dict) -> set[str]:
    """Content ids (issue or pull request node ids) already on the board."""
    seen, cursor = set(), None
    while True:
        page = gh.graphql(
            """query($id: ID!, $after: String) { node(id: $id) { ... on ProjectV2 {
                 items(first: 100, after: $after) { pageInfo { hasNextPage endCursor }
                   nodes { content { ... on Issue { id } ... on PullRequest { id } } } } } } }""",
            id=project["id"], after=cursor,
        )["node"]["items"]
        seen |= {n["content"]["id"] for n in page["nodes"] if n["content"]}
        if not page["pageInfo"]["hasNextPage"]:
            return seen
        cursor = page["pageInfo"]["endCursor"]


def add_open_items(gh: GitHub, project: dict) -> None:
    on_board = project_items(gh, project)
    status = fields_by_name(gh, project)["Status"]
    option = {o["name"]: o["id"] for o in status["options"]}
    for repo in REPOS:
        data = gh.graphql(
            """query($o: String!, $n: String!) { repository(owner: $o, name: $n) {
                 issues(states: OPEN, first: 100) { nodes { id number } }
                 pullRequests(states: OPEN, first: 100) { nodes { id number } } } }""",
            o=OWNER, n=repo,
        )["repository"]
        for kind, initial in (("issues", "Backlog"), ("pullRequests", "In review")):
            for node in data[kind]["nodes"]:
                if node["id"] in on_board:
                    continue
                out = gh.mutate(
                    f"add {repo}#{node['number']} as {initial}",
                    """mutation($p: ID!, $c: ID!) { addProjectV2ItemById(input: {projectId: $p, contentId: $c}) {
                         item { id } } }""",
                    p=project["id"], c=node["id"],
                )
                if out and initial in option:
                    gh.graphql(
                        """mutation($p: ID!, $i: ID!, $f: ID!, $o: String!) { updateProjectV2ItemFieldValue(input: {
                             projectId: $p, itemId: $i, fieldId: $f, value: {singleSelectOptionId: $o}}) {
                             projectV2Item { id } } }""",
                        p=project["id"], i=out["addProjectV2ItemById"]["item"]["id"],
                        f=status["id"], o=option[initial],
                    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="report what would change; change nothing")
    args = parser.parse_args()
    gh = GitHub(args.dry_run)

    check_scope(gh)
    project = find_or_create_project(gh)
    if project is None:
        print("dry run: the project does not exist yet; the remaining steps need it")
        ensure_milestones(gh)
        return 0
    set_description(gh, project)
    link_repos(gh, project)
    ensure_fields(gh, project)
    ensure_views(gh, project)
    ensure_milestones(gh)
    add_open_items(gh, project)
    print(f"done: {project['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
