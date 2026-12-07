from django.contrib import admin
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


class DeviceModelAdminTests(TestCase):
	def test_defaults_string_representation_and_admin_registration(self):
		device = Device.objects.create(
			device_id='RTR-TEST-01',
			device_name='Test Router',
			device_type=Device.DeviceType.ROUTER,
			ip_address='10.1.0.1',
			location='Chennai',
		)

		self.assertEqual(device.status, Device.Status.ONLINE)
		self.assertEqual(str(device), 'RTR-TEST-01 - Test Router')
		self.assertIn(Device, admin.site._registry)
		self.assertIsInstance(admin.site._registry[Device], DeviceAdmin)

	def test_device_id_must_be_unique(self):
		fields = {
			'device_name': 'Router',
			'device_type': Device.DeviceType.ROUTER,
			'ip_address': '10.1.0.2',
			'location': 'Chennai',
		}
		Device.objects.create(device_id='RTR-UNIQUE', **fields)
		with self.assertRaises(IntegrityError):
			Device.objects.create(device_id='RTR-UNIQUE', **fields)


class DashboardInventoryTests(TestCase):
	def setUp(self):
		Device.objects.create(device_id='RTR-01', device_name='Chennai Edge', device_type=Device.DeviceType.ROUTER, ip_address='10.10.0.1', status=Device.Status.ONLINE, location='Chennai')
		Device.objects.create(device_id='SWT-01', device_name='Bengaluru Core', device_type=Device.DeviceType.SWITCH, ip_address='10.20.0.1', status=Device.Status.OFFLINE, location='Bengaluru')

	def test_dashboard_uses_database_totals(self):
		response = self.client.get(reverse('dashboard'))
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['total_devices'], 2)
		self.assertEqual(response.context['online_devices'], 1)
		self.assertEqual(response.context['offline_devices'], 1)
		self.assertEqual(response.context['location_count'], 2)
		self.assertContains(response, reverse('admin:devices_device_add'))

	def test_inventory_and_search_fields(self):
		response = self.client.get(reverse('devices:list'))
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['result_count'], 2)
		for query in ('Chennai Edge', 'RTR-01', '10.10.0.1', 'Chennai'):
			with self.subTest(query=query):
				filtered = self.client.get(reverse('devices:list'), {'q': query})
				self.assertEqual(filtered.context['result_count'], 1)
				self.assertContains(filtered, 'RTR-01')

	def test_status_and_type_filters_can_be_combined(self):
		response = self.client.get(
			reverse('devices:list'),
			{'status': Device.Status.OFFLINE, 'device_type': Device.DeviceType.SWITCH},
		)
		self.assertEqual(response.context['result_count'], 1)
		self.assertContains(response, 'SWT-01')
		self.assertNotContains(response, 'RTR-01')

	def test_empty_inventory_has_an_empty_state(self):
		Device.objects.all().delete()
		response = self.client.get(reverse('devices:list'))
		self.assertEqual(response.context['result_count'], 0)
		self.assertContains(response, 'No devices yet')


class SeedDevicesCommandTests(TestCase):
	def test_seed_counts_filters_idempotency_and_existing_record_preservation(self):
		existing = Device.objects.create(
			device_id='RTR-01',
			device_name='Learner-edited router',
			device_type=Device.DeviceType.ROUTER,
			ip_address='10.99.0.1',
			status=Device.Status.OFFLINE,
			location='Learner site',
		)
		output = self._run_seed()
		self.assertIn('Created: 14', output)
		self.assertIn('Existing: 1', output)
		self.assertEqual(Device.objects.count(), 15)
		self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 10)
		self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 5)
		self.assertEqual(Device.objects.values('location').distinct().count(), 6)
		self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.ROUTER).count(), 5)
		self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.SWITCH).count(), 5)
		self.assertEqual(Device.objects.filter(device_type=Device.DeviceType.SERVER).count(), 5)
		self.assertEqual(Device.objects.filter(location='Chennai').count(), 2)
		self.assertEqual(Device.objects.filter(device_name__icontains='server').count(), 6)

		existing.refresh_from_db()
		self.assertEqual(existing.device_name, 'Learner-edited router')
		self.assertEqual(existing.ip_address, '10.99.0.1')
		self.assertEqual(existing.location, 'Learner site')

		second_output = self._run_seed()
		self.assertIn('Created: 0', second_output)
		self.assertIn('Existing: 15', second_output)
		self.assertEqual(Device.objects.count(), 15)

	def _run_seed(self):
		from io import StringIO

		from django.core.management import call_command

		output = StringIO()
		call_command('seed_devices', stdout=output)
		return output.getvalue()
