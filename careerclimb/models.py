"""Career Climb: a game login and saved progress for any client, not only Pit Stop workers."""
import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import F
from django.utils import timezone

MAX_ATTEMPTS = 5
LOCK_TIME = timedelta(minutes=15)
# After this many wrong PINs in a row the PIN is turned off until it is reset. Waiting does not help.
MAX_WRONG_IN_A_ROW = 20
SESSION_TIME = timedelta(hours=12)


class ClimbAccount(models.Model):
    """
    One per client. Separate from WorkerAccount on purpose: saving a WorkerAccount
    moves the client to the Pit Stop worker stage.
    """

    client = models.OneToOneField('clients.Client', on_delete=models.CASCADE, related_name='climb_account')
    pin_hash = models.CharField(max_length=128)
    login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    # Unlike login_attempts, a 15 minute lock does not set this back to 0.
    wrong_in_a_row = models.PositiveSmallIntegerField(default=0)
    # Nickname, settings and scores. The game never sends what a learner writes.
    data = models.JSONField(default=dict, blank=True)
    # Goes up with every save, so two open computers cannot overwrite each other.
    version = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Career Climb account {self.pk}'

    @property
    def is_turned_off(self):
        return self.wrong_in_a_row >= MAX_WRONG_IN_A_ROW

    @property
    def is_locked(self):
        return self.is_turned_off or bool(self.locked_until and timezone.now() < self.locked_until)

    def check_pin(self, pin):
        return check_password(pin, self.pin_hash)

    def new_pin(self):
        """Set a random PIN and return it. Only the hash is kept, so it can be shown once."""
        pin = f'{secrets.randbelow(1_000_000):06d}'
        self.pin_hash = make_password(pin)
        self.login_attempts = 0
        self.wrong_in_a_row = 0
        self.locked_until = None
        self.save()
        self.sessions.all().delete()
        return pin

    def failed_login(self):
        ClimbAccount.objects.filter(pk=self.pk).update(
            login_attempts=F('login_attempts') + 1, wrong_in_a_row=F('wrong_in_a_row') + 1)
        ClimbAccount.objects.filter(pk=self.pk, login_attempts__gte=MAX_ATTEMPTS).update(
            login_attempts=0, locked_until=timezone.now() + LOCK_TIME,
        )


class ClimbSession(models.Model):
    account = models.ForeignKey(ClimbAccount, on_delete=models.CASCADE, related_name='sessions')
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(db_index=True)

    @staticmethod
    def hash_token(token):
        return hashlib.sha256(token.encode('utf-8')).hexdigest()

    @classmethod
    def start(cls, account):
        cls.objects.filter(expires_at__lt=timezone.now()).delete()
        token = secrets.token_urlsafe(32)
        cls.objects.create(
            account=account, token_hash=cls.hash_token(token), expires_at=timezone.now() + SESSION_TIME,
        )
        return token
