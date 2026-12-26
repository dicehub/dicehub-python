from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from dicehub._core.status import ResponseStatus
from dicehub.users._validation import MAX_CANDIDATES, CandidateUserId, CandidateUsername

WHO_AM_I_QUERY = """
query WhoAmI {
  users {
    me {
      status {
        succeeded
        error
      }
      user {
        userId
        username
      }
    }
  }
}
"""

SEARCH_MEMBERSHIP_CANDIDATES_QUERY = """
query SearchMembershipCandidates($namespaceId: String!, $searchFilter: String!) {
  users {
    searchMembershipCandidates(
      namespaceId: $namespaceId
      searchFilter: $searchFilter
    ) {
      status {
        succeeded
        error
      }
      candidates {
        userId
        username
      }
    }
  }
}
"""


class UserPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    user_id: str = Field(alias="userId", min_length=1, max_length=256)
    username: str = Field(min_length=1, max_length=256)


class Me(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    status: ResponseStatus
    user: UserPayload | None


class Users(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    me: Me


class WhoAmIData(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    users: Users


class MembershipCandidatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    user_id: CandidateUserId = Field(alias="userId")
    username: CandidateUsername


class SearchMembershipCandidatesPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    status: ResponseStatus
    candidates: list[MembershipCandidatePayload] | None = Field(max_length=MAX_CANDIDATES)


class SearchMembershipCandidates(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    search_membership_candidates: SearchMembershipCandidatesPayload = Field(
        alias="searchMembershipCandidates"
    )


class SearchMembershipCandidatesData(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    users: SearchMembershipCandidates
