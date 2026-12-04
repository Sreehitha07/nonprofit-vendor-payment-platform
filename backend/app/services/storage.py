import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.config import settings


LOCAL_STORAGE_DIR = (
    Path(__file__).resolve().parents[2]
    / "uploads"
)

LOCAL_STORAGE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


def cloud_storage_enabled() -> bool:
    return bool(
        settings.supabase_url
        and settings.supabase_secret_key
    )


def _local_path(
    object_path: str,
) -> Path:
    path = (
        LOCAL_STORAGE_DIR
        / object_path
    )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path


def _storage_headers(
    content_type: str | None = None,
) -> dict[str, str]:
    headers = {
        "apikey": settings.supabase_secret_key,
        "Authorization": (
            f"Bearer {settings.supabase_secret_key}"
        ),
    }

    if content_type:
        headers["Content-Type"] = content_type

    return headers


def _storage_base_url() -> str:
    return (
        settings.supabase_url.rstrip("/")
        + "/storage/v1"
    )


def upload_file_bytes(
    object_path: str,
    data: bytes,
    content_type: str,
) -> None:
    """
    Production:
        Store file in Supabase Storage.

    Local/tests:
        Store file under backend/uploads.
    """
    if not cloud_storage_enabled():
        _local_path(
            object_path
        ).write_bytes(
            data
        )
        return

    bucket = quote(
        settings.supabase_bucket,
        safe="",
    )

    encoded_path = quote(
        object_path,
        safe="/",
    )

    url = (
        f"{_storage_base_url()}"
        f"/object/{bucket}/{encoded_path}"
    )

    headers = _storage_headers(
        content_type
    )

    headers["x-upsert"] = "false"

    request = Request(
        url=url,
        data=data,
        headers=headers,
        method="POST",
    )

    try:
        with urlopen(
            request,
            timeout=30,
        ):
            return

    except HTTPError as exc:
        body = (
            exc.read()
            .decode(
                "utf-8",
                errors="replace",
            )
        )

        raise RuntimeError(
            "Supabase upload failed "
            f"with status {exc.code}: {body}"
        ) from exc

    except URLError as exc:
        raise RuntimeError(
            "Unable to connect to "
            "Supabase Storage"
        ) from exc


def download_file_bytes(
    object_path: str,
) -> bytes:
    """
    Retrieve stored file bytes.
    """
    if not cloud_storage_enabled():
        local_path = _local_path(
            object_path
        )

        if not local_path.is_file():
            raise FileNotFoundError(
                "Stored document file "
                "was not found"
            )

        return local_path.read_bytes()

    bucket = quote(
        settings.supabase_bucket,
        safe="",
    )

    encoded_path = quote(
        object_path,
        safe="/",
    )

    url = (
        f"{_storage_base_url()}"
        f"/object/authenticated/"
        f"{bucket}/{encoded_path}"
    )

    request = Request(
        url=url,
        headers=_storage_headers(),
        method="GET",
    )

    try:
        with urlopen(
            request,
            timeout=30,
        ) as response:
            return response.read()

    except HTTPError as exc:
        if exc.code == 404:
            raise FileNotFoundError(
                "Stored document file "
                "was not found"
            ) from exc

        body = (
            exc.read()
            .decode(
                "utf-8",
                errors="replace",
            )
        )

        raise RuntimeError(
            "Supabase download failed "
            f"with status {exc.code}: {body}"
        ) from exc

    except URLError as exc:
        raise RuntimeError(
            "Unable to connect to "
            "Supabase Storage"
        ) from exc


def delete_file(
    object_path: str,
) -> None:
    """
    Delete a stored object.
    """
    if not cloud_storage_enabled():
        _local_path(
            object_path
        ).unlink(
            missing_ok=True
        )
        return

    bucket = quote(
        settings.supabase_bucket,
        safe="",
    )

    url = (
        f"{_storage_base_url()}"
        f"/object/{bucket}"
    )

    payload = json.dumps(
        {
            "prefixes": [
                object_path
            ]
        }
    ).encode("utf-8")

    request = Request(
        url=url,
        data=payload,
        headers=_storage_headers(
            "application/json"
        ),
        method="DELETE",
    )

    try:
        with urlopen(
            request,
            timeout=30,
        ):
            return

    except HTTPError as exc:
        # A missing/stale file should not prevent
        # deletion of its database metadata.
        if exc.code == 404:
            return

        body = (
            exc.read()
            .decode(
                "utf-8",
                errors="replace",
            )
        )

        raise RuntimeError(
            "Supabase delete failed "
            f"with status {exc.code}: {body}"
        ) from exc

    except URLError as exc:
        raise RuntimeError(
            "Unable to connect to "
            "Supabase Storage"
        ) from exc