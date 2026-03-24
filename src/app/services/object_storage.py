import asyncio
import io
from urllib.parse import urlparse

import httpx
from minio import Minio
from minio.error import S3Error

from app.core.config import settings

_client: Minio | None = None


class ObjectStorageService:
    @staticmethod
    def _get_client() -> Minio:
        global _client
        if _client is None:
            _client = Minio(
                endpoint=settings.minio_endpoint,
                access_key=settings.minio_access_key,
                secret_key=settings.minio_secret_key,
                secure=False,
            )
        return _client

    @staticmethod
    def _ensure_bucket_exists() -> None:
        client = ObjectStorageService._get_client()
        if not client.bucket_exists(settings.minio_bucket):
            client.make_bucket(settings.minio_bucket)

    @staticmethod
    @staticmethod
    def build_literature_thumbnail_key(literature_id: int) -> str:
        return f"literature/thumbnails/{int(literature_id)}.jpg"

    @staticmethod
    def build_user_upload_pdf_key(literature_id: int) -> str:
        return f"literature/user_upload/{int(literature_id)}.pdf"

    @staticmethod
    def build_object_key(source: str, source_id: str, fallback_id: int | None = None) -> str:
        normalized_source = (source or "manual").strip().replace("/", "_")
        raw_id = (source_id or "").strip().replace("/", "_")
        if not raw_id:
            raw_id = f"item-{fallback_id or 'unknown'}"
        return f"literature/{normalized_source}/{raw_id}.pdf"

    @staticmethod
    def to_minio_uri(object_key: str) -> str:
        return f"minio://{settings.minio_bucket}/{object_key}"

    @staticmethod
    def parse_minio_uri(uri: str) -> str | None:
        parsed = urlparse(uri)
        if parsed.scheme != "minio":
            return None
        bucket = parsed.netloc
        if bucket != settings.minio_bucket:
            return None
        key = parsed.path.lstrip("/")
        return key or None

    @staticmethod
    def _upload_bytes_sync(object_key: str, content: bytes, content_type: str = "application/pdf") -> str:
        ObjectStorageService._ensure_bucket_exists()
        client = ObjectStorageService._get_client()
        stream = io.BytesIO(content)
        client.put_object(
            settings.minio_bucket,
            object_key,
            data=stream,
            length=len(content),
            content_type=content_type,
        )
        return ObjectStorageService.to_minio_uri(object_key)

    @staticmethod
    async def upload_jpeg_bytes(object_key: str, content: bytes) -> str:
        if not content:
            raise ValueError("JPEG payload is empty")
        try:
            return await asyncio.to_thread(
                ObjectStorageService._upload_bytes_sync,
                object_key,
                content,
                "image/jpeg",
            )
        except S3Error as exc:
            raise ValueError(f"Failed to upload JPEG to object storage: {exc}") from exc

    @staticmethod
    async def upload_pdf_bytes(object_key: str, content: bytes) -> str:
        if not content:
            raise ValueError("PDF payload is empty")
        if not content.startswith(b"%PDF"):
            raise ValueError("File is not a valid PDF (missing %PDF header)")
        try:
            return await asyncio.to_thread(
                ObjectStorageService._upload_bytes_sync,
                object_key,
                content,
                "application/pdf",
            )
        except S3Error as exc:
            raise ValueError(f"Failed to upload PDF to object storage: {exc}") from exc

    @staticmethod
    async def upload_pdf_from_url(pdf_url: str, object_key: str) -> str:
        try:
            async with httpx.AsyncClient(timeout=90, follow_redirects=True) as client:
                response = await client.get(pdf_url)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ValueError(f"Failed to download PDF: {exc}") from exc

        content_type = response.headers.get("content-type", "application/pdf")
        content = response.content
        if not content:
            raise ValueError("Downloaded PDF file is empty")

        try:
            return await asyncio.to_thread(
                ObjectStorageService._upload_bytes_sync,
                object_key,
                content,
                content_type,
            )
        except S3Error as exc:
            raise ValueError(f"Failed to upload PDF to object storage: {exc}") from exc

    @staticmethod
    def _download_bytes_sync(object_key: str) -> bytes:
        client = ObjectStorageService._get_client()
        response = client.get_object(settings.minio_bucket, object_key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    @staticmethod
    async def download_bytes(object_key: str) -> bytes:
        try:
            return await asyncio.to_thread(ObjectStorageService._download_bytes_sync, object_key)
        except S3Error as exc:
            raise ValueError(f"Failed to read object from storage: {exc}") from exc

    @staticmethod
    def _delete_object_if_exists_sync(object_key: str) -> None:
        client = ObjectStorageService._get_client()
        try:
            client.remove_object(settings.minio_bucket, object_key)
        except S3Error as exc:
            if exc.code in {"NoSuchBucket", "NoSuchKey"}:
                return
            raise

    @staticmethod
    async def delete_object_if_exists(object_key: str) -> None:
        try:
            await asyncio.to_thread(ObjectStorageService._delete_object_if_exists_sync, object_key)
        except S3Error as exc:
            raise ValueError(f"Failed to delete object from storage: {exc}") from exc
