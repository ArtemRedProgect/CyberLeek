from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from .models import Booking, Computer, News, Profile, SubscriptionPlan, UserSubscription, Zone
from .services import calculate_booking_cost, is_pc_available, validate_and_apply_promo

PromoCode = Booking._meta.get_field('promo_code').related_model

def make_zone(name='Стандарт', day_price='7.00', night_price='5.00', gpu='RTX 4070', games='CS2, Dota 2'):
    field_names = {f.name for f in Zone._meta.get_fields()}
    defaults = {
        'name': name,
        'price_per_hour': Decimal(day_price),
        'night_price_per_hour': Decimal(night_price),
        'cpu': 'Intel Core i7',
        'gpu': gpu,
        'ram': '32 ГБ DDR5',
        'monitor': '27" 240 Гц',
        'peripherals': 'Механическая клавиатура, игровая мышь',
        'installed_games': games,
        'description': f'Игровая зона {name}',
    }
    payload = {k: v for k, v in defaults.items() if k in field_names}
    return Zone.objects.create(**payload)

def make_plan(zone, name='Пакет 10 часов', hours=10, duration_days=30, price='55.00'):
    field_names = {f.name for f in SubscriptionPlan._meta.get_fields()}
    defaults = {
        'name': name,
        'zone': zone,
        'hours': hours,
        'duration_days': duration_days,
        'price': Decimal(price),
        'description': f'Абонемент {name}',
    }
    payload = {k: v for k, v in defaults.items() if k in field_names}
    return SubscriptionPlan.objects.create(**payload)

def make_promo(code='CYBER20', discount_percent=20, is_active=True, valid_until=None):
    field_names = {f.name for f in PromoCode._meta.get_fields()}
    payload = {'code': code}
    if 'discount_percent' in field_names:
        payload['discount_percent'] = discount_percent
    elif 'discount' in field_names:
        payload['discount'] = discount_percent
    if 'is_active' in field_names:
        payload['is_active'] = is_active
    for expiry_attr in ('valid_until', 'expires_at', 'valid_to', 'end_date'):
        if expiry_attr in field_names:
            payload[expiry_attr] = valid_until
            break
    return PromoCode.objects.create(**payload)

def reverse_first(candidates, **kwargs):
    for name in candidates:
        try:
            return reverse(name, kwargs=kwargs or None)
        except NoReverseMatch:
            continue
    raise NoReverseMatch(f'Ни один из маршрутов не найден: {candidates}')

class AuthAndProfileTests(TestCase):
    def test_user_registration_auto_creates_profile(self):
        register_url = reverse('club:register')
        form_data = {
            'username': 'cyber_player',
            'email': 'Player@Example.COM',
            'phone': '+375291234567',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        }

        response = self.client.post(register_url, data=form_data)

        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username='cyber_player')
        self.assertEqual(user.email, 'player@example.com')
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertEqual(user.profile.balance, Decimal('0.00'))
        self.assertEqual(user.profile.total_hours, 0)
        self.assertEqual(user.profile.cashback_percent, 5)
        self.assertEqual(user.profile.phone, '+375291234567')

    def test_duplicate_email_registration_is_rejected(self):
        User.objects.create_user(username='first_user', email='dup@example.com', password='Password123!')
        register_url = reverse('club:register')

        response = self.client.post(register_url, data={
            'username': 'second_user',
            'email': 'DUP@example.com',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='second_user').exists())

    def test_anonymous_user_redirected_from_profile_and_booking(self):
        profile_url = reverse('club:profile')
        booking_url = reverse('club:booking_create')

        profile_resp = self.client.get(profile_url)
        booking_resp = self.client.get(booking_url)

        self.assertEqual(profile_resp.status_code, 302)
        self.assertIn('/login/', profile_resp.url)
        self.assertEqual(booking_resp.status_code, 302)
        self.assertIn('/login/', booking_resp.url)


class TariffAndPromoServiceTests(TestCase):
    def setUp(self):
        self.zone = make_zone(name='Премиум', day_price='10.00', night_price='7.00')
        self.today = timezone.localdate()

    def test_day_night_and_boundary_tariff_calculation(self):
        day_cost = calculate_booking_cost(self.zone, start_hour=14, end_hour=17)
        night_cost = calculate_booking_cost(self.zone, start_hour=1, end_hour=4)
        boundary_cost = calculate_booking_cost(self.zone, start_hour=22, end_hour=24)

        self.assertEqual(day_cost, Decimal('30.00'))
        self.assertEqual(night_cost, Decimal('21.00'))
        self.assertEqual(boundary_cost, Decimal('17.00'))

    def test_valid_promo_code_applies_discount(self):
        make_promo(code='CYBER20', discount_percent=20, is_active=True, valid_until=self.today + timedelta(days=5))

        promo, discount, final_price, error = validate_and_apply_promo('cyber20', Decimal('50.00'))

        self.assertIsNone(error)
        self.assertIsNotNone(promo)
        self.assertEqual(discount, Decimal('10.00'))
        self.assertEqual(final_price, Decimal('40.00'))

    def test_expired_inactive_and_unknown_promo_codes_rejected(self):
        make_promo(code='OLD15', discount_percent=15, is_active=True, valid_until=self.today - timedelta(days=1))
        make_promo(code='OFF10', discount_percent=10, is_active=False, valid_until=self.today + timedelta(days=5))

        _, _, price_expired, err_expired = validate_and_apply_promo('OLD15', Decimal('40.00'))
        _, _, price_inactive, err_inactive = validate_and_apply_promo('OFF10', Decimal('40.00'))
        _, _, price_unknown, err_unknown = validate_and_apply_promo('NO_SUCH_CODE', Decimal('40.00'))

        self.assertIsNotNone(err_expired)
        self.assertEqual(price_expired, Decimal('40.00'))
        self.assertIsNotNone(err_inactive)
        self.assertEqual(price_inactive, Decimal('40.00'))
        self.assertIsNotNone(err_unknown)
        self.assertEqual(price_unknown, Decimal('40.00'))


class BookingAndSlotsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='gamer1', email='g1@example.com', password='Password123!')
        self.user.profile.balance = Decimal('100.00')
        self.user.profile.save(update_fields=['balance'])

        self.zone = make_zone(name='Стандарт', day_price='10.00', night_price='6.00')
        self.pc1 = Computer.objects.create(zone=self.zone, name='ПК #1', is_active=True)
        self.tomorrow = timezone.localdate() + timedelta(days=1)

    def test_create_booking_with_wallet_accrues_cashback(self):
        self.client.force_login(self.user)
        url = reverse('club:booking_create')

        response = self.client.post(url, data={
            'computer': self.pc1.id,
            'date': self.tomorrow.isoformat(),
            'start_hour': 14,
            'duration': 2,
            'payment_method': 'wallet',
            'promo_code': '',
        })

        self.assertEqual(response.status_code, 302)
        booking = Booking.objects.get(user=self.user, computer=self.pc1)
        self.assertEqual(booking.total_price, Decimal('20.00'))
        self.assertEqual(booking.cashback_earned, Decimal('1.00'))
        self.assertEqual(booking.status, 'active')

        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.balance, Decimal('81.00'))
        self.assertEqual(self.user.profile.total_hours, 2)

    def test_overlapping_slot_blocked_and_adjacent_slot_allowed(self):
        Booking.objects.create(
            user=self.user,
            computer=self.pc1,
            date=self.tomorrow,
            start_hour=14,
            end_hour=17,
            total_price=Decimal('30.00'),
            cashback_earned=Decimal('1.50'),
            status='active',
        )
        self.client.force_login(self.user)
        url = reverse('club:booking_create')

        overlap_resp = self.client.post(url, data={
            'computer': self.pc1.id,
            'date': self.tomorrow.isoformat(),
            'start_hour': 16,
            'duration': 2,
            'payment_method': 'wallet',
        })

        self.assertEqual(overlap_resp.status_code, 200)
        self.assertFalse(is_pc_available(self.pc1, self.tomorrow, 16, 18))
        self.assertEqual(Booking.objects.filter(computer=self.pc1, status='active').count(), 1)

        self.assertTrue(is_pc_available(self.pc1, self.tomorrow, 17, 19))
        adjacent_resp = self.client.post(url, data={
            'computer': self.pc1.id,
            'date': self.tomorrow.isoformat(),
            'start_hour': 17,
            'duration': 2,
            'payment_method': 'wallet',
        })

        self.assertEqual(adjacent_resp.status_code, 302)
        self.assertEqual(Booking.objects.filter(computer=self.pc1, status='active').count(), 2)


class SubscriptionBookingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='sub_user', email='sub@example.com', password='Password123!')
        self.user.profile.balance = Decimal('100.00')
        self.user.profile.save(update_fields=['balance'])

        self.eco_zone = make_zone(name='Эконом', day_price='5.00', night_price='3.50')
        self.vip_zone = make_zone(name='Премиум', day_price='12.00', night_price='9.00')
        self.eco_pc = Computer.objects.create(zone=self.eco_zone, name='Эконом #1', is_active=True)
        self.vip_pc = Computer.objects.create(zone=self.vip_zone, name='Премиум #1', is_active=True)
        self.eco_plan = make_plan(zone=self.eco_zone, name='Эконом 10ч', hours=10, price='40.00')
        self.tomorrow = timezone.localdate() + timedelta(days=1)

    def test_buy_subscription_and_pay_booking_with_hours(self):
        self.client.force_login(self.user)
        buy_url = reverse_first(['club:buy_subscription', 'club:subscription_buy'], pk=self.eco_plan.pk)

        buy_resp = self.client.post(buy_url)

        self.assertEqual(buy_resp.status_code, 302)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.balance, Decimal('60.00'))
        sub = UserSubscription.objects.get(user=self.user, plan=self.eco_plan)
        self.assertEqual(sub.remaining_hours, 10)

        book_resp = self.client.post(reverse('club:booking_create'), data={
            'computer': self.eco_pc.id,
            'date': self.tomorrow.isoformat(),
            'start_hour': 12,
            'duration': 3,
            'payment_method': 'subscription',
            'subscription_id': sub.id,
        })

        self.assertEqual(book_resp.status_code, 302)
        sub.refresh_from_db()
        self.assertEqual(sub.remaining_hours, 7)
        booking = Booking.objects.get(user=self.user, computer=self.eco_pc)
        self.assertEqual(booking.total_price, Decimal('0.00'))
        self.assertEqual(booking.subscription_id, sub.id)

    def test_subscription_from_another_zone_is_rejected(self):
        sub = UserSubscription.objects.create(
            user=self.user,
            plan=self.eco_plan,
            remaining_hours=10,
            expires_at=timezone.now() + timedelta(days=10),
        )
        self.client.force_login(self.user)

        response = self.client.post(reverse('club:booking_create'), data={
            'computer': self.vip_pc.id,
            'date': self.tomorrow.isoformat(),
            'start_hour': 15,
            'duration': 2,
            'payment_method': 'subscription',
            'subscription_id': sub.id,
        })

        self.assertEqual(response.status_code, 200)
        sub.refresh_from_db()
        self.assertEqual(sub.remaining_hours, 10)
        self.assertFalse(Booking.objects.filter(user=self.user, computer=self.vip_pc).exists())


class BookingEditCancelAndSecurityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner', email='owner@example.com', password='Password123!')
        self.stranger = User.objects.create_user(username='stranger', email='stranger@example.com', password='Password123!')

        self.zone = make_zone(name='Стандарт', day_price='10.00', night_price='8.00')
        self.pc1 = Computer.objects.create(zone=self.zone, name='ПК #1', is_active=True)
        self.pc2 = Computer.objects.create(zone=self.zone, name='ПК #2', is_active=True)
        self.tomorrow = timezone.localdate() + timedelta(days=1)

        self.owner.profile.balance = Decimal('81.00')
        self.owner.profile.total_hours = 2
        self.owner.profile.save(update_fields=['balance', 'total_hours'])

        self.booking = Booking.objects.create(
            user=self.owner,
            computer=self.pc1,
            date=self.tomorrow,
            start_hour=14,
            end_hour=16,
            total_price=Decimal('20.00'),
            cashback_earned=Decimal('1.00'),
            status='active',
        )

    def test_booking_edit_recalculates_cost_and_balance(self):
        self.client.force_login(self.owner)
        edit_url = reverse('club:booking_edit', kwargs={'pk': self.booking.pk})

        response = self.client.post(edit_url, data={
            'computer': self.pc2.id,
            'date': self.tomorrow.isoformat(),
            'start_hour': 15,
            'duration': 3,
        })
        self.assertEqual(response.status_code, 302)
        self.booking.refresh_from_db()
        self.owner.profile.refresh_from_db()

        self.assertEqual(self.booking.computer_id, self.pc2.id)
        self.assertEqual(self.booking.start_hour, 15)
        self.assertEqual(self.booking.end_hour, 18)
        self.assertEqual(self.booking.total_price, Decimal('30.00'))
        self.assertEqual(self.owner.profile.balance, Decimal('71.50'))
        self.assertEqual(self.owner.profile.total_hours, 3)

    def test_booking_cancel_refunds_wallet_and_frees_pc(self):
        self.client.force_login(self.owner)
        cancel_url = reverse_first(['club:cancel_booking', 'club:booking_cancel'], pk=self.booking.pk)
        response = self.client.post(cancel_url)
        self.assertEqual(response.status_code, 302)
        self.booking.refresh_from_db()
        self.owner.profile.refresh_from_db()

        self.assertEqual(self.booking.status, 'cancelled')
        self.assertEqual(self.owner.profile.balance, Decimal('100.00'))
        self.assertEqual(self.owner.profile.total_hours, 0)
        self.assertTrue(is_pc_available(self.pc1, self.tomorrow, 14, 16))

    def test_idor_protection_blocks_foreign_edit_and_cancel(self):
        self.client.force_login(self.stranger)
        edit_url = reverse('club:booking_edit', kwargs={'pk': self.booking.pk})
        cancel_url = reverse_first(['club:cancel_booking', 'club:booking_cancel'], pk=self.booking.pk)
        edit_get = self.client.get(edit_url)

        cancel_post = self.client.post(cancel_url)
        self.assertEqual(edit_get.status_code, 404)
        self.assertEqual(cancel_post.status_code, 404)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'active')

class CatalogSearchAndPaginationTests(TestCase):
    def setUp(self):
        for i in range(1, 7):
            make_zone(name=f'Зона #{i}', day_price='6.00', night_price='4.00', gpu='RTX 3070', games='Dota 2')
        make_zone(name='Ультра Стример', day_price='15.00', night_price='11.00', gpu='RTX 5090', games='Cyberpunk 2077')

        for i in range(1, 8):
            News.objects.create(
                title=f'Новость клуба #{i}' if i < 7 else 'Турнир CyberLeek CS2 Open',
                content='Подробности мероприятия в компьютерном клубе CyberLeek 24/7.',
            )

    def test_zone_list_pagination_and_search(self):
        url = reverse('club:zone_list')
        page1_resp = self.client.get(url)
        page2_resp = self.client.get(url, {'page': 2})
        search_resp = self.client.get(url, {'q': 'RTX 5090'})
        self.assertEqual(page1_resp.status_code, 200)
        self.assertEqual(len(page1_resp.context['page_obj']), 6)
        self.assertEqual(len(page2_resp.context['page_obj']), 1)

        self.assertEqual(search_resp.status_code, 200)
        self.assertEqual(len(search_resp.context['page_obj']), 1)
        self.assertEqual(search_resp.context['page_obj'][0].name, 'Ультра Стример')

    def test_news_list_pagination_and_search(self):
        url = reverse('club:news_list')
        page1_resp = self.client.get(url)
        page2_resp = self.client.get(url, {'page': 2})
        search_resp = self.client.get(url, {'q': 'CS2 Open'})

        self.assertEqual(page1_resp.status_code, 200)
        self.assertEqual(len(page1_resp.context['page_obj']), 6)
        self.assertEqual(len(page2_resp.context['page_obj']), 1)

        self.assertEqual(search_resp.status_code, 200)
        self.assertEqual(len(search_resp.context['page_obj']), 1)
        self.assertIn('CS2 Open', search_resp.context['page_obj'][0].title)
