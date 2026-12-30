from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from clients.models import Client
from clients.models_extensions import WorkerAccount

from .models import ClimbAccount, ClimbSession
from .progress import summarize


def make_client(first='Test', phone='(415) 555-0101'):
    return Client.objects.create(
        first_name=first, last_name='Learner', phone=phone, gender='M',
        training_interest='citybuild', status='active',
    )


def saved(*runs, **player):
    return {'player': {'name': 'Ace', 'runs': list(runs), 'stars': {}, **player}, 'settings': {}}


class CareerClimbTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = make_client()
        self.staff = APIClient()
        self.staff.force_login(get_user_model().objects.create_user('staff1', password='x', role='counselor'))
        self.game = APIClient()
        self.url = f'/api/staff/clients/{self.person.pk}/climb/'

    def login(self, pin, phone='4155550101'):
        return self.game.post('/api/climb/login/', {'phone': phone, 'pin': pin}, format='json')

    def put(self, token, data, version=0):
        return self.game.put(
            '/api/climb/progress/', {'version': version, 'data': data}, format='json',
            HTTP_AUTHORIZATION=f'Token {token}',
        )

    def test_any_client_can_sign_in_save_and_come_back(self):
        self.assertFalse(self.staff.get(self.url).data['has_pin'])
        pin = self.staff.post(self.url).data['pin']
        self.assertEqual(len(pin), 6)
        self.assertIsNone(self.staff.get(self.url).data['pin'])
        first = self.login(pin)
        self.assertEqual(first.data['data'], {})
        run = {'ts': 1, 'type': 'check', 'wpm': 20, 'secs': 60}
        self.assertEqual(self.put(first.data['token'], saved(run)).data['version'], 1)
        again = self.login(pin, '+1 415-555-0101')
        self.assertEqual(again.data['data']['player']['runs'], [run])
        self.assertEqual(self.staff.get(self.url).data['progress']['speeds'][0]['now'], 20)

    def test_game_login_does_not_touch_pit_stop(self):
        stage = self.person.pit_stop_stage
        self.login(self.staff.post(self.url).data['pin'])
        self.person.refresh_from_db()
        self.assertEqual(self.person.pit_stop_stage, stage)
        self.assertFalse(WorkerAccount.objects.exists())

    def test_game_token_opens_nothing_else(self):
        token = self.login(self.staff.post(self.url).data['pin']).data['token']
        for path in ('/api/staff/clients/', '/api/clients/', '/api/worker/profile/', self.url):
            response = self.game.get(path, HTTP_AUTHORIZATION=f'Token {token}')
            self.assertIn(response.status_code, (401, 403), path)

    def test_only_staff_can_make_a_pin(self):
        self.assertEqual(self.game.post(self.url).status_code, 403)
        volunteer = APIClient()
        volunteer.force_login(get_user_model().objects.create_user('v', password='x', role='volunteer'))
        self.assertEqual(volunteer.post(self.url).status_code, 403)
        self.assertFalse(ClimbAccount.objects.exists())

    def test_wrong_pins_lock_and_a_new_pin_unlocks(self):
        pin = self.staff.post(self.url).data['pin']
        wrong = '000000' if pin != '000000' else '111111'
        for _ in range(5):
            self.assertEqual(self.login(wrong).status_code, 400)
        locked = self.login(pin)
        unknown = self.login(pin, '4155559999')  # locked must look the same as not a client
        self.assertEqual((locked.status_code, locked.data), (unknown.status_code, unknown.data))
        self.assertEqual(self.login(self.staff.post(self.url).data['pin']).status_code, 200)

    def test_twenty_wrong_pins_turn_it_off_until_it_is_reset(self):
        pin = self.staff.post(self.url).data['pin']
        wrong = '000000' if pin != '000000' else '111111'

        def guess(times):
            for _ in range(times):
                cache.clear()  # the per-address limit is not what is being tested
                self.assertEqual(self.login(wrong).status_code, 400)
                ClimbAccount.objects.update(locked_until=None)  # as if they waited 15 minutes

        guess(19)
        self.assertEqual(self.login(pin).status_code, 200)  # the right PIN starts the count again
        guess(20)
        self.assertEqual(self.login(pin).status_code, 400)
        self.assertEqual(self.login(self.staff.post(self.url).data['pin']).status_code, 200)

    def test_new_pin_ends_old_sessions(self):
        pin = self.staff.post(self.url).data['pin']
        token = self.login(pin).data['token']
        self.staff.post(self.url)
        self.assertEqual(self.put(token, saved()).status_code, 401)

    def test_logout_and_expiry(self):
        pin = self.staff.post(self.url).data['pin']
        token = self.login(pin).data['token']
        self.game.post('/api/climb/logout/', HTTP_AUTHORIZATION=f'Token {token}')
        self.assertEqual(self.put(token, saved()).status_code, 401)
        token = self.login(pin).data['token']
        ClimbSession.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.put(token, saved()).status_code, 401)

    def test_people_sharing_a_phone_stay_separate(self):
        other = make_client('Other', '4155550101')
        mine = self.staff.post(self.url).data['pin']
        theirs = self.staff.post(f'/api/staff/clients/{other.pk}/climb/').data['pin']
        self.assertNotEqual(self.login(mine).data['account'], self.login(theirs).data['account'])

    def test_second_computer_cannot_overwrite_the_first(self):
        pin = self.staff.post(self.url).data['pin']
        one, two = self.login(pin).data['token'], self.login(pin).data['token']
        self.put(one, saved({'ts': 1, 'type': 'check', 'wpm': 20}))
        clash = self.put(two, saved({'ts': 2, 'type': 'check', 'wpm': 30}))
        self.assertEqual(clash.status_code, 409)
        self.assertEqual(clash.data['version'], 1)
        self.assertEqual(clash.data['data']['player']['runs'][0]['wpm'], 20)

    def test_bad_saves_are_refused(self):
        token = self.login(self.staff.post(self.url).data['pin']).data['token']
        for bad in (None, [], {}, {'player': 'x'}, {'player': {'runs': 'x'}}, saved(name='x' * 1_600_000)):
            self.assertEqual(self.put(token, bad).status_code, 400)

    def test_summary_survives_odd_data(self):
        self.assertIsNone(summarize({}))
        result = summarize(saved('x', {'ts': 'x', 'wpm': 'y'}, {'ts': 1e30, 'wpm': 9, 'kind': 'plain'}, stars=[]))
        self.assertEqual(result['levels_done'], 0)
