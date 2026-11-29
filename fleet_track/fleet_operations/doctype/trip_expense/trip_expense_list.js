frappe.listview_settings["Trip Expense"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		return fleet_track.indicator(doc.status);
	},
};
