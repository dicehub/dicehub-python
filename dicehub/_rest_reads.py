"""All reads that `read_api="rest_v1"` moves from GraphQL to REST v1."""

from __future__ import annotations

from collections.abc import Mapping

from dicehub._core.rest_v1 import RestRead
from dicehub.api_keys._rest_reads import REST_READS as API_KEYS
from dicehub.apps._rest_reads import REST_READS as APPS
from dicehub.auth._rest_reads import REST_READS as AUTH
from dicehub.configs._rest_reads import REST_READS as CONFIGS
from dicehub.groups._rest_reads import REST_READS as GROUPS
from dicehub.projects._rest_reads import REST_READS as PROJECTS
from dicehub.resources._rest_reads import REST_READS as RESOURCES
from dicehub.runs._rest_reads import REST_READS as RUNS
from dicehub.teams._rest_reads import REST_READS as TEAMS
from dicehub.templates._rest_reads import REST_READS as TEMPLATES
from dicehub.users._rest_reads import REST_READS as USERS

REST_READS: Mapping[str, RestRead] = {
    **API_KEYS,
    **APPS,
    **AUTH,
    **CONFIGS,
    **GROUPS,
    **PROJECTS,
    **RESOURCES,
    **RUNS,
    **TEAMS,
    **TEMPLATES,
    **USERS,
}
