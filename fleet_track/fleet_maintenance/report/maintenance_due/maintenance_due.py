# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, flt, nowdate

from fleet_track.utils.settings import distance_unit

STATUS_ORDER = {"Overdue": 0, "Due Soon": 1, "OK": 2}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = get_data(filters)
	return get_columns(), rows, None, get_chart(rows), get_summary(rows)


def get_columns():
	d = distance_unit()
	return [
		{
			"fieldname": "vehicle",
			"label": _("Vehicle"),
			"fieldtype": "Link",
			"options": "Fleet Vehicle",
			"width": 120,
		},
		{"fieldname": "vehicle_name", "label": _("Name"), "fieldtype": "Data", "width": 130},
		{
			"fieldname": "service_type",
			"label": _("Service"),
			"fieldtype": "Link",
			"options": "Service Type",
			"width": 170,
		},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 95},
		{
			"fieldname": "current_odometer",
			"label": _("Odometer"),
			"fieldtype": "Float",
			"precision": 0,
			"width": 100,
		},
		{
			"fieldname": "next_due_odometer",
			"label": _("Due At ({0})").format(d),
			"fieldtype": "Float",
			"precision": 0,
			"width": 110,
		},
		{
			"fieldname": "distance_left",
			"label": _("{0} Left").format(d),
			"fieldtype": "Float",
			"precision": 0,
			"width": 90,
		},
		{"fieldname": "next_due_date", "label": _("Due Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 85},
		{"fieldname": "last_service_date", "label": _("Last Done"), "fieldtype": "Date", "width": 100},
		{
			"fieldname": "last_service_record",
			"label": _("Last Record"),
			"fieldtype": "Link",
			"options": "Service Record",
			"width": 140,
		},
		{
			"fieldname": "plan",
			"label": _("Plan"),
			"fieldtype": "Link",
			"options": "Maintenance Plan",
			"width": 130,
		},
	]


def get_data(filters):
	conditions = ["mp.is_active = 1", "v.status != 'Retired'"]
	values = {}
	if filters.vehicle:
		conditions.append("mp.vehicle = %(vehicle)s")
		values["vehicle"] = filters.vehicle
	if filters.vehicle_type:
		conditions.append("v.vehicle_type = %(vehicle_type)s")
		values["vehicle_type"] = filters.vehicle_type
	if filters.service_type:
		conditions.append("mpi.service_type = %(service_type)s")
		values["service_type"] = filters.service_type
	status = filters.status or "Due Soon or Overdue"
	if status == "Due Soon or Overdue":
		conditions.append("mpi.status in ('Due Soon', 'Overdue')")
	elif status != "All":
		conditions.append("mpi.status = %(status)s")
		values["status"] = status

	rows = frappe.db.sql(
		f"""
		select mp.name as plan, mp.vehicle, v.vehicle_name, v.current_odometer, mpi.service_type, mpi.status,
			mpi.next_due_odometer, mpi.next_due_date, mpi.last_service_date, mpi.last_service_record
		from `tabMaintenance Plan` mp
		join `tabMaintenance Plan Item` mpi on mpi.parent = mp.name and mpi.parenttype = 'Maintenance Plan'
		join `tabFleet Vehicle` v on v.name = mp.vehicle
		where {" and ".join(conditions)}
		""",
		values,
		as_dict=True,
	)
	today = nowdate()
	for row in rows:
		row.distance_left = (
			flt(row.next_due_odometer) - flt(row.current_odometer) if row.next_due_odometer else None
		)
		row.days_left = date_diff(row.next_due_date, today) if row.next_due_date else None
	rows.sort(
		key=lambda r: (
			STATUS_ORDER.get(r.status, 3),
			r.distance_left if r.distance_left is not None else 10**9,
		)
	)
	return rows


def get_chart(rows):
	counts = {}
	for row in rows:
		counts[row.service_type] = counts.get(row.service_type, 0) + 1
	if not counts:
		return None
	labels = sorted(counts, key=counts.get, reverse=True)[:12]
	return {
		"data": {
			"labels": labels,
			"datasets": [{"name": _("Vehicles"), "values": [counts[label] for label in labels]}],
		},
		"type": "bar",
		"colors": ["#ea580c"],
	}


def get_summary(rows):
	overdue = sum(1 for r in rows if r.status == "Overdue")
	soon = sum(1 for r in rows if r.status == "Due Soon")
	return [
		{"label": _("Overdue Services"), "value": overdue, "datatype": "Int", "indicator": "Red"},
		{"label": _("Due Soon"), "value": soon, "datatype": "Int", "indicator": "Orange"},
		{
			"label": _("Vehicles Affected"),
			"value": len({r.vehicle for r in rows if r.status != "OK"}),
			"datatype": "Int",
			"indicator": "Blue",
		},
	]
