import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from clients.models import Client
from clients.models_extensions import ClientTextMessage

from .models import ClientBarcode
from .texts import save_reply

logger = logging.getLogger('clients')


@receiver(post_save, sender=Client, dispatch_uid='barcodes_create_for_client')
def create_barcode(sender, instance, created, raw=False, **kwargs):
    """Every way of adding a client (signup, staff app, admin) gets a barcode."""
    if created and not raw:
        ClientBarcode.objects.get_or_create(client=instance)


@receiver(post_save, sender=ClientTextMessage, dispatch_uid='barcodes_save_check_in_reply')
def save_check_in_reply(sender, instance, created, raw=False, **kwargs):
    if not created or raw or instance.direction != ClientTextMessage.DIRECTION_INBOUND:
        return
    try:
        save_reply(instance)
    except Exception:
        logger.exception('Could not add a check-in reply to the visit note')
