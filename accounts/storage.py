from pathlib import Path

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.files import File
from django.core.files.storage import FileSystemStorage
from django.utils._os import safe_join
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateResumeStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)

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
        try:
            return super()._open(name, mode)
        except FileNotFoundError:
            legacy_path = self._legacy_path(name)
            if legacy_path is None:
                raise
            return File(open(legacy_path, mode), name=name)

    def exists(self, name):
        return super().exists(name) or self._legacy_path(name) is not None

    def url(self, name):
        raise ValueError('Private resume files do not have public URLs.')