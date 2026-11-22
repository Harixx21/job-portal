from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


def validate_resume_file(file):
    ext = Path(file.name).suffix.lower()
    if ext not in {'.pdf', '.doc', '.docx'}:
        raise ValidationError('Resume must be a PDF, DOC, or DOCX file.')
    if file.size > 5 * 1024 * 1024:
        raise ValidationError('Resume size cannot exceed 5 MB.')
    position = file.tell()
    try:
        file.seek(0)
        signature = file.read(8)
        if ext == '.pdf' and not signature.startswith(b'%PDF-'):
            raise ValidationError('Resume file content does not match its extension.')
        if ext == '.doc' and signature != bytes.fromhex('D0CF11E0A1B11AE1'):
            raise ValidationError('Resume file content does not match its extension.')
        if ext == '.docx':
            try:
                with ZipFile(file) as archive:
                    required_parts = {'[Content_Types].xml', 'word/document.xml'}
                    if not required_parts.issubset(archive.namelist()):
                        raise ValidationError('Resume file content does not match its extension.')
            except BadZipFile as error:
                raise ValidationError('Resume file content does not match its extension.') from error
    finally:
        file.seek(position)


def validate_image_file(file):
    ext = Path(file.name).suffix.lower()
    if ext not in {'.jpg', '.jpeg', '.png'}:
        raise ValidationError('Image must be a JPG, JPEG, or PNG file.')
    if file.size > 3 * 1024 * 1024:
        raise ValidationError('Image size cannot exceed 3 MB.')
    expected_format = 'PNG' if ext == '.png' else 'JPEG'
    position = file.tell()
    try:
        file.seek(0)
        with Image.open(file) as image:
            image.verify()
            if image.format != expected_format:
                raise ValidationError('Image file content does not match its extension.')
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ValidationError('Image file is invalid or does not match its extension.') from error
    finally:
        file.seek(position)
