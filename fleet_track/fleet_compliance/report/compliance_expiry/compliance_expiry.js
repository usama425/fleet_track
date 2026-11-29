// Copyright (c) 2026, Usama Abdullah and contributors
// For license information, please see license.txt

frappe.query_reports["Compliance Expiry"] = {
	filters: [
		{ fieldname: "within_days", label: __("Expiring Within (Days)"), fieldtype: "Int", default: 60 },
		{ fieldname: "category", label: __("Category"), fieldtype: "Select", options: ["", "Vehicle Documents", "Driver Licences"] },
		{ fieldname: "vehicle", label: __("Vehicle"), fieldtype: "Link", options: "Fleet Vehicle" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "status") {
			if (data.status === __("Missing")) return `<span class="indicator-pill purple">${__("Missing")}</span>`;
			return fleet_track.status_badge(data.status);
		}
		if (column.fieldname === "days_left" && data.days_left !== null && data.days_left < 0) {
			value = `<span style="color: var(--red-600); font-weight: 600">${value}</span>`;
		}
		return value;
	},
};
