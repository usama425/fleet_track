// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Fuel Efficiency"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -3), reqd: 1 },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Fleet Vehicle" },
		{ fieldname: "vehicle_type", label: __("Vehicle Type"), fieldtype: "Link", options: "Vehicle Type" },
		{ fieldname: "driver", label: __("Driver"), fieldtype: "Link", options: "Fleet Driver" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "variance" && data.target && data.efficiency) {
			const color = data.variance >= -5 ? "green" : data.variance >= -20 ? "orange" : "red";
			value = `<span style="color: var(--${color}-600); font-weight: 600">${value}</span>`;
		}
		if (column.fieldname === "flagged" && data.flagged) {
			value = `<span style="color: var(--red-600); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};
