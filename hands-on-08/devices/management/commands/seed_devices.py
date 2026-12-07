from django.core.management.base import BaseCommand

from devices.models import Device


DEVICES = [
    ('RTR-01', 'Chennai Edge Router', 'Router', '10.10.0.1', 'Online', 'Chennai'),
    ('RTR-02', 'Bengaluru Border Router', 'Router', '10.20.0.1', 'Online', 'Bengaluru'),
    ('RTR-03', 'Hyderabad Core Router', 'Router', '10.30.0.1', 'Online', 'Hyderabad'),
    ('RTR-04', 'Coimbatore Branch Router', 'Router', '10.40.0.1', 'Online', 'Coimbatore'),
    ('RTR-05', 'Mumbai Gateway Router', 'Router', '10.50.0.1', 'Offline', 'Mumbai'),
    ('SWT-01', 'Chennai Distribution Switch', 'Switch', '10.10.1.2', 'Online', 'Chennai'),
    ('SWT-02', 'Bengaluru Access Switch', 'Switch', '10.20.1.2', 'Online', 'Bengaluru'),
    ('SWT-03', 'Hyderabad Server Switch', 'Switch', '10.30.1.2', 'Online', 'Hyderabad'),
    ('SWT-04', 'Coimbatore Access Switch', 'Switch', '10.40.1.2', 'Offline', 'Coimbatore'),
    ('SWT-05', 'Mumbai Core Switch', 'Switch', '10.50.1.2', 'Online', 'Mumbai'),
    ('SRV-01', 'Chennai Monitoring Server', 'Server', '10.10.2.10', 'Online', 'Chennai'),
    ('SRV-02', 'Bengaluru Metrics Server', 'Server', '10.20.2.10', 'Online', 'Bengaluru'),
    ('SRV-03', 'Hyderabad Archive Server', 'Server', '10.30.2.10', 'Offline', 'Hyderabad'),
    ('SRV-04', 'Coimbatore Application Server', 'Server', '10.40.2.10', 'Online', 'Coimbatore'),
    ('SRV-05', 'Mumbai Backup Server', 'Server', '10.50.2.10', 'Offline', 'Mumbai'),
]


class Command(BaseCommand):
    help = 'Create the 15 NetPulse practice devices without changing existing records.'

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0
        for device_id, name, device_type, ip_address, status, location in DEVICES:
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name,
                    'device_type': device_type,
                    'ip_address': ip_address,
                    'status': status,
                    'location': location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(f'Created: {created_count}')
        self.stdout.write(f'Existing: {existing_count}')
        self.stdout.write(f'Current total: {Device.objects.count()}')