"""Career Climb API: learner login, saved progress, and the box on the staff client page."""
import json

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from clients.models import Client
from clients.phone_utils import normalize_login_phone, phone_digits
from clients.staff_auth import StaffSessionAuthentication

from .models import ClimbAccount, ClimbSession
from .progress import summarize

MAX_SAVE_CHARS = 1_500_000
# The same words when the PIN is wrong, locked or was never made, so this cannot be used to look up who is a client.
WRONG_LOGIN = (
    'That phone number and PIN do not match, or there were too many wrong tries. '
    'Check them, or wait 15 minutes and try again. Still stuck? Ask staff for a new PIN.'
)


class ClimbLoginThrottle(AnonRateThrottle):
    # A whole computer lab shares one address, so this is loose. The PIN lock does the real work.
    scope = 'climb_login'
    rate = '60/min'


def accounts_for_phone(phone):
    """Families share phones, so one number can match several people."""
    digits = normalize_login_phone(phone)
    if len(digits) < 7:
        return []
    return [
        account for account in ClimbAccount.objects.select_related('client')
        if normalize_login_phone(account.client.phone) == digits
    ]


def new_pin_for(account):
    """A new PIN that nobody else on the same phone number has."""
    others = [other for other in accounts_for_phone(account.client.phone) if other.pk != account.pk]
    pin = account.new_pin()
    while any(other.check_pin(pin) for other in others):
        pin = account.new_pin()
    return pin


def _session(request):
    token = (request.headers.get('Authorization') or '').removeprefix('Token ').strip()
    if not token:
        return None
    return ClimbSession.objects.filter(
        token_hash=ClimbSession.hash_token(token), expires_at__gt=timezone.now(),
    ).first()


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ClimbLoginThrottle])
@transaction.atomic
def climb_login(request):
    pin = phone_digits(request.data.get('pin'))
    # Locked, so guesses sent at the same moment are counted one at a time.
    accounts = list(ClimbAccount.objects.select_for_update().filter(
        pk__in=[account.pk for account in accounts_for_phone(request.data.get('phone'))]).order_by('pk'))
    unlocked = [account for account in accounts if not account.is_locked]
    if accounts and not unlocked:
        make_password(pin)  # take as long as a real check
        return Response({'detail': WRONG_LOGIN}, status=status.HTTP_400_BAD_REQUEST)
    account = next((account for account in unlocked if account.check_pin(pin)), None)
    if account is None:
        if not accounts:
            make_password(pin)  # take as long as a real check
        for candidate in unlocked:
            candidate.failed_login()
        return Response({'detail': WRONG_LOGIN}, status=status.HTTP_400_BAD_REQUEST)
    ClimbAccount.objects.filter(pk=account.pk).update(login_attempts=0, wrong_in_a_row=0, locked_until=None)
    return Response({
        'token': ClimbSession.start(account),
        'account': account.pk,
        'version': account.version,
        'data': account.data,
    })


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def climb_logout(request):
    session = _session(request)
    if session:
        session.delete()
    return Response({'ok': True})


@api_view(['PUT'])
@authentication_classes([])
@permission_classes([AllowAny])
def climb_progress(request):
    """Save the game. 409 means another computer saved first: merge its copy and send again."""
    session = _session(request)
    if not session:
        return Response({'detail': 'Please sign in again.'}, status=status.HTTP_401_UNAUTHORIZED)
    data = request.data.get('data') if isinstance(request.data, dict) else None
    player = data.get('player') if isinstance(data, dict) else None
    if not isinstance(player, dict) or not isinstance(player.get('runs'), list):
        return Response({'detail': 'That is not a saved game.'}, status=status.HTTP_400_BAD_REQUEST)
    if len(json.dumps(data)) > MAX_SAVE_CHARS:
        return Response({'detail': 'That saved game is too big.'}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        account = ClimbAccount.objects.select_for_update().get(pk=session.account_id)
        if request.data.get('version') != account.version:
            return Response({'version': account.version, 'data': account.data}, status=status.HTTP_409_CONFLICT)
        account.data = data
        account.version += 1
        account.save(update_fields=['data', 'version', 'updated_at'])
    return Response({'version': account.version})


@api_view(['GET', 'POST'])
@authentication_classes([StaffSessionAuthentication])
@permission_classes([IsAuthenticated])
def staff_client_climb(request, pk):
    """GET shows progress. POST makes a new PIN, which is shown once and signs out the old one."""
    if not request.user.is_staff:
        return Response({'error': 'Staff access required.'}, status=status.HTTP_403_FORBIDDEN)
    client = Client.objects.filter(pk=pk).first()
    if not client:
        return Response({'error': 'Client not found.'}, status=status.HTTP_404_NOT_FOUND)
    account = ClimbAccount.objects.filter(client=client).first()
    pin = None
    if request.method == 'POST':
        if len(normalize_login_phone(client.phone)) < 7:
            return Response(
                {'error': 'Add a phone number for this client first. They sign in with it.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if account is None:
            account, _ = ClimbAccount.objects.get_or_create(client=client)
        pin = new_pin_for(account)
    return Response({
        'has_pin': account is not None,
        'pin': pin,
        'progress': summarize(account.data) if account else None,
    })
