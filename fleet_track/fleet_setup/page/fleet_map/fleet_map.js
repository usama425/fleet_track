// Fleet Map: live vehicle positions (pushed in realtime from the driver app) and trip routes.
frappe.pages["fleet-map"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Fleet Map"), single_column: true });
	wrapper.fleet_map = new fleet_track.FleetMap(page);
};

frappe.pages["fleet-map"].on_page_show = function (wrapper) {
	const map = wrapper.fleet_map;
	if (!map) return;
	const options = frappe.route_options || {};
	frappe.route_options = null;
	Promise.all([map.refresh(), map.ready]).then(() => {
		if (options.trip) map.show_trip(options.trip);
		else if (options.vehicle) map.focus_vehicle(options.vehicle);
	});
	map.subscribe();
};

frappe.pages["fleet-map"].on_page_hide = function (wrapper) {
	wrapper.fleet_map && wrapper.fleet_map.unsubscribe();
};

frappe.provide("fleet_track");

(function () {
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const STALE_MINUTES = 30;
	const ICONS = { "On Trip": "🚚", Available: "🅿", "In Maintenance": "🔧", "Out of Service": "⛔" };

	fleet_track.FleetMap = class FleetMap {
		constructor(page) {
			this.page = page;
			this.markers = {};
			this.vehicles = [];
			this.route_layer = null;
			this.setup_filters();
			this.make_layout();
			this.page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
			this.page.add_inner_button(__("Trips in Progress"), () =>
				frappe.set_route("List", "Fleet Trip", { status: "In Progress" })
			);
			this.timer = setInterval(() => !document.hidden && this.is_visible() && this.refresh(), 60 * 1000);
		}

		is_visible() {
			return frappe.get_route_str() === "fleet-map";
		}

		setup_filters() {
			this.status = this.page.add_field({
				fieldname: "status",
				label: __("Status"),
				fieldtype: "Select",
				options: ["", "Available", "On Trip", "In Maintenance", "Out of Service"].join("\n"),
				change: () => this.refresh(),
			});
			this.vehicle_type = this.page.add_field({
				fieldname: "vehicle_type",
				label: __("Vehicle Type"),
				fieldtype: "Link",
				options: "Vehicle Type",
				change: () => this.refresh(),
			});
		}

		make_layout() {
			this.$layout = $(`
				<div class="fleet-map-layout">
					<div class="fleet-map-sidebar">
						<div class="fleet-map-counts"></div>
						<div class="fleet-map-list"></div>
					</div>
					<div class="fleet-map-canvas"><div class="fleet-map-leaflet"></div></div>
				</div>`).appendTo(this.page.main);
			this.$counts = this.$layout.find(".fleet-map-counts");
			this.$list = this.$layout.find(".fleet-map-list");
			this.$list.on("click", ".fleet-map-vehicle", (e) => this.focus_vehicle($(e.currentTarget).attr("data-name")));
			this.$list.on("click", ".fleet-map-open", (e) => {
				e.stopPropagation();
				frappe.set_route("Form", "Fleet Vehicle", $(e.currentTarget).attr("data-name"));
			});
			// the canvas needs its size before Leaflet measures it
			this.ready = new Promise((resolve) => setTimeout(resolve, 50))
				.then(() => fleet_track.load_leaflet())
				.then(() => this.make_map());
		}

		make_map() {
			const $canvas = this.$layout.find(".fleet-map-leaflet");
			if (typeof L === "undefined") {
				$canvas.replaceWith(
					`<div class="fleet-map-fallback">${__("The map library is not available. Vehicle positions are listed on the left.")}</div>`
				);
				return;
			}
			$canvas.css({ width: "100%", height: "100%" });
			const defaults = (frappe.utils.map_defaults || {});
			if (defaults.image_path) L.Icon.Default.imagePath = defaults.image_path;
			this.map = L.map($canvas.get(0)).setView(defaults.center || [20, 0], defaults.zoom || 3);
			const tile = (defaults.tiles && defaults.tiles.default_tile) || {
				url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
				options: { attribution: "&copy; OpenStreetMap contributors" },
			};
			L.tileLayer(tile.url, tile.options).addTo(this.map);
			this.render_markers(true);
		}

		refresh() {
			return frappe
				.xcall("fleet_track.api.get_fleet_map_data", {
					status: this.status.get_value() || null,
					vehicle_type: this.vehicle_type.get_value() || null,
				})
				.then((data) => {
					this.vehicles = data.vehicles || [];
					this.render_counts(data.counts || {});
					this.render_list();
					this.render_markers(!this._fitted);
				});
		}

		render_counts(counts) {
			const order = ["On Trip", "Available", "In Maintenance", "Out of Service"];
			this.$counts.html(
				order
					.filter((s) => counts[s])
					.map((s) => fleet_track.status_badge(s).replace("</span>", ` ${counts[s]}</span>`))
					.join("") || `<span class="text-muted">${__("No vehicles")}</span>`
			);
		}

		render_list() {
			if (!this.vehicles.length) {
				this.$list.html(`<div class="fleet-map-empty">${__("No vehicles match the filters.")}</div>`);
				return;
			}
			const unit = fleet_track.distance_unit();
			this.$list.html(
				this.vehicles
					.map((v) => {
						const seen = v.last_location_on ? frappe.datetime.prettyDate(v.last_location_on) : __("No GPS yet");
						const trip = v.trip
							? `<div class="meta">→ ${esc(v.trip.destination)} ${v.trip.is_delayed ? `<span class="text-danger">${__("late")}</span>` : ""}</div>`
							: "";
						return `<div class="fleet-map-vehicle ${this.active === v.name ? "active" : ""}" data-name="${esc(v.name)}">
							<div class="title"><span>${esc(v.name)}</span>${fleet_track.status_badge(v.status)}</div>
							<div class="meta">${esc(v.vehicle_name || "")}${v.driver_name ? " · " + esc(v.driver_name) : ""}</div>
							${trip}
							<div class="meta">📍 ${esc(seen)} · ${format_number(v.current_odometer || 0, null, 0)} ${unit}
								<a class="fleet-map-open pull-right" data-name="${esc(v.name)}">${__("Open")}</a></div>
						</div>`;
					})
					.join("")
			);
		}

		marker_icon(v) {
			const color = fleet_track.STATUS_COLORS[v.status] || "gray";
			const stale = v.last_location_on && moment().diff(moment(v.last_location_on), "minutes") > STALE_MINUTES;
			return L.divIcon({
				className: "",
				html: `<div class="ft-marker ${color}" style="${stale ? "opacity:.55" : ""}">${ICONS[v.status] || "🚗"}</div>`,
				iconSize: [30, 30],
				iconAnchor: [15, 15],
			});
		}

		popup(v) {
			const trip = v.trip
				? `<br>${__("Trip")}: <a href="/desk/fleet-trip/${encodeURIComponent(v.trip.name)}">${esc(v.trip.name)}</a> → ${esc(v.trip.destination)}`
				: "";
			const speed = v.last_speed ? `<br>${__("Speed")}: ${format_number(v.last_speed, null, 0)} km/h` : "";
			return `<b><a href="/desk/fleet-vehicle/${encodeURIComponent(v.name)}">${esc(v.name)}</a></b> ${esc(v.vehicle_name || "")}
				<br>${fleet_track.status_badge(v.status)} ${esc(v.driver_name || "")}${trip}${speed}
				<br><span class="text-muted">${v.last_location_on ? esc(frappe.datetime.prettyDate(v.last_location_on)) : ""}</span>`;
		}

		render_markers(fit) {
			if (!this.map) return;
			const seen = new Set();
			const bounds = [];
			this.vehicles.forEach((v) => {
				if (!v.last_latitude || !v.last_longitude) return;
				const pos = [v.last_latitude, v.last_longitude];
				seen.add(v.name);
				bounds.push(pos);
				if (this.markers[v.name]) {
					this.markers[v.name].setLatLng(pos).setIcon(this.marker_icon(v)).setPopupContent(this.popup(v));
				} else {
					this.markers[v.name] = L.marker(pos, { icon: this.marker_icon(v) }).bindPopup(this.popup(v)).addTo(this.map);
				}
			});
			Object.keys(this.markers).forEach((name) => {
				if (!seen.has(name)) {
					this.map.removeLayer(this.markers[name]);
					delete this.markers[name];
				}
			});
			if (fit && bounds.length) {
				this.map.fitBounds(bounds, { padding: [40, 40], maxZoom: 14 });
				this._fitted = true;
			}
		}

		focus_vehicle(name) {
			this.active = name;
			this.$list.find(".fleet-map-vehicle").removeClass("active");
			this.$list.find(`.fleet-map-vehicle[data-name="${CSS.escape(name)}"]`).addClass("active");
			const marker = this.markers[name];
			if (marker && this.map) {
				this.map.setView(marker.getLatLng(), 15);
				marker.openPopup();
			} else {
				frappe.show_alert({ message: __("{0} has not reported a location yet.", [name]), indicator: "orange" });
			}
		}

		show_trip(trip) {
			frappe.xcall("fleet_track.fleet_operations.doctype.fleet_trip.fleet_trip.get_trip_route", { trip }).then((route) => {
				if (!this.map) return;
				if (this.route_layer) this.map.removeLayer(this.route_layer);
				const layers = [];
				const points = (route.points || []).map((p) => [p.latitude, p.longitude]);
				if (points.length) {
					layers.push(L.polyline(points, { color: "#2563eb", weight: 4, opacity: 0.8 }));
					layers.push(L.circleMarker(points[0], { radius: 7, color: "#16a34a", fillOpacity: 1 }).bindTooltip(__("Start")));
					layers.push(L.circleMarker(points[points.length - 1], { radius: 7, color: "#dc2626", fillOpacity: 1 }).bindTooltip(__("Latest")));
				}
				(route.stops || []).forEach((s, i) => {
					const color = { Completed: "#16a34a", Failed: "#dc2626", Skipped: "#6b7280" }[s.status] || "#ea580c";
					layers.push(
						L.circleMarker([s.lat, s.lng], { radius: 9, color, weight: 3, fillColor: "#fff", fillOpacity: 1 })
							.bindTooltip(`${i + 1}. ${esc(s.name)} (${esc(__(s.status))})`, { permanent: false })
					);
				});
				if (!layers.length) {
					frappe.msgprint(__("No GPS points or stop coordinates recorded for trip {0} yet.", [trip]));
					return;
				}
				this.route_layer = L.featureGroup(layers).addTo(this.map);
				this.map.fitBounds(this.route_layer.getBounds(), { padding: [40, 40] });
				this.page.set_title(__("Fleet Map · {0}", [trip]));
			});
		}

		subscribe() {
			if (this._subscribed) return;
			this._subscribed = true;
			fleet_track.realtime_doctype("subscribe", "Fleet Vehicle");
			this._handler = (data) => this.on_update(data);
			frappe.realtime.on("fleet_vehicle_update", this._handler);
		}

		unsubscribe() {
			if (!this._subscribed) return;
			this._subscribed = false;
			frappe.realtime.off("fleet_vehicle_update", this._handler);
			fleet_track.realtime_doctype("unsubscribe", "Fleet Vehicle");
		}

		on_update(data) {
			const v = this.vehicles.find((x) => x.name === data.name);
			if (!v) return;
			Object.assign(v, data);
			this.render_markers(false);
			this.render_list();
		}
	};
})();
