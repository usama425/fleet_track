from frappe import _


def get_data():
	return {
		"fieldname": "trip",
		"transactions": [
			{"label": _("Delivery"), "items": ["Delivery Proof"]},
			{"label": _("Costs"), "items": ["Fuel Log", "Trip Expense"]},
			{"label": _("Safety"), "items": ["Fleet Incident"]},
		],
	}
