---
title: Membership selectors
description: Resolve exact human-readable selectors before ID-only group, project, and app mutations.
read_when:
  - Adding users or teams to groups, projects, or apps
  - Resolving usernames, team routes, or role names
  - Handling membership selector failures
---

# Membership selectors

Group, project, and app membership mutations use immutable IDs. Use the read-only methods below
to check those IDs before you change membership.

## Find eligible users

Use the target group, project, or app ID. The API key must allow member management for that
namespace. Permission to list current members alone is insufficient.

```python
candidates = client.users.search_membership_candidates(
    namespace_id=project.project_id,
    search_filter="ada",
)
```

The synchronous and asynchronous clients return a tuple of up to ten `MembershipCandidate`
objects in server order. Each object has only `user_id` and `username`. The server limits the
request rate and provides no next page. Use a longer search term to narrow the results.

Use 3 to 254 printable characters after trimming spaces. The SDK rejects email addresses and
other queries that contain `@` before it sends a request. The server checks username and name
prefixes for public users. Internal users require an exact username. Private users and direct
members are excluded. Inherited members can appear.

Search results are for review. The SDK never selects the first match for a membership change.
See the [read-only example](../examples/search_membership_candidates.py).

## Add a member by exact selectors

```python
project = client.projects.get_by_route(route="/ros/update_august")
user = client.users.resolve_membership_candidate(
    namespace_id=project.project_id,
    username="ada",
)
role = client.projects.get_role_by_name(
    project_id=project.project_id,
    name="DEVELOPER",
)

client.projects.add_member(
    project_id=project.project_id,
    member_id=user.user_id,
    role_id=role.role_id,
)
```

Use `client.groups.get_by_route()` and `client.groups.get_role_by_name()` for the same group flow.
Use `client.apps.get_by_route()` and `client.apps.get_role_by_name()` for an app. To add a team,
replace the user lookup with an exact canonical route:

```python
group = client.groups.get_by_route(route="/research")
role = client.groups.get_role_by_name(group_id=group.group_id, name="MEMBER")
team = client.teams.get_by_route(route="/research/solvers")
client.groups.add_member(
    group_id=group.group_id,
    member_id=team.team_id,
    role_id=role.role_id,
)
```

The async methods have the same parameters and return models. Add `await` to each lookup and
mutation.

## Exactness and scope

- Namespace and team selectors accept complete canonical routes. Display names and short slugs
  are not selectors. Team resolution also requires permission to view that exact team.
- Username matching is exact and case-insensitive. The server search remains scoped to principals
  that the caller can add to the target namespace. The SDK does not request a platform-wide user
  list, and the response model contains only the user ID and username.
- Role-name matching is exact, case-sensitive, and must identify one role in the target namespace.
- Zero username or role matches raise `SelectorResolutionError` with reason `NOT_FOUND`. Multiple
  exact matches raise it with reason `AMBIGUOUS`.
- Selector errors contain the selector kind, not the untrusted selector value.

Routes, usernames, and role names can change. Resolve them immediately before use. The final
`add_member()` request contains only the resolved namespace, member, and role IDs. Update and
remove operations remain ID-only.

## CLI

Use an API key to check candidates, a team route, or a role before you change membership.

```bash
dicehub user search 41 --search ada
dicehub user resolve 41 --username ada
dicehub team get-by-route /research/solvers
dicehub project roles 41 --name DEVELOPER
```

The JSON data fields are `candidates`, `candidate`, `team`, and `roles`, respectively.
For group, project, and app roles, `--name` requires one exact match and keeps the array format.
Team lookup requires permission to view the team. The server checks permission to add the team
when you request the membership change.

The existing ID form remains valid:

```bash
dicehub project members add 41 7 --role-id 3 --yes
```

Each selector axis accepts exactly one value. Human-readable examples are:

```bash
dicehub project members add \
  --project-route /ros/update_august \
  --username ada \
  --role DEVELOPER \
  --yes

dicehub group members add \
  --group-route /research \
  --team-route /research/solvers \
  --role MEMBER \
  --yes

dicehub app members add \
  --app-route /ros/update_august/wind_tunnel \
  --username ada \
  --role EDITOR \
  --yes
```

JSON output includes the resolved immutable IDs and the accepted selector metadata. Resolution
finishes before the CLI sends the mutation. `--yes` remains mandatory, and no selector failure
sends a membership mutation.

For group, project, and app `update_member()` calls, an omitted role or visibility stays unchanged;
at least one must be provided.

Group and project selectors require dicehub server `0.22.2` or newer. App membership selectors
require server `0.22.9` or newer.

See the executable
[`add_project_member_by_selectors.py`](../examples/add_project_member_by_selectors.py) and
[`add_app_member_by_selectors.py`](../examples/add_app_member_by_selectors.py) examples.
