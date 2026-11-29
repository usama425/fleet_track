from frappe import _


def get_data():
	return {"fieldname": "incident", "transactions": [{"label": _("Repairs"), "items": ["Service Record"]}]}
