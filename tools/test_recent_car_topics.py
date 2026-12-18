import unittest

try:
    from tools import recent_car_topics as topics
except ModuleNotFoundError:
    import recent_car_topics as topics


class ModelKeysTest(unittest.TestCase):
    def assert_same_model(self, *titles):
        common = set.intersection(*(topics.keys(title) for title in titles))
        self.assertTrue(common, [topics.keys(title) for title in titles])

    def test_alphanumeric_models(self):
        self.assert_same_model('Mercedes-AMG GLC 53 登場', 'Mercedes-AMG GLC53 發表', 'Mercedes-AMG GLC-53 發表')
        self.assert_same_model('Volkswagen ID. 4 登場', 'Volkswagen ID.4 發表')
        self.assert_same_model('BMW M 3 登場', 'BMW M3 發表')
        self.assert_same_model('Mercedes-Benz C 53 登場', 'Mercedes-Benz C53 發表')
        self.assert_same_model('Toyota 900 L 登場', 'Toyota 900L 發表')

    def test_chinese_prefix_and_middle(self):
        self.assert_same_model('全新Mercedes-AMG GLC 53 登場', '純電 Mercedes-AMG GLC53 發表', '介紹新款 Mercedes-AMG GLC53 車型')

    def test_unknown_latin_lead(self):
        self.assertIn('microverdi', topics.keys('Microverdi：全新設計'))

    def test_distinct_models_do_not_match(self):
        titles = ['Mercedes-AMG GLC 登場', 'Mercedes-AMG GLC 53 登場',
                  'Mercedes-AMG GLC 300 登場', 'Mercedes-AMG C53 登場']
        for i, first in enumerate(titles):
            for second in titles[i + 1:]:
                with self.subTest(first=first, second=second):
                    self.assertFalse(topics.keys(first) & topics.keys(second))

    def test_brand_aliases_and_versions(self):
        for titles in [
            ('Lynk & Co 900L 12/12 上市', '領克900L 登場', 'Lynk 900L 亮相'),
            ('一汽大眾 ID. Aura L5 上市', '一汽-大眾 ID. AURA L5 12/17 上市', 'Volkswagen ID. Aura L5 登場'),
            ('智己 IM LS9 2.0 改款', '新款智己LS9 內裝', 'IM Motors LS9 登場'),
            ('極氪 001 登場', 'Zeekr 001 登場'),
            ('蔚來 ET5 登場', 'NIO ET5 登場'),
            ('寶馬 X5 登場', 'BMW X5 登場'),
            ('斯柯達 Kodiaq 登場', 'Škoda Kodiaq 登場'),
            ('東風日產 NX7 登場', 'Nissan NX7 登場'),
        ]:
            with self.subTest(titles=titles): self.assert_same_model(*titles)

    def test_unrelated_models_and_titles(self):
        for a, b in [('智己 LS9 2.0 登場', 'IM LS7 登場'),
                     ('一汽大眾 ID. Aura L5 上市', 'VW ID. Aura L6 上市'),
                     ('Toyota Corolla Deck：皮卡', 'Toyota Corolla Cross EV 登場'),
                     ('Mitsubishi Pajero Sport 登場', 'Mitsubishi Pajero 上市'),
                     ('小米 SU7 登場', '小米 SU9 登場')]:
            with self.subTest(a=a, b=b): self.assertFalse(topics.keys(a) & topics.keys(b))

    def test_existing_brands(self):
        self.assert_same_model('新款 Toyota Vios 上市', 'Toyota Vios 發表')
        self.assert_same_model('全新 Mitsubishi Pajero 登場', 'Mitsubishi Pajero 發表')


if __name__ == '__main__':
    unittest.main()
