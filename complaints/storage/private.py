
from django.core.files.storage import FileSystemStorage
from django.core.exceptions import ImproperlyConfigured


class PrivateFileSystemStorage(FileSystemStorage):
    """
    Storage backend for confidential complaint attachments.

    Files can be saved and opened by authorised application code,
    but this storage backend never generates public URLs.
    """

    def url(self, name):
        raise ImproperlyConfigured(
            "Complaint attachments do not have public URLs. "
            "Use the protected complaint image endpoint."
        )
