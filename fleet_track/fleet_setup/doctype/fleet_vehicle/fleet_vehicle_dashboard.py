from frappe import _


def get_data():
	return {
		"fieldname": "vehicle",
		"transactions": [
			{"label": _("Operations"), "items": ["Fleet Trip", "Fuel Log", "Trip Expense"]},
			{"label": _("Maintenance"), "items": ["Maintenance Plan", "Service Record", "Tyre"]},
			{"label": _("Compliance"), "items": ["Vehicle Document", "Fleet Incident"]},
		],
	}
