from frappe import _


def get_data():
	return {
		"fieldname": "document_type",
		"transactions": [{"label": _("Documents"), "items": ["Vehicle Document"]}],
	}
