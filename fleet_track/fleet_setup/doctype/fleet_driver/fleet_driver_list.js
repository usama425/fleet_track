frappe.listview_settings["Fleet Driver"] = {
	add_fields: ["status", "license_status"],
	get_indicator(doc) {
		if (doc.status === "Active" && doc.license_status === "Expired") {
			return [__("Licence Expired"), "red", "license_status,=,Expired"];
		}
		if (doc.status === "Active" && doc.license_status === "Expiring Soon") {
			return [__("Licence Expiring"), "orange", "license_status,=,Expiring Soon"];
		}
		return fleet_track.indicator(doc.status);
	},
};
