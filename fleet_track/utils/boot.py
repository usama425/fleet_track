import frappe


def boot_session(bootinfo):
	"""Units used by FleetTrack forms and the Fleet Map."""
	if frappe.session.user == "Guest":
		return
	settings = frappe.get_cached_doc("Fleet Settings")
	bootinfo.fleet_track = {
		"distance_unit": settings.distance_unit or "km",
		"fuel_unit": settings.fuel_unit or "Litre",
	}
