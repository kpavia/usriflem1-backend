
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from m1.models import (
    Bolt,
    BulletGuide,
    Cartouche,
    Firearm,
    Follower,
    Hammer,
    OpRod,
    Receiver,
    Safety,
    Srs,
    SRSVolume,
    Trigger,
    TriggerGuard,
    TriggerHousing,
    Video,
)
from m1.tasks import (
    get_bolt,
    get_bullet_guide,
    get_cartouche,
    get_followers,
    get_hammers,
    get_op_rod,
    get_safeties,
    get_trigger_guards,
    get_trigger_housing,
    get_triggers,
    rifle_data,
)

class GetOpRodTests(TestCase):

    def setUp(self):
        OpRod.objects.create(
            maker='SA', drawing_number='D1', starting_serial=100, ending_serial=200
        )
        OpRod.objects.create(
            maker='SA', drawing_number='D2', starting_serial=201, ending_serial=300
        )
        OpRod.objects.create(
            maker='SA', drawing_number='NO-RANGE', starting_serial=None, ending_serial=None
        )
        OpRod.objects.create(
            maker='W', drawing_number='W1', starting_serial=100, ending_serial=200
        )

    def test_serial_within_range_matches(self):
        result = get_op_rod(150, 'SA')
        self.assertEqual([r['drawing_number'] for r in result], ['D1'])

    def test_bounds_are_inclusive(self):
        self.assertEqual(get_op_rod(100, 'SA')[0]['drawing_number'], 'D1')
        self.assertEqual(get_op_rod(200, 'SA')[0]['drawing_number'], 'D1')

    def test_no_match_returns_empty_list(self):
        self.assertEqual(get_op_rod(9999, 'SA'), [])

    def test_rows_without_a_serial_range_are_excluded(self):
        result = get_op_rod(150, 'SA')
        self.assertNotIn('NO-RANGE', [r['drawing_number'] for r in result])

    def test_other_maker_is_excluded(self):
        result = get_op_rod(150, 'SA')
        self.assertNotIn('W1', [r['drawing_number'] for r in result])


class GetBoltTests(TestCase):

    def setUp(self):
        Bolt.objects.create(maker='SA', drawing_number='D1', starting_serial=100, ending_serial=200)
        Bolt.objects.create(maker='W', drawing_number='W1', starting_serial=100, ending_serial=200)

    def test_serial_within_range_matches(self):
        result = get_bolt(150, 'SA')
        self.assertEqual(result, [{'drawing_number': 'D1', 'sn_range': '100 - 200'}])

    def test_bounds_are_inclusive(self):
        self.assertEqual(get_bolt(100, 'SA')[0]['drawing_number'], 'D1')
        self.assertEqual(get_bolt(200, 'SA')[0]['drawing_number'], 'D1')

    def test_no_match_returns_empty_list(self):
        self.assertEqual(get_bolt(9999, 'SA'), [])

    def test_no_bolts_for_maker_returns_empty_list(self):
        self.assertEqual(get_bolt(150, 'IHC'), [])

    def test_rows_without_a_serial_range_are_skipped(self):
        # A Bolt saved without a range (allowed by the model) must not crash
        # the lookup for every serial of that maker; it's simply excluded.
        Bolt.objects.create(maker='SA', drawing_number='NO-RANGE')
        Bolt.objects.create(maker='SA', drawing_number='HALF-RANGE', starting_serial=100)
        self.assertEqual([r['drawing_number'] for r in get_bolt(150, 'SA')], ['D1'])


class GetBulletGuideTests(TestCase):

    def setUp(self):
        BulletGuide.objects.create(
            maker='SA', drawing_number='D1', starting_serial=100, ending_serial=200, notes='early type'
        )
        BulletGuide.objects.create(maker='W', drawing_number='W1', starting_serial=100, ending_serial=200)

    def test_serial_within_range_matches(self):
        result = get_bullet_guide(150, 'SA')
        self.assertEqual(
            result, [{'drawing_number': 'D1', 'sn_range': '100 - 200', 'notes': 'early type'}]
        )

    def test_no_match_returns_empty_list(self):
        self.assertEqual(get_bullet_guide(9999, 'SA'), [])

    def test_rows_without_a_serial_range_are_skipped(self):
        BulletGuide.objects.create(maker='SA', drawing_number='NO-RANGE')
        BulletGuide.objects.create(maker='SA', drawing_number='HALF-RANGE', ending_serial=200)
        self.assertEqual([r['drawing_number'] for r in get_bullet_guide(150, 'SA')], ['D1'])


class GetCartoucheTests(TestCase):

    def setUp(self):
        Cartouche.objects.create(
            maker='SA', cartouche='Flat Bolt', starting_serial=100, ending_serial=200, notes='p-proof'
        )

    def test_serial_within_range_returns_cartouche_and_notes(self):
        result = get_cartouche(150, 'SA')
        self.assertEqual(result, {'cartouche': 'Flat Bolt', 'notes': 'p-proof'})

    def test_no_match_returns_empty_dict(self):
        self.assertEqual(get_cartouche(9999, 'SA'), {})

    def test_other_maker_returns_empty_dict(self):
        self.assertEqual(get_cartouche(150, 'W'), {})


class GetFollowersTests(TestCase):

    def setUp(self):
        Follower.objects.create(
            maker='SA', drawing_number='F1', starting_serial=100, ending_serial=200, notes='steel'
        )

    def test_match_is_keyed_as_revision_number(self):
        # get_followers exposes the model's drawing_number field under the
        # key 'revision_number', unlike every other lookup in tasks.py which
        # uses 'drawing_number'. Documented here so a refactor doesn't
        # silently change the rifle_data output shape.
        result = get_followers(150, 'SA')
        self.assertEqual(result, [{'revision_number': 'F1', 'notes': 'steel'}])

    def test_no_match_returns_empty_list(self):
        self.assertEqual(get_followers(9999, 'SA'), [])


class RangeFilteredLookupTests(TestCase):
    """Covers get_trigger_housing, get_trigger_guards, get_triggers,
    get_safeties, and get_hammers - all four filter at the DB level and
    return [{'drawing_number', 'notes'}, ...]."""

    LOOKUPS = [
        (get_trigger_housing, TriggerHousing),
        (get_trigger_guards, TriggerGuard),
        (get_triggers, Trigger),
        (get_safeties, Safety),
        (get_hammers, Hammer),
    ]

    def test_match_bounds_no_match_and_other_maker(self):
        for lookup_fn, model in self.LOOKUPS:
            with self.subTest(model=model.__name__):
                model.objects.create(
                    maker='SA', drawing_number='D1', starting_serial=100,
                    ending_serial=200, notes='fits here'
                )
                model.objects.create(
                    maker='W', drawing_number='W1', starting_serial=100, ending_serial=200
                )

                result = lookup_fn(150, 'SA')
                self.assertEqual(result, [{'drawing_number': 'D1', 'notes': 'fits here'}])

                self.assertEqual([r['drawing_number'] for r in lookup_fn(100, 'SA')], ['D1'])
                self.assertEqual([r['drawing_number'] for r in lookup_fn(200, 'SA')], ['D1'])

                self.assertEqual(lookup_fn(9999, 'SA'), [])
                self.assertEqual([r['drawing_number'] for r in lookup_fn(150, 'W')], ['W1'])

                model.objects.all().delete()


class RifleDataTests(TestCase):

    def setUp(self):
        Receiver.objects.create(
            maker='SA', month='June', year=1944, starting_serial=1000, ending_serial=2000
        )
        OpRod.objects.create(maker='SA', drawing_number='D-OPROD', starting_serial=1000, ending_serial=2000)
        Bolt.objects.create(maker='SA', drawing_number='D-BOLT', starting_serial=1000, ending_serial=2000)

    def test_matching_serial_returns_full_rifle_dict(self):
        rifle = rifle_data({'serial_number': '1500', 'maker': 'SA'})
        self.assertEqual(rifle['month'], 'June')
        self.assertEqual(rifle['year'], 1944)
        self.assertEqual(rifle['sn'], 1500)
        self.assertEqual(rifle['maker'], 'SA')
        self.assertEqual([r['drawing_number'] for r in rifle['op_rods']], ['D-OPROD'])
        self.assertEqual([r['drawing_number'] for r in rifle['bolts']], ['D-BOLT'])

    def test_serial_outside_any_receiver_range_returns_empty_dict(self):
        self.assertEqual(rifle_data({'serial_number': '999999', 'maker': 'SA'}), {})

    def test_wrong_maker_for_serial_returns_empty_dict(self):
        self.assertEqual(rifle_data({'serial_number': '1500', 'maker': 'W'}), {})


class VideoModelTests(TestCase):

    def test_category_and_order_must_be_unique_together(self):
        Video.objects.create(link='a', title='A', category=Video.MILITARY, order=1)
        with self.assertRaises(IntegrityError):
            Video.objects.create(link='b', title='B', category=Video.MILITARY, order=1)


class VideoListAPITests(TestCase):

    def setUp(self):
        Video.objects.create(link='m2', title='Military 2', category=Video.MILITARY, order=2)
        Video.objects.create(link='m1', title='Military 1', category=Video.MILITARY, order=1)
        Video.objects.create(link='p', title='Production', category=Video.PRODUCTION_HISTORY, order=1)
        Video.objects.create(link='mt', title='Maintenance', category=Video.MAINTENANCE, order=1)

    def test_returns_all_videos(self):
        response = self.client.get(reverse('v1-videos'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 4)

    def test_orders_military_then_maintenance_then_production(self):
        response = self.client.get(reverse('v1-videos'))
        categories = [v['category'] for v in response.json()]
        self.assertEqual(
            categories,
            [Video.MILITARY, Video.MILITARY, Video.MAINTENANCE, Video.PRODUCTION_HISTORY],
        )

    def test_orders_by_order_within_category(self):
        response = self.client.get(reverse('v1-videos'))
        military_titles = [v['title'] for v in response.json() if v['category'] == Video.MILITARY]
        self.assertEqual(military_titles, ['Military 1', 'Military 2'])

    def test_serializer_exposes_expected_fields_only(self):
        response = self.client.get(reverse('v1-videos'))
        self.assertEqual(
            set(response.json()[0].keys()),
            {'link', 'title', 'category', 'category_display', 'order'},
        )

    def test_field_values_round_trip_exactly(self):
        response = self.client.get(reverse('v1-videos'))
        military_one = next(v for v in response.json() if v['title'] == 'Military 1')
        self.assertEqual(
            military_one,
            {
                'link': 'm1',
                'title': 'Military 1',
                'category': Video.MILITARY,
                'category_display': 'Military Videos',
                'order': 1,
            },
        )

    def test_returns_empty_list_when_no_videos_exist(self):
        Video.objects.all().delete()
        response = self.client.get(reverse('v1-videos'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_post_is_not_allowed(self):
        response = self.client.post(
            reverse('v1-videos'),
            {'link': 'x', 'title': 'New', 'category': Video.MILITARY, 'order': 3},
        )
        self.assertEqual(response.status_code, 405)

    def test_resolves_at_documented_path(self):
        # Guards against the /api/ prefix (core/urls.py) or the v1/videos/
        # path (m1/urls.py) drifting without the URL name being updated.
        response = self.client.get('/api/v1/videos/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 4)


class SerialNumberLookupAPITests(TestCase):
    """GET /api/v1/serial-number/lookup/ — the React frontend's serial-number page."""

    url = reverse('v1-serial-lookup')

    def setUp(self):
        Receiver.objects.create(
            maker='SA', month='June', year=1944, starting_serial=1000, ending_serial=2000
        )
        Receiver.objects.create(
            maker='W', month='May', year=1943, starting_serial=1000, ending_serial=2000
        )
        OpRod.objects.create(
            maker='SA', drawing_number='D-OPROD', starting_serial=1000, ending_serial=2000, notes='op notes'
        )
        Bolt.objects.create(maker='SA', drawing_number='D-BOLT', starting_serial=1000, ending_serial=2000)
        Cartouche.objects.create(maker='SA', cartouche='SA/GHS', starting_serial=1000, ending_serial=2000)

    def get(self, **params):
        return self.client.get(self.url, params)

    def test_resolves_at_documented_path(self):
        self.assertEqual(self.url, '/api/v1/serial-number/lookup/')

    def test_match_returns_full_rifle_dict(self):
        response = self.get(serial_number='1500', maker='SA')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        # These keys are the contract with the frontend.
        self.assertEqual(
            set(body),
            {
                'month', 'year', 'sn', 'maker', 'op_rods', 'bolts', 'bullet_guides', 'stock',
                'trigger_housings', 'trigger_guards', 'triggers', 'safeties', 'hammers',
                'followers',
            },
        )
        self.assertEqual(
            (body['month'], body['year'], body['sn'], body['maker']), ('June', 1944, 1500, 'SA')
        )
        self.assertEqual(
            body['op_rods'],
            [{'drawing_number': 'D-OPROD', 'sn_range': '1000 - 2000', 'notes': 'op notes'}],
        )
        self.assertEqual(body['bolts'], [{'drawing_number': 'D-BOLT', 'sn_range': '1000 - 2000'}])
        self.assertEqual(body['stock'], {'cartouche': 'SA/GHS', 'notes': None})
        self.assertEqual(body['bullet_guides'], [])

    def test_maker_is_case_insensitive(self):
        response = self.get(serial_number='1500', maker='sa')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['maker'], 'SA')

    def test_maker_selects_the_receiver(self):
        response = self.get(serial_number='1500', maker='W')
        self.assertEqual((response.json()['month'], response.json()['year']), ('May', 1943))

    def test_no_matching_receiver_returns_200_with_empty_object(self):
        # Current contract: "not found" is a 200 with {}, not a 404. The
        # frontend relies on this; change both together.
        response = self.get(serial_number='999999', maker='SA')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {})

    def test_highest_allowed_serial_passes_validation(self):
        self.assertEqual(self.get(serial_number='6100500', maker='SA').status_code, 200)

    def test_invalid_serial_numbers_are_rejected(self):
        for serial in ['abc', '12a4', '-5', '1.5', '6100501', '9999999', '12345678', '']:
            with self.subTest(serial=serial):
                response = self.get(serial_number=serial, maker='SA')
                self.assertEqual(response.status_code, 400)
                self.assertIn('serial_number', response.json())

    def test_makers_without_receiver_data_are_rejected(self):
        # Only Receiver makers (SA, W) are valid, even though some part models
        # also have IHC/HR rows.
        for maker in ['IHC', 'HR', 'XX', '']:
            with self.subTest(maker=maker):
                response = self.get(serial_number='1500', maker=maker)
                self.assertEqual(response.status_code, 400)
                self.assertIn('maker', response.json())

    def test_missing_params_are_rejected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {'serial_number', 'maker'})

    def test_post_is_not_allowed(self):
        response = self.client.post(self.url, {'serial_number': '1500', 'maker': 'SA'})
        self.assertEqual(response.status_code, 405)


class SrsLookupAPITests(TestCase):
    """GET /api/v1/srs/lookup/ — the React frontend's SRS lookup page."""

    url = reverse('v1-srs-lookup')

    def setUp(self):
        garand = Firearm.objects.create(name='M1 Garand')
        vol1 = SRSVolume.objects.create(source='Volume 1')
        vol2 = SRSVolume.objects.create(source='Volume 2')
        Srs.objects.create(
            serial_number=14, firearm=garand, model='T1924', date='112648',
            usage='SA Exhibit - Exp. Weapons', srs_volume=vol1,
        )
        Srs.objects.create(serial_number=500, firearm=garand, date='021936', usage='First', srs_volume=vol1)
        Srs.objects.create(serial_number=500, firearm=garand, date='031940', usage='Second', srs_volume=vol2)
        Srs.objects.create(serial_number=700, firearm=None, date='010142', usage='Orphan', srs_volume=None)

    def get(self, **params):
        return self.client.get(self.url, params)

    def test_resolves_at_documented_path(self):
        self.assertEqual(self.url, '/api/v1/srs/lookup/')

    def test_match_returns_records_with_expected_shape(self):
        response = self.get(serial_number='14')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                'serial_number': 14,
                'records': [{
                    'serial_number': 14,
                    'firearm': 'M1 Garand',
                    'model': 'T1924',
                    'date': '112648',
                    'usage': 'SA Exhibit - Exp. Weapons',
                    'source': 'Volume 1',
                }],
                'count': 1,
            },
        )

    def test_multiple_records_for_one_serial_are_all_returned(self):
        body = self.get(serial_number='500').json()
        self.assertEqual(body['count'], 2)
        self.assertEqual(sorted(r['usage'] for r in body['records']), ['First', 'Second'])
        self.assertEqual(sorted(r['source'] for r in body['records']), ['Volume 1', 'Volume 2'])

    def test_null_firearm_and_volume_serialize_as_null(self):
        record = self.get(serial_number='700').json()['records'][0]
        self.assertIsNone(record['firearm'])
        self.assertIsNone(record['source'])
        self.assertIsNone(record['model'])

    def test_no_record_returns_200_with_empty_list(self):
        response = self.get(serial_number='999')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'serial_number': 999, 'records': [], 'count': 0})

    def test_serial_bounds(self):
        self.assertEqual(self.get(serial_number='0').status_code, 200)
        self.assertEqual(self.get(serial_number='6100499').status_code, 200)

    def test_invalid_serial_numbers_are_rejected(self):
        for serial in ['abc', '-1', '1.5', '6100500', '']:
            with self.subTest(serial=serial):
                response = self.get(serial_number=serial)
                self.assertEqual(response.status_code, 400)
                self.assertIn('serial_number', response.json())

    def test_missing_serial_is_rejected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)
        self.assertIn('serial_number', response.json())

    def test_post_is_not_allowed(self):
        self.assertEqual(self.client.post(self.url, {'serial_number': '14'}).status_code, 405)
