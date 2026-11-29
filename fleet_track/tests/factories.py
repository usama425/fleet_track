"""Test data builders (plain Frappe, no ERPNext needed)."""

import frappe
from frappe.utils import add_days, add_to_date, now_datetime, nowdate


def make_vehicle(plate="TEST-001", odometer=10000, vehicle_type="Van", **kw):
	if frappe.db.exists("Fleet Vehicle", plate):
		return frappe.get_doc("Fleet Vehicle", plate)
	return frappe.get_doc(
		{
			"doctype": "Fleet Vehicle",
			"license_plate": plate,
			"vehicle_type": vehicle_type,
			"make": "Toyota",
			"model": "Hiace",
			"fuel_type": "Diesel",
			"tank_capacity": 70,
			"target_efficiency": 11,
			"initial_odometer": odometer,
			**kw,
		}
	).insert()


def make_driver(name="Test Driver", mobile="03001234567", **kw):
	existing = frappe.db.get_value("Fleet Driver", {"full_name": name})
	if existing:
		return frappe.get_doc("Fleet Driver", existing)
	return frappe.get_doc(
		{
			"doctype": "Fleet Driver",
			"full_name": name,
			"mobile_no": mobile,
			"license_number": f"LIC-{frappe.generate_hash(length=6)}",
			"license_expiry": add_days(nowdate(), 400),
			**kw,
		}
	).insert()


def make_valid_documents(vehicle):
	for doc_type in frappe.get_all("Vehicle Document Type", filters={"is_mandatory": 1}, pluck="name"):
		if not frappe.db.exists("Vehicle Document", {"vehicle": vehicle, "document_type": doc_type}):
			frappe.get_doc(
				{
					"doctype": "Vehicle Document",
					"vehicle": vehicle,
					"document_type": doc_type,
					"document_number": f"{doc_type[:3].upper()}-{vehicle}",
					"issue_date": add_days(nowdate(), -30),
					"expiry_date": add_days(nowdate(), 335),
				}
			).insert()


def make_trip(vehicle, driver, start_in_hours=1, hours=4, stops=1, **kw):
	start = add_to_date(now_datetime(), hours=start_in_hours)
	return frappe.get_doc(
		{
			"doctype": "Fleet Trip",
			"vehicle": vehicle,
			"driver": driver,
			"origin": "Warehouse",
			"destination": "City Centre",
			"planned_start": start,
			"planned_end": add_to_date(start, hours=hours),
			"stops": [
				{"stop_name": f"Customer {i + 1}", "contact_phone": "0300000000"} for i in range(stops)
			],
			**kw,
		}
	).insert()
