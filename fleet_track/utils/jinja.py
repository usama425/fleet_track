import frappe
from frappe.utils import flt


def get_fleet_settings():
	return frappe.get_cached_doc("Fleet Settings")


def format_distance(value, precision=0):
	unit = frappe.get_cached_doc("Fleet Settings").distance_unit or "km"
	return f"{flt(value, precision):,.{int(precision)}f} {unit}"
