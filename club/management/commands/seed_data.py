from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from club.models import Computer, News, Profile, PromoCode, SubscriptionPlan, Zone


class Command(BaseCommand):
    help = 'Заполняет базу данных начальными зонами, ПК, абонементами, промокодами и новостями'

    def handle(self, *args, **options):
        for user in User.objects.all():
            Profile.objects.get_or_create(user=user)

        econom, _ = Zone.objects.get_or_create(
            name='Эконом',
            defaults={
                'price_per_hour': 5.00,
                'night_price_per_hour': 3.50,
                'cpu': 'Intel Core i5 (10-е пок.)',
                'gpu': 'NVIDIA RTX 3070',
                'ram': '16 ГБ DDR5',
                'monitor': '24" 165 Гц',
                'peripherals': 'Механическая клавиатура, мышь Logitech G102, гарнитура HyperX',
                'installed_games': 'CS2, Dota 2, Valorant, Apex Legends, PUBG, GTA V',
                'description': 'Общий зал с оптимальным железом для комфортных игр с друзьями.',
            },
        )

        standard, _ = Zone.objects.get_or_create(
            name='Стандарт',
            defaults={
                'price_per_hour': 7.00,
                'night_price_per_hour': 5.00,
                'cpu': 'Intel Core i7 (12-е пок.)',
                'gpu': 'NVIDIA RTX 4070',
                'ram': '32 ГБ DDR5',
                'monitor': '27" 240 Гц',
                'peripherals': 'Мышь Logitech G Pro, механическая клавиатура, кресло DXRacer',
                'installed_games': 'CS2, Dota 2, Valorant, Cyberpunk 2077, Warzone, Fortnite, Rust',
                'description': 'Основной игровой зал с мониторами 240 Гц и киберспортивной периферией.',
            },
        )

        premium, _ = Zone.objects.get_or_create(
            name='Премиум',
            defaults={
                'price_per_hour': 10.00,
                'night_price_per_hour': 7.50,
                'cpu': 'Intel Core i9 (12-е пок.)',
                'gpu': 'NVIDIA RTX 5070',
                'ram': '32 ГБ DDR5',
                'monitor': '27" 280 Гц IPS',
                'peripherals': 'Беспроводная периферия топ-уровня, звукоизоляция комнаты',
                'installed_games': 'CS2, Dota 2, Valorant, Faceit AC, TeamSpeak, Discord, Steam',
                'description': 'Буткемп-комнаты по 5 ПК для командных тренировок и турниров.',
            },
        )

        streamer, _ = Zone.objects.get_or_create(
            name='Стример',
            defaults={
                'price_per_hour': 15.00,
                'night_price_per_hour': 11.00,
                'cpu': 'Intel Core i9 (12-е пок.)',
                'gpu': 'NVIDIA RTX 5090',
                'ram': '64 ГБ DDR5',
                'monitor': '27" 360 Гц OLED',
                'peripherals': 'Студийный микрофон на пантографе, 4K веб-камера, студийный свет',
                'installed_games': 'OBS Studio, CS2, Dota 2, Valorant, Cyberpunk 2077, Apex Legends',
                'description': 'Индивидуальные звукоизолированные комнаты по 1 ПК для стриминга.',
            },
        )

        for i in range(1, 7):
            Computer.objects.get_or_create(zone=econom, name=f'ПК №{i}')
        for i in range(7, 13):
            Computer.objects.get_or_create(zone=standard, name=f'ПК №{i}')
        for i in range(1, 6):
            Computer.objects.get_or_create(zone=premium, name=f'ПК №{i}', room_name='Буткемп №1')

        Computer.objects.get_or_create(zone=streamer, name='ПК №1', room_name='Стрим-кабинка №1')
        Computer.objects.get_or_create(zone=streamer, name='ПК №2', room_name='Стрим-кабинка №2')

        SubscriptionPlan.objects.get_or_create(
            zone=econom,
            name='Месяц Эконом — 30 ч',
            defaults={'price': 110.00, 'hours': 30, 'duration_days': 30},
        )
        SubscriptionPlan.objects.get_or_create(
            zone=standard,
            name='Месяц Стандарт — 30 ч',
            defaults={'price': 155.00, 'hours': 30, 'duration_days': 30},
        )
        SubscriptionPlan.objects.get_or_create(
            zone=streamer,
            name='Год Стример — 300 ч',
            defaults={'price': 3200.00, 'hours': 300, 'duration_days': 365},
        )

        PromoCode.objects.get_or_create(
            code='NIGHT15',
            defaults={'discount_percent': 15, 'valid_until': date.today() + timedelta(days=60)},
        )
        PromoCode.objects.get_or_create(
            code='CYBER20',
            defaults={'discount_percent': 20, 'valid_until': date.today() + timedelta(days=30)},
        )

        News.objects.get_or_create(
            title='Открытие стрим-кабинок на RTX 5090!',
            defaults={'content': 'Установили видеокарты RTX 5090 и OLED-мониторы 360 Гц в индивидуальных комнатах.'},
        )
        News.objects.get_or_create(
            title='Ночной тариф со скидкой по промокоду NIGHT15',
            defaults={'content': 'Играй с 23:00 до 07:00 выгоднее — применяй промокод NIGHT15 при бронировании места.'},
        )

        self.stdout.write(self.style.SUCCESS(
            f'База заполнена: зон — {Zone.objects.count()}, компьютеров — {Computer.objects.count()}'
        ))
