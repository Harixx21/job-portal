from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, SuspiciousFileOperation
from django.core.files import File
from django.core.files.storage import FileSystemStorage
from django.utils._os import safe_join
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateResumeStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)

    def _ensure_render_disk_mounted(self):
        if (
            settings.DEPLOYMENT_ENV == 'production'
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

    def _open(self, name, mode='rb'):
        self._ensure_render_disk_mounted()
        try:
            return super()._open(name, mode)
        except FileNotFoundError:
            legacy_path = self._legacy_path(name)
            if legacy_path is None:
                raise
            return File(open(legacy_path, mode), name=name)

    def exists(self, name):
        self._ensure_render_disk_mounted()
        return super().exists(name) or self._legacy_path(name) is not None

    def _save(self, name, content):
        self._ensure_render_disk_mounted()
        return super()._save(name, content)

    def url(self, name):
        raise ValueError('Private resume files do not have public URLs.')