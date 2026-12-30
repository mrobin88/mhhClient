"""Barcode API: the front door scan, and the barcode box on the staff client page."""
import logging
from datetime import timedelta

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from clients.kiosk_views import KIOSK_NOTE_AUTHOR
from clients.models import CaseNote, Client
from clients.staff_auth import StaffSessionAuthentication
from profiles.models import WorkProfile

from . import texts, wallet
from .codes import clean_code
from .models import ClientBarcode
from .visits import record_visit, visit_summary

logger = logging.getLogger('clients')

SCAN_NOTE = 'Checked in by scanning their barcode.'
# A second beep in this window is the same visit.
REPEAT_WINDOW = timedelta(minutes=10)


class BarcodeScanThrottle(AnonRateThrottle):
    # Everyone who comes in scans from the same address, so this has to fit a busy class.
    scope = 'barcode_scan'
    rate = '60/min'


class CardThrottle(AnonRateThrottle):
    scope = 'client_card'
    rate = '60/min'


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([BarcodeScanThrottle])
def barcode_check_in(request):
    """
    POST { code } -> { first_name, already_checked_in, texted }.

    Saves the visit the same way as the phone check-in. The kiosk has no login, so
    this gives back a first name and no other details about them.
    """
    code = clean_code(request.data.get('code') if isinstance(request.data, dict) else None)
    with transaction.atomic():
        # Locked so two quick scans cannot both save a visit.
        barcode = ClientBarcode.objects.select_for_update().filter(code=code).first() if code else None
        if barcode is None:
            return Response(
                {'detail': 'We could not find that barcode. Use your phone number, or see staff.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        client = Client.objects.only('id', 'first_name', 'phone', 'sms').get(pk=barcode.client_id)
        already = CaseNote.objects.filter(
            client_id=client.pk,
            staff_member=KIOSK_NOTE_AUTHOR,
            created_at__gte=timezone.now() - REPEAT_WINDOW,
        ).exists()
        texted = not already and texts.will_ask(client)
        if not already:
            note = CaseNote.objects.create(
                client_id=client.pk,
                staff_member=KIOSK_NOTE_AUTHOR,
                note_type='general',
                content=SCAN_NOTE,
                note_date=timezone.localdate(),
            )
            record_visit(client.pk)
        if texted:
            transaction.on_commit(
                lambda: texts.run_in_background(texts.ask_reason, client.pk, note.pk)
            )
    return Response(
        {'first_name': client.first_name, 'already_checked_in': already, 'texted': texted},
        status=status.HTTP_200_OK if already else status.HTTP_201_CREATED,
    )


def _card(code):
    code = clean_code(code)
    row = ClientBarcode.objects.filter(code=code).values_list(
        'client__first_name', 'client__last_name', 'client__work_profile__slug', 'client_id').first() if code else None
    if not row:
        return None
    return {'code': code, 'name': ' '.join(row[:2]), 'link': wallet.profile_link(row[2]), 'client_id': row[3]}


def card_data(found):
    google_url = ''
    if wallet.google_ready():
        try:
            google_url = wallet.google_save_url(found['name'], found['code'], found['link'])
        except Exception:
            logger.exception('Could not make a Google Wallet link')
    return {'name': found['name'], 'code': found['code'], 'apple': wallet.apple_ready(), 'google_url': google_url}


CARD_NOT_FOUND = {'detail': 'We could not find this card. Ask staff to send you a new link.'}


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([CardThrottle])
def card(request):
    """POST { code } -> what the client's own card page shows. The code in their link is the key."""
    found = _card(request.data.get('code') if isinstance(request.data, dict) else None)
    if not found:
        return Response(CARD_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
    return Response({**card_data(found), 'visits': visit_summary(found['client_id'])})


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([CardThrottle])
def card_apple(request, code):
    found = _card(code)
    if not found or not wallet.apple_ready():
        return Response(CARD_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
    try:
        data = wallet.apple_pass(found['name'], found['code'], found['link'])
    except Exception:
        logger.exception('Could not make an Apple Wallet pass')
        return Response(
            {'detail': 'The wallet card is not working right now. A screenshot of your barcode works too.'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    response = HttpResponse(data, content_type='application/vnd.apple.pkpass')
    response['Content-Disposition'] = 'attachment; filename="mhh-card.pkpass"'
    response['Cache-Control'] = 'no-store'
    return response


@api_view(['GET', 'POST'])
@authentication_classes([StaffSessionAuthentication])
@permission_classes([IsAuthenticated])
def staff_client_barcode(request, pk):
    """GET the barcode. POST { delivery: 'sms' | 'email' } sends the client a link to it."""
    if not request.user.is_staff:
        return Response({'error': 'Staff access required.'}, status=status.HTTP_403_FORBIDDEN)
    client = Client.objects.defer('ssn').filter(pk=pk).first()
    if not client:
        return Response({'error': 'Client not found.'}, status=status.HTTP_404_NOT_FOUND)
    barcode, _ = ClientBarcode.objects.get_or_create(client_id=pk)
    if request.method == 'GET':
        found = _card(barcode.code)
        return Response({
            'code': barcode.code, 'name': found['name'],
            'profile': WorkProfile.objects.filter(client_id=pk).values_list('slug', flat=True).first() or '',
        })
    delivery = request.data.get('delivery') if isinstance(request.data, dict) else None
    if delivery not in ('sms', 'email'):
        return Response({'error': 'Choose text or email.'}, status=status.HTTP_400_BAD_REQUEST)
    sent, detail = texts.send_card_link(client, barcode.code, delivery)
    if not sent:
        return Response({'error': detail}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'detail': detail})


@api_view(['GET'])
@authentication_classes([StaffSessionAuthentication])
@permission_classes([IsAuthenticated])
def staff_client_visits(request, pk):
    if not request.user.is_staff:
        return Response({'error': 'Staff access required.'}, status=status.HTTP_403_FORBIDDEN)
    if not Client.objects.filter(pk=pk).exists():
        return Response({'error': 'Client not found.'}, status=status.HTTP_404_NOT_FOUND)
    return Response(visit_summary(pk))
