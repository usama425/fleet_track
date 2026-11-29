// Shared state, hash routing and GPS tracking for the driver app.
import { reactive } from "vue";
import { get, post } from "./api";

export const state = reactive({
	ready: false,
	error: null,
	context: null,
	route: { name: "home", params: {} },
	toast: null,
	busy: false,
	gps: { status: "off", lastSent: null, error: null },
});

// ------------------------------------------------------------------ routing
const ROUTES = [
	["trip", /^\/trip\/([^/]+)$/, ["tripId"]],
	["delivery", /^\/trip\/([^/]+)\/stop\/([^/]+)$/, ["tripId", "stopId"]],
	["expense", /^\/trip\/([^/]+)\/expense$/, ["tripId"]],
	["fuel", /^\/fuel(?:\/([^/]+))?$/, ["tripId"]],
	["incident", /^\/incident(?:\/([^/]+))?$/, ["tripId"]],
	["history", /^\/history$/, []],
	["profile", /^\/profile$/, []],
];

function parseHash() {
	const path = decodeURIComponent((window.location.hash || "#/").slice(1)) || "/";
	for (const [name, pattern, keys] of ROUTES) {
		const match = path.match(pattern);
		if (match) {
			const params = {};
			keys.forEach((key, i) => (params[key] = match[i + 1] || null));
			return { name, params };
		}
	}
	return { name: "home", params: {} };
}

export function navigate(path) {
	window.location.hash = path;
}

export function back(fallback = "/") {
	if (window.history.length > 1) window.history.back();
	else navigate(fallback);
}

window.addEventListener("hashchange", () => {
	state.route = parseHash();
	window.scrollTo(0, 0);
});

// ------------------------------------------------------------------ helpers
let toastTimer = null;
export function toast(message, kind = "info") {
	state.toast = { message, kind };
	clearTimeout(toastTimer);
	toastTimer = setTimeout(() => (state.toast = null), kind === "error" ? 6000 : 3000);
}

export async function run(fn, successMessage) {
	if (state.busy) return null;
	state.busy = true;
	try {
		const result = await fn();
		if (successMessage) toast(successMessage, "success");
		return result;
	} catch (e) {
		toast(e.message || String(e), "error");
		return null;
	} finally {
		state.busy = false;
	}
}

export function setting(key, fallback = null) {
	return (state.context && state.context.settings && state.context.settings[key]) || fallback;
}

export function formatDateTime(value) {
	if (!value) return "";
	const d = new Date(String(value).replace(" ", "T"));
	if (isNaN(d)) return value;
	return d.toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function formatNumber(value, digits = 0) {
	const n = Number(value || 0);
	return n.toLocaleString([], { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

export function formatMoney(value) {
	const currency = setting("currency");
	try {
		if (currency) return Number(value || 0).toLocaleString([], { style: "currency", currency });
	} catch (e) {
		/* unknown currency code */
	}
	return formatNumber(value, 2);
}

// ------------------------------------------------------------------ location
export function currentPosition(timeout = 8000) {
	return new Promise((resolve) => {
		if (!navigator.geolocation) return resolve(null);
		navigator.geolocation.getCurrentPosition(
			(pos) => resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }),
			() => resolve(null),
			{ enableHighAccuracy: true, timeout, maximumAge: 30000 }
		);
	});
}

let watchId = null;
let lastPing = 0;

export function startTracking() {
	if (watchId !== null || !navigator.geolocation) {
		if (!navigator.geolocation) state.gps.status = "unsupported";
		return;
	}
	state.gps.status = "starting";
	watchId = navigator.geolocation.watchPosition(
		async (pos) => {
			state.gps.status = "on";
			const interval = (setting("location_ping_seconds", 60) || 60) * 1000;
			if (Date.now() - lastPing < interval) return;
			lastPing = Date.now();
			try {
				const speed = pos.coords.speed != null ? pos.coords.speed * 3.6 : null; // m/s -> km/h
				await post("post_location", {
					latitude: pos.coords.latitude,
					longitude: pos.coords.longitude,
					speed,
					accuracy: pos.coords.accuracy,
				});
				state.gps.lastSent = new Date();
				state.gps.error = null;
			} catch (e) {
				state.gps.error = e.message;
			}
		},
		(err) => {
			state.gps.status = "denied";
			state.gps.error = err.message;
		},
		{ enableHighAccuracy: true, maximumAge: 15000, timeout: 30000 }
	);
}

export function stopTracking() {
	if (watchId !== null && navigator.geolocation) navigator.geolocation.clearWatch(watchId);
	watchId = null;
	state.gps.status = "off";
}

// ------------------------------------------------------------------ boot
export async function loadContext() {
	try {
		state.context = await get("get_driver_context");
		state.error = null;
		if (state.context.active_trip) startTracking();
		else stopTracking();
	} catch (e) {
		state.error = e.message || String(e);
	} finally {
		state.ready = true;
	}
}

export function init() {
	state.route = parseHash();
	return loadContext();
}
