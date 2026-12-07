from django.db.models import Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
	devices = Device.objects.all()
	context = {
		'total_devices': devices.count(),
		'online_devices': devices.filter(status=Device.Status.ONLINE).count(),
		'offline_devices': devices.filter(status=Device.Status.OFFLINE).count(),
		'location_count': devices.values('location').distinct().count(),
		'recent_devices': devices.order_by('-created_at')[:5],
	}
	return render(request, 'devices/dashboard.html', context)


def device_list(request):
	devices = Device.objects.all()
	search = request.GET.get('q', '').strip()
	device_type = request.GET.get('device_type', '')
	status = request.GET.get('status', '')

	if search:
		devices = devices.filter(
			Q(device_name__icontains=search)
			| Q(device_id__icontains=search)
			| Q(ip_address__icontains=search)
			| Q(location__icontains=search)
		)
	if device_type in Device.DeviceType.values:
		devices = devices.filter(device_type=device_type)
	else:
		device_type = ''
	if status in Device.Status.values:
		devices = devices.filter(status=status)
	else:
		status = ''

	context = {
		'devices': devices,
		'search': search,
		'selected_type': device_type,
		'selected_status': status,
		'device_types': Device.DeviceType.choices,
		'statuses': Device.Status.choices,
		'result_count': devices.count(),
	}
	return render(request, 'devices/device_list.html', context)
