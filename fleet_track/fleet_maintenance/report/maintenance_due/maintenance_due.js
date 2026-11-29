// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Maintenance Due"] = {
	filters: [
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: ["Due Soon or Overdue", "Overdue", "Due Soon", "OK", "All"],
			default: "Due Soon or Overdue",
		},
		{ fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Fleet Vehicle" },
		{ fieldname: "vehicle_type", label: __("Vehicle Type"), fieldtype: "Link", options: "Vehicle Type" },
		{ fieldname: "service_type", label: __("Service"), fieldtype: "Link", options: "Service Type" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "status") return fleet_track.status_badge(data.status);
		if (["distance_left", "days_left"].includes(column.fieldname) && data[column.fieldname] !== null && data[column.fieldname] < 0) {
			value = `<span style="color: var(--red-600); font-weight: 600">${value}</span>`;
		}
		return value;
	},
	onload(report) {
		report.page.add_inner_button(__("Book Services for Selected Vehicle"), () => {
			const vehicle = report.get_filter_value("vehicle");
			if (!vehicle) {
				frappe.msgprint(__("Filter the report by a vehicle first."));
				return;
			}
			const services = (report.data || []).filter((r) => r.vehicle === vehicle && r.status !== "OK").map((r) => r.service_type);
			fleet_track.new_service_record({ vehicle, service_types: services });
		});
	},
};
