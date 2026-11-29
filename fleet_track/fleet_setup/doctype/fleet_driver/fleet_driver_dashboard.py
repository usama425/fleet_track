from frappe import _


def get_data():
	return {
		"fieldname": "driver",
		"transactions": [
			{"label": _("Trips"), "items": ["Fleet Trip", "Delivery Proof"]},
			{"label": _("Costs"), "items": ["Fuel Log", "Trip Expense"]},
			{"label": _("Safety"), "items": ["Fleet Incident"]},
		],
	}
