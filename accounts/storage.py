from pathlib import Path

from botocore.exceptions import ClientError
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, SuspiciousFileOperation
from django.core.files import File
from django.core.files.storage import FileSystemStorage, Storage
from django.utils._os import safe_join
from django.utils.deconstruct import deconstructible
from storages.backends.s3 import S3Storage


@deconstructible
class PrivateResumeStorage(Storage):
    def _use_r2(self):
        return bool(getattr(settings, 'USE_R2_PRIVATE_STORAGE', False))

    def _filesystem_storage(self):
        return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)

    def _r2_storage(self):
        options = getattr(settings, 'R2_PRIVATE_STORAGE_OPTIONS', {}) or {}
        required = ('access_key', 'secret_key', 'bucket_name', 'endpoint_url')
        missing = [key for key in required if not options.get(key)]
        if missing:
            raise ImproperlyConfigured('Cloudflare R2 private storage is missing required options.')
        return S3Storage(
            access_key=options['access_key'],
            secret_key=options['secret_key'],
            bucket_name=options['bucket_name'],
            endpoint_url=options['endpoint_url'],
            region_name=options.get('region_name', 'auto'),
            location=options.get('location', ''),
            signature_version='s3v4',
            addressing_style='path',
            default_acl=None,
            querystring_auth=False,
            file_overwrite=False,
        )

    def _ensure_render_disk_mounted(self):
        if (
            not self._use_r2()
            and not getattr(settings, 'ALLOW_EPHEMERAL_PRIVATE_MEDIA', False)
            and settings.DEPLOYMENT_ENV == 'production'
            and settings.IS_RENDER
            and not Path('/var/data').is_mount()
        ):
            raise ImproperlyConfigured(
                'Render resume storage requires the persistent disk to be mounted at /var/data.'
            )

    @property
    def location(self):
        return str(Path(settings.PRIVATE_MEDIA_ROOT).resolve())

    def _legacy_path(self, name):
        if not name.startswith(('resumes/', 'applications/resumes/')):
            return None
        try:
            path = safe_join(str(Path(settings.MEDIA_ROOT).resolve()), name)
        except SuspiciousFileOperation:
            return None
        return path if Path(path).is_file() else None

    @staticmethod
    def _is_missing_r2_error(error):
        code = str(error.response.get('Error', {}).get('Code', ''))
        status = error.response.get('ResponseMetadata', {}).get('HTTPStatusCode')
        return code in {'NoSuchKey', '404', 'NotFound'} or status == 404

    def _open(self, name, mode='rb'):
        if self._use_r2():
            try:
                return self._r2_storage()._open(name, mode)
            except FileNotFoundError:
                legacy_path = self._legacy_path(name)
                if legacy_path is None:
                    raise
                return File(open(legacy_path, mode), name=name)
            except ClientError as error:
                if not self._is_missing_r2_error(error):
                    raise
                legacy_path = self._legacy_path(name)
                if legacy_path is None:
                    raise FileNotFoundError(name) from error
                return File(open(legacy_path, mode), name=name)

        self._ensure_render_disk_mounted()
        try:
            return self._filesystem_storage()._open(name, mode)
        except FileNotFoundError:
            legacy_path = self._legacy_path(name)
            if legacy_path is None:
                raise
            return File(open(legacy_path, mode), name=name)

    def exists(self, name):
        if self._use_r2():
            try:
                if self._r2_storage().exists(name):
                    return True
            except FileNotFoundError:
                pass
            except ClientError as error:
                if not self._is_missing_r2_error(error):
                    raise
            return self._legacy_path(name) is not None

        self._ensure_render_disk_mounted()
        return self._filesystem_storage().exists(name) or self._legacy_path(name) is not None

    def _save(self, name, content):
        if self._use_r2():
            return self._r2_storage()._save(name, content)
        self._ensure_render_disk_mounted()
        return self._filesystem_storage()._save(name, content)

    def delete(self, name):
        if self._use_r2():
            self._r2_storage().delete(name)
            return
        self._ensure_render_disk_mounted()
        self._filesystem_storage().delete(name)

    def size(self, name):
        if self._use_r2():
            try:
                return self._r2_storage().size(name)
            except FileNotFoundError as error:
                legacy_path = self._legacy_path(name)
                if legacy_path is None:
                    raise FileNotFoundError(name) from error
                return Path(legacy_path).stat().st_size
            except ClientError as error:
                if not self._is_missing_r2_error(error):
                    raise
                legacy_path = self._legacy_path(name)
                if legacy_path is None:
                    raise FileNotFoundError(name) from error
                return Path(legacy_path).stat().st_size
        self._ensure_render_disk_mounted()
        fs = self._filesystem_storage()
        if fs.exists(name):
            return fs.size(name)
        legacy_path = self._legacy_path(name)
        if legacy_path is None:
            raise FileNotFoundError(name)
        return Path(legacy_path).stat().st_size

    def path(self, name):
        if self._use_r2():
            raise NotImplementedError('Cloudflare R2 storage does not support local filesystem paths.')
        return self._filesystem_storage().path(name)

    def url(self, name):
        raise ValueError('Private resume files do not have public URLs.')