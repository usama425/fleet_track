import frappe
from frappe import _
from frappe.utils import cint, flt


def get_settings():
	return frappe.get_cached_doc("Fleet Settings")


def setting(fieldname, default=None):
	value = get_settings().get(fieldname)
	return default if value in (None, "") else value


def setting_int(fieldname, default=0) -> int:
	return cint(setting(fieldname, default))


def setting_float(fieldname, default=0.0) -> float:
	return flt(setting(fieldname, default))


def distance_unit() -> str:
	return setting("distance_unit", "km")


def fuel_unit() -> str:
	return setting("fuel_unit", "Litre")


def require_setting(fieldname: str, label: str):
	value = get_settings().get(fieldname)
	if not value:
		frappe.throw(
			_("Set {0} in {1} first.").format(
				frappe.bold(_(label)), '<a href="/desk/fleet-settings">' + _("Fleet Settings") + "</a>"
			),
			title=_("Missing Setting"),
		)
	return value
