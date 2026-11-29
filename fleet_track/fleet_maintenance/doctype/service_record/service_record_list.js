frappe.listview_settings["Service Record"] = {
	add_fields: ["status", "docstatus"],
	has_indicator_for_draft: true,
	get_indicator(doc) {
		return fleet_track.indicator(doc.status);
	},
};
