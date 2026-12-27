from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Independent login in the database selected by the process profile."""
