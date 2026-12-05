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

        news_items = [
            {
                'title': 'Открытие стрим-кабинок на RTX 5090!',
                'content': (
                    'В CyberLeek 24/7 завершено оборудование двух индивидуальных звукоизолированных комнат '
                    'для стримеров и контент-мейкеров. В каждой кабинке установлены флагманские сборки на базе '
                    'процессоров Intel Core i9 (12-е пок.), 64 ГБ оперативной памяти DDR5 и видеокарт NVIDIA RTX 5090.\n\n'
                    'Главной особенностью рабочих мест стали киберспортивные мониторы диагональю 27" с частотой '
                    'обновления 360 Гц и OLED-матрицей, обеспечивающей мгновенный отклик и глубокий контраст. '
                    'Для качественных трансляций кабинки оснащены студийными микрофонами на пантографах, '
                    '4K веб-камерами, настраиваемым студийным светом и предустановленным OBS Studio.\n\n'
                    'Арендовать «Стрим-кабинку №1» или «Стрим-кабинку №2» можно круглосуточно: '
                    'дневной тариф (с 07:00 до 23:00) составляет 15,00 BYN/ч, а ночной (с 23:00 до 07:00) — 11,00 BYN/ч.'
                ),
            },
            {
                'title': 'Ночной тариф со скидкой по промокоду NIGHT15',
                'content': (
                    'Для любителей ночных рейтинговых матчей в CyberLeek 24/7 каждый день с 23:00 до 07:00 '
                    'действуют сниженные ночные цены во всех игровых залах, а с промокодом NIGHT15 '
                    'вы получаете дополнительную скидку 15% при онлайн-бронировании места.\n\n'
                    'Базовая стоимость часа по ночному тарифу:\n'
                    '— Зона «Эконом» (RTX 3070, 165 Гц): 3,50 BYN/ч вместо 5,00 BYN/ч;\n'
                    '— Зона «Стандарт» (RTX 4070, 240 Гц): 5,00 BYN/ч вместо 7,00 BYN/ч;\n'
                    '— Зона «Премиум» (RTX 5070, 280 Гц IPS): 7,50 BYN/ч вместо 10,00 BYN/ч;\n'
                    '— Зона «Стример» (RTX 5090, 360 Гц OLED): 11,00 BYN/ч вместо 15,00 BYN/ч.\n\n'
                    'Чтобы активировать дополнительную выгоду, просто введите код NIGHT15 в специальное поле '
                    'при оформлении брони на сайте — итоговая сумма пересчитается автоматически.'
                ),
            },
            {
                'title': 'Промокод CYBER20 — скидка 20% на онлайн-бронирование',
                'content': (
                    'Запускаем специальную акцию для всех зарегистрированных игроков нашего клуба: '
                    'в течение ближайших 30 дней вы можете использовать промокод CYBER20 при бронировании '
                    'любого свободного компьютера и получить скидку 20% на всю сессию.\n\n'
                    'Акция распространяется на все четыре зоны — от общего зала «Эконом» до командного буткемпа '
                    '«Премиум» и индивидуальных стрим-кабинок. Выбирайте удобное время, указывайте продолжительность '
                    'игры и применяйте промокод перед подтверждением заказа.\n\n'
                    'Обратите внимание, что скидка по промокоду рассчитывается от стоимости выбранного тарифа '
                    'и списывается с вашего внутреннего баланса в личном кабинете CyberLeek 24/7.'
                ),
            },
            {
                'title': 'Командные тренировки в буткемп-комнате зоны «Премиум»',
                'content': (
                    'Собираете состав для участия в онлайн-квалификациях или хотите сыграться пятёркой без постороннего шума? '
                    'В зоне «Премиум» доступна изолированная буткемп-комната на 5 рабочих мест («Буткемп №1»), '
                    'спроектированная специально для командных тренировок и турнирных матчей.\n\n'
                    'Каждый компьютер в буткемпе укомплектован процессором Intel Core i9 (12-е пок.), видеокартой '
                    'NVIDIA RTX 5070, 32 ГБ DDR5 и монитором 27" 280 Гц IPS. На столах размещена беспроводная '
                    'киберспортивная периферия топ-уровня, а в системе заранее установлены CS2, Dota 2, Valorant, '
                    'Faceit AC, TeamSpeak и Discord.\n\n'
                    'Звукоизоляция комнаты позволяет свободно координировать действия команды в голосовом чате '
                    'и разбирать тактики после раундов, не отвлекаясь на общий зал.'
                ),
            },
            {
                'title': 'Абонементы на 30 и 300 часов — играй выгоднее каждый день',
                'content': (
                    'Если вы регулярно проводите вечера в CyberLeek 24/7, выгоднее всего оформить пакетный абонемент '
                    'в разделе «Абонементы». Пакет часов закрепляется за вашим профилем и позволяет существенно '
                    'экономить по сравнению с разовой почасовой оплатой.\n\n'
                    'Доступные тарифные пакеты:\n'
                    '— «Месяц Эконом — 30 ч» за 110,00 BYN (срок действия 30 дней, ~3,67 BYN за час игры);\n'
                    '— «Месяц Стандарт — 30 ч» за 155,00 BYN (срок действия 30 дней, ~5,17 BYN за час игры);\n'
                    '— «Год Стример — 300 ч» за 3200,00 BYN (срок действия 365 дней для регулярных стримов).\n\n'
                    'Остаток предоплаченных часов и срок действия активного абонемента всегда отображаются '
                    'в вашем личном кабинете, а при бронировании места в соответствующей зоне часы спишутся автоматически.'
                ),
            },
        ]

        for item in news_items:
            News.objects.update_or_create(
                title=item['title'],
                defaults={'content': item['content']},
            )

        self.stdout.write(self.style.SUCCESS(
            f'База заполнена: зон — {Zone.objects.count()}, компьютеров — {Computer.objects.count()}, новостей — {News.objects.count()}'
        ))
