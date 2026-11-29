// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Trip Summary"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -1), reqd: 1 },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Fleet Vehicle" },
		{ fieldname: "driver", label: __("Driver"), fieldtype: "Link", options: "Fleet Driver" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: ["", "Planned", "Dispatched", "In Progress", "Completed", "Cancelled"] },
		{ fieldname: "trip_type", label: __("Trip Type"), fieldtype: "Select", options: ["", "Delivery", "Pickup", "Passenger", "Service Call", "Transfer", "Other"] },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "status") return fleet_track.status_badge(data.status);
		if (column.fieldname === "on_time" && data.on_time) {
			const color = data.is_delayed ? "red" : "green";
			value = `<span style="color: var(--${color}-600); font-weight: 600">${value}</span>`;
		}
		if (column.fieldname === "profit" && data.profit < 0) value = `<span style="color: var(--red-600)">${value}</span>`;
		return value;
	},
};
