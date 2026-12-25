from __future__ import annotations

from dicehub._core.rest_v1 import RestRead
from dicehub.auth._graphql import AuthContextData

REST_READS = {"GetAuthContext": RestRead("auth/context", AuthContextData)}
