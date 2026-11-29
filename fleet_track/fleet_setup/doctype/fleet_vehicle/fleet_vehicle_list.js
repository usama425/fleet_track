frappe.listview_settings["Fleet Vehicle"] = {
	add_fields: ["status", "vehicle_type", "current_odometer"],
	get_indicator(doc) {
		return fleet_track.indicator(doc.status);
	},
	onload(listview) {
		listview.page.add_inner_button(__("Fleet Map"), () => frappe.set_route("fleet-map"));
	},
};
