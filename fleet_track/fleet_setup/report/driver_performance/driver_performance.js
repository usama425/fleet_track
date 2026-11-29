// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Driver Performance"] = {
	filters: [
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -3), reqd: 1 },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "driver", label: __("Driver"), fieldtype: "Link", options: "Fleet Driver" },
		{ fieldname: "include_idle", label: __("Include Drivers Without Trips"), fieldtype: "Check" },
		{ fieldname: "include_inactive", label: __("Include Inactive Drivers"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		const scale = (v, good, ok) => (v >= good ? "green" : v >= ok ? "orange" : "red");
		if (column.fieldname === "period_score") {
			value = `<span style="color: var(--${scale(data.period_score, 90, 75)}-600); font-weight: 600">${value}</span>`;
		}
		if (column.fieldname === "on_time" && data.trips) {
			value = `<span style="color: var(--${scale(data.on_time, 90, 75)}-600)">${value}</span>`;
		}
		return value;
	},
};
