"""What `RegistryClient` raises. Apart from it because the store reader (`store.py`) raises them too and `client.py`
imports that; import them from `just_dna_registry.client`, as before."""

from collections.abc import Mapping
from typing import Any

from just_dna_registry.models.api import ALIAS_HEADER
from just_dna_registry.version import VersionInfo


class RegistryError(RuntimeError):
    """A non-2xx response from the registry API.

    `headers` is the response's, lower-cased, because through 0.25.2 this carried the status and
    body only — so a `429`'s `Retry-After`, sent by the server and forwarded by the console proxy,
    reached no Python caller (S23). `retry_after` and `bucket` read the two headers a `429
    rate_limited` carries; both are `None` where the server sent neither. `namespace_current` reads
    `X-Namespace-Current`, which a `409 namespace_taken` carries when the name asked for is a renamed
    namespace's old name (0.29).
    """

    def __init__(
        self, status_code: int, detail: Any, *, headers: Mapping[str, str] | None = None
    ) -> None:
        self.status_code = status_code
        self.detail = detail
        self.headers: dict[str, str] = {k.lower(): v for k, v in (headers or {}).items()}
        message = f"HTTP {status_code}: {detail}"
        if self.bucket is not None:
            message += f" ({self.bucket} bucket"
            if self.retry_after is not None:
                message += f", retry after {self.retry_after}s"
            message += ")"
        elif self.retry_after is not None:
            message += f" (retry after {self.retry_after}s)"
        if self.namespace_current is not None:
            message += f" (that name now resolves to {self.namespace_current})"
        super().__init__(message)

    @property
    def namespace_current(self) -> str | None:
        """The namespace an old name points to, from `X-Namespace-Current` (0.29), else `None`."""
        return self.headers.get(ALIAS_HEADER.lower())

    @property
    def retry_after(self) -> int | None:
        """Seconds from `Retry-After`, or `None` when absent (or not an integer count of seconds)."""
        value = self.headers.get("retry-after")
        if value is None or not value.strip().isdigit():
            return None
        return int(value)

    @property
    def bucket(self) -> str | None:
        """Which token bucket refused, from `X-RateLimit-Bucket` on a `429 rate_limited`."""
        return self.headers.get("x-ratelimit-bucket")


class VersionMismatchError(RegistryError):
    """The server and this client disagree on the API / `just-dna-format` contract, so exchanging
    compiled artifacts would collide. Raised before publish/download rather than letting a cryptic
    digest or shape error surface downstream."""

    def __init__(self, message: str, *, server: VersionInfo, client: VersionInfo) -> None:
        # 409 Conflict mirrors the API's "your request conflicts with server state" family.
        super().__init__(409, message)
        self.server = server
        self.client = client


class StoreCannotAnswer(RegistryError):
    """A request only a running registry can serve, asked of its store: anything that writes, and a read whose answer
    is not in the store (a counter, a hint, a filter the index cannot apply)."""

    def __init__(self, asked: str, why: str) -> None:
        super().__init__(501, f"{asked}: {why}. Ask a running registry")
        self.asked = asked
