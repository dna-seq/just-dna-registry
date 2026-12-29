"""
FastAPI dependencies: DB/storage accessors, pagination, and static-API-key auth.

Auth is MVP-simple (SPEC decision): a pre-issued API key in `Authorization: Bearer <key>`
resolves to an account; publishing under a namespace requires that account to own it.
"""

import functools
import logging
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, Query, Request, status

from just_dna_registry.config import Settings
from just_dna_registry.db.repository import Repository, open_repository
from just_dna_registry.jwtauth import decode_jwt
from just_dna_registry.permissions import OWN_FALLBACK, Capability, higher_role, role_has
from just_dna_registry.storage.base import StorageBackend
from just_dna_registry.testdata import accepted_anyway, override_hint, test_data_refusal
from just_dna_registry.version import HUMAN, reads_species

logger = logging.getLogger("registry.auth")


def get_repo(request: Request) -> Iterator[Repository]:
    """This request's own repository, closed when the request ends (`open_repository` says why it is never shared).

    A worker that can outlive its request takes one of its own (`on_own_repo`): this one is closed under it."""
    state = request.app.state
    with open_repository(state.settings.db_path, state.counts) as repo:
        yield repo
        if repo.conn.in_transaction:  # a write nobody committed: another request's commit used to land it by chance
            logger.error("%s %s left a write uncommitted; it is rolled back", request.method, request.url.path)


def on_own_repo[T](settings: Settings, fn: Callable[..., T]) -> Callable[..., T]:
    """`fn` with `repo=` opened inside the worker that runs it, for work handed to another thread.

    A request that times out or hangs up closes its own repository, and the thread goes on to the end."""
    @functools.wraps(fn)
    def run(*args: Any, **kwargs: Any) -> T:
        with open_repository(settings.db_path) as repo:
            return fn(*args, repo=repo, **kwargs)

    return run


def human_only(request: Request) -> bool:
    """Whether this caller is shown human modules alone: its `X-Format-Version` predates 0.14, which drops a manifest's
    species without a word and would match a dog module against a person."""
    return not reads_species(request.headers.get("X-Format-Version"))


def knows_species(request: Request, repo: Annotated[Repository, Depends(get_repo)]) -> None:
    """Refuse a module that is not known to be human to a caller whose format cannot tell (0.44).

    On every read under `/modules/{namespace}/{name}`. The version in the path decides, the module's latest where the
    path names none; one the catalog does not hold passes, for the route's own `404`."""
    if not human_only(request):
        return
    path = request.path_params
    found, taxon = repo.species_of(path["namespace"], path["name"], path.get("version"))
    if found and taxon != HUMAN:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={"error": "client_format_too_old", "errors": [
                f"this module is about {f'taxon {taxon}' if taxon else 'an organism that cannot be told'}, not known to "
                f"be human, and just-dna-format {request.headers['X-Format-Version']} cannot read a module's species: "
                "it would be matched as a human one. Upgrade just-dna-format to 0.14 or later"
            ]},
        )


def get_storage(request: Request) -> StorageBackend:
    return request.app.state.storage


def settings_dep(request: Request) -> Settings:
    return request.app.state.settings


@dataclass(frozen=True)
class Account:
    """The authenticated caller."""

    id: int
    name: str
    namespaces: list[str]
    #: Registry-wide admin (0.28). See `effective_role` for what it grants and what it does not.
    site_admin: bool = False


@dataclass(frozen=True)
class Pagination:
    page: int
    per_page: int


def pagination(
    settings: Annotated[Settings, Depends(settings_dep)],
    page: int = Query(1, ge=1),
    per_page: int | None = Query(None, ge=1),
) -> Pagination:
    """Clamp `per_page` to the configured maximum; default when unset."""
    resolved = per_page or settings.default_per_page
    return Pagination(page=page, per_page=min(resolved, settings.max_per_page))


def _account(repo: Repository, account_id: int) -> Account | None:
    """The one place a credential becomes an `Account`, or `None` when its account is gone.

    Everything is read from the row on every request, for a static key and a JWT alike: `site_admin`,
    so revoking it does not wait for a session to expire, and since 0.28 the **handle**, so a session
    minted before a rename publishes under the new one. A JWT's `sub` still carries the handle it was
    issued under and nothing reads it for identity; `account_id` is the claim."""
    row = repo.get_account(account_id)
    if row is None:
        return None
    return Account(
        account_id, row["name"], repo.namespaces_for_account(account_id),
        repo.is_site_admin(account_id),
    )


def require_account(
    repo: Annotated[Repository, Depends(get_repo)],
    settings: Annotated[Settings, Depends(settings_dep)],
    authorization: Annotated[str | None, Header()] = None,
) -> Account:
    """Resolve the bearer credential to an account, or 401.

    Accepts a static API key (tried first — unchanged behaviour) or, when JWT is enabled, a JWT
    session token minted by `POST /auth/tokens`.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="missing_bearer_token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ", 1)[1].strip()

    row = repo.account_for_key(token)  # static API key
    found = _account(repo, int(row["id"])) if row is not None else None
    if found is None:
        claims = decode_jwt(settings, token)  # optional JWT session
        if claims is not None:
            found = _account(repo, int(claims["account_id"]))
    if found is None:  # an unknown token, or a session whose account no longer exists
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_token")
    return found


def optional_account(
    repo: Annotated[Repository, Depends(get_repo)],
    settings: Annotated[Settings, Depends(settings_dep)],
    authorization: Annotated[str | None, Header()] = None,
) -> Account | None:
    """Resolve the bearer credential to an account when present and valid; otherwise None.

    For otherwise-anonymous reads that want to personalise a response (e.g. `starred_by_me`) without
    forcing authentication. A malformed/expired token yields None rather than a 401.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    row = repo.account_for_key(token)
    if row is not None:
        return _account(repo, int(row["id"]))
    claims = decode_jwt(settings, token)
    if claims is not None:
        return _account(repo, int(claims["account_id"]))
    return None


#: `Account.namespaces` is `repo.namespaces_for_account()`, which is the **ownership** grant only, and
#: it keeps that meaning. What else the caller reaches (an explicit membership of somebody else's
#: namespace, an org's namespaces by cascade) is `member_of` beside it on `GET /auth/whoami` and the
#: `register` response since 0.32 (S31), from `repo.memberships()`, with the caller's orgs as `orgs`.
#: Computed in those two handlers, never here: this runs on every authenticated request. Nothing that
#: authorizes reads either list; every gate goes through `effective_role()` below.


def effective_role(repo: Repository, account: Account, namespace: str) -> str | None:
    """The caller's effective role on a namespace: the highest of their explicit per-namespace grant
    and — when the namespace is owned by an **org** they belong to — their org role (the cascade).
    This is the single place the two ownership sources are reconciled.

    A **site admin** is `owner` on every namespace that exists — the lost-key case, where the
    person's new account cannot reach their old namespace and the old key is gone. Two limits.
    A namespace nobody has claimed stays out of reach, so the flag cannot publish into a name
    it never had to claim. And nothing here reaches hard delete on production: that route is
    not mounted there, so there is nothing for the elevated role to authorize. Every elevated
    answer is logged, because an override that works and says nothing is invisible."""
    per_ns = repo.namespace_role(namespace, account.id)
    org_role: str | None = None
    owner_row = repo.namespace_owner(namespace)
    if account.site_admin and owner_row is not None:
        _log_site_admin(account, f"namespace {namespace}")
        return "owner"
    if owner_row is not None:
        owning_id = int(owner_row["account_id"])
        if repo.account_type(owning_id) == "org":
            org_role = repo.org_role(owning_id, account.id)
    return higher_role(per_ns, org_role)


def _log_site_admin(account: Account, scope: str) -> None:
    # Logged on every elevated answer, own role or not — cheap, and "was the flag in play?" is the
    # question an audit asks, not "did it change the outcome?".
    logger.warning("site admin %s acting as owner on %s", account.name, scope)


def require_capability(
    repo: Repository,
    account: Account,
    namespace: str,
    cap: Capability,
    *,
    resource_author: int | None = None,
) -> None:
    """Raise 403 unless `account` has `cap` on `namespace`. For an `*_ANY` capability, auto-downgrade
    to the matching `*_OWN` variant when the caller authored the resource (`resource_author`)."""
    role = effective_role(repo, account, namespace)
    if role_has(role, cap):
        return
    own = OWN_FALLBACK.get(cap)
    if (
        own is not None
        and resource_author is not None
        and resource_author == account.id
        and role_has(role, own)
    ):
        return
    raise HTTPException(status.HTTP_403_FORBIDDEN, detail="insufficient_capability")


def require_site_admin(account: Account) -> None:
    """Raise 403 unless the caller is a site admin. For routes that act across accounts, where no
    namespace or org role could answer the question."""
    if not account.site_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="site_admin_required")


def require_org_capability(
    repo: Repository, account: Account, org_id: int, cap: Capability
) -> None:
    """Raise 403 unless `account` has `cap` in the org (`org_members` role; no cascade at org level).
    A site admin passes, as on a namespace (see `effective_role`)."""
    if account.site_admin:
        _log_site_admin(account, f"org id {org_id}")
        return
    if not role_has(repo.org_role(org_id, account.id), cap):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="insufficient_capability")


def admit_test_name(name: str, settings: Settings, *, allow: bool, handle: bool = False) -> list[str]:
    """The `test-` rule at every route that creates a namespace or a handle (0.12, one place since 0.46, S51).

    A production instance refuses to *create* the name as well as to publish into it: blocking only the publish
    would leave the name claimed and the caller's quota spent on something nothing can be pushed to. Since 0.14 a
    caller who means it passes `allow_test_data`, and the answer carries the finding as a warning. Through 0.45 the
    personal claim held this block itself, so the organisation's claim and both handle routes had no rule at all.
    """
    refusal = test_data_refusal(name, "", settings, handle=handle)
    if refusal is None:
        return []
    if not allow:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": "test_data_on_prod", "errors": [f"{refusal} {override_hint()}"]},
        )
    return [accepted_anyway(refusal)]


def _rate_identity(request: Request) -> str:
    """Rate-limit key: the authenticated account if the bearer resolves to one, else the API key
    prefix, else the client IP.

    The account is tried first because a bearer *prefix* is not an identity when the bearer is a JWT:
    every HS256 token begins `eyJhbGciOiJIUzI1`, so keying on the first 16 characters collapsed every
    JWT session in the deployment into one shared bucket — one caller's publishes exhausting
    everyone's. Static API keys are distinct in their prefix, so they were unaffected; the bug only
    appeared once JWT sessions were enabled.

    Falling back to the prefix (rather than to the IP) for an unrecognized bearer keeps a bad token
    from sharing a bucket with the anonymous traffic behind the same NAT.
    """
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth.split(" ", 1)[1].strip()
        claims = decode_jwt(request.app.state.settings, token)
        if claims and claims.get("account_id") is not None:
            return f"account:{claims['account_id']}"
        return "key:" + token[:16]
    return "ip:" + (request.client.host if request.client else "unknown")


#: Names the bucket that refused, on a `429 rate_limited`. A header rather than a change to the
#: body: `detail` has been the bare string `"rate_limited"` since 0.4.4 and clients compare it with
#: `==` (our own tests do), so `"rate_limited: enrich"` would be a rename wearing a colon.
RATE_BUCKET_HEADER = "X-RateLimit-Bucket"


def rate_limit(category: str):
    """Dependency factory: enforce the token bucket for `category` (429 on exhaustion).

    The refusal says which bucket (`X-RateLimit-Bucket`) and how long (`Retry-After`, from the
    bucket's own refill — `ceil((1 - tokens) / refill)`, so ~720 on the 5/h `enrich` bucket and
    ~60 on the 60/h `validate` one). Both were missing through 0.25.2, when every `429` said
    `Retry-After: 60` whatever the bucket, which is a number that is right for exactly one of them
    (S23). A caller that got through has its charge stashed on `request.state`, so a handler that
    refuses before doing the priced work can `refund_rate_charge`.
    """

    def _dep(request: Request) -> None:
        limiter = request.app.state.rate_limiter
        identity = _rate_identity(request)
        verdict = limiter.take(identity, category)
        if not verdict.allowed:
            headers = {RATE_BUCKET_HEADER: category}
            if math.isfinite(verdict.retry_after):  # a bucket that never refills has no answer
                headers["Retry-After"] = str(max(1, math.ceil(verdict.retry_after)))
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS, detail="rate_limited", headers=headers
            )
        request.state.rate_charge = (identity, category)

    # Read by `tests/test_ratelimit.py`, which walks the app's routes to learn which buckets are
    # actually asked for — so a route naming a bucket nobody registered fails a test instead of
    # running unlimited.
    _dep.rate_category = category  # type: ignore[attr-defined]
    return _dep


def refund_rate_charge(request: Request) -> None:
    """Give back the token this request's `rate_limit` dependency spent.

    For a handler that refuses *before* the work the bucket prices — today the two
    `503 enrichment_busy` sites, where the gate was full and no enrichment ran. Not for a
    `504 enrichment_timeout` (it ran) and not for `503 enrichment_unavailable`: that box cannot run
    the tier at all, so a token there is neither spent nor saved — retrying does not help until an
    operator changes the deployment, and the bucket refills long before one does.
    """
    charge = getattr(request.state, "rate_charge", None)
    if charge is None:
        return
    request.app.state.rate_limiter.refund(*charge)
    request.state.rate_charge = None
