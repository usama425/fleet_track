frappe.listview_settings["Vehicle Document"] = {
	add_fields: ["status", "days_to_expiry"],
	get_indicator(doc) {
		return fleet_track.indicator(doc.status);
	},
};
