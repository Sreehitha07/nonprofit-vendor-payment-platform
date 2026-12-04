from functools import lru_cache
from pathlib import Path

from supabase import Client, create_client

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
    """
    Use Supabase Storage when both production
    credentials are configured.

    Otherwise fall back to local storage for
    development and automated tests.
    """
    return bool(
        settings.supabase_url
        and settings.supabase_secret_key
    )


@lru_cache(maxsize=1)
def get_storage_client() -> Client:
    if not cloud_storage_enabled():
        raise RuntimeError(
            "Supabase Storage is not configured"
        )

    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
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


def upload_file_bytes(
    object_path: str,
    data: bytes,
    content_type: str,
) -> None:
    """
    Store file bytes.

    Production:
        Supabase private Storage bucket.

    Local/test:
        backend/uploads directory.
    """
    if cloud_storage_enabled():
        client = get_storage_client()

        client.storage.from_(
            settings.supabase_bucket
        ).upload(
            path=object_path,
            file=data,
            file_options={
                "content-type": content_type,
                "upsert": "false",
            },
        )

        return

    local_path = _local_path(
        object_path
    )

    local_path.write_bytes(
        data
    )


def download_file_bytes(
    object_path: str,
) -> bytes:
    """
    Retrieve stored file bytes.
    """
    if cloud_storage_enabled():
        client = get_storage_client()

        return client.storage.from_(
            settings.supabase_bucket
        ).download(
            object_path
        )

    local_path = _local_path(
        object_path
    )

    if not local_path.is_file():
        raise FileNotFoundError(
            f"Stored file not found: "
            f"{object_path}"
        )

    return local_path.read_bytes()


def delete_file(
    object_path: str,
) -> None:
    """
    Delete a stored object.
    """
    if cloud_storage_enabled():
        client = get_storage_client()

        client.storage.from_(
            settings.supabase_bucket
        ).remove(
            [object_path]
        )

        return

    local_path = _local_path(
        object_path
    )

    local_path.unlink(
        missing_ok=True
    )