// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Vehicle Cost Analysis"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -6), reqd: 1 },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Fleet Vehicle" },
		{ fieldname: "vehicle_type", label: __("Vehicle Type"), fieldtype: "Link", options: "Vehicle Type" },
		{ fieldname: "show_idle", label: __("Include Vehicles Without Activity"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "profit" && data.profit < 0) value = `<span style="color: var(--red-600)">${value}</span>`;
		return value;
	},
};
