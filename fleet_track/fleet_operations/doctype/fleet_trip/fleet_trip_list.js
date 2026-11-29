frappe.listview_settings["Fleet Trip"] = {
	add_fields: ["status", "is_delayed", "planned_start", "vehicle"],
	get_indicator(doc) {
		if (doc.is_delayed && ["Dispatched", "In Progress"].includes(doc.status)) {
			return [__("Delayed"), "red", "is_delayed,=,1"];
		}
		return fleet_track.indicator(doc.status);
	},
	onload(listview) {
		listview.page.add_inner_button(__("Fleet Map"), () => frappe.set_route("fleet-map"));
	},
};
