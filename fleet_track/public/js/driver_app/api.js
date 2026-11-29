// Thin wrapper around Frappe's REST API for the driver app.

const METHOD_PREFIX = "/api/method/fleet_track.api.";

function csrfToken() {
	return (window.frappe && window.frappe.csrf_token) || "";
}

function serverMessage(data) {
	try {
		if (data._server_messages) {
			const messages = JSON.parse(data._server_messages).map((m) => {
				try {
					return JSON.parse(m).message;
				} catch (e) {
					return m;
				}
			});
			return messages.join("\n");
		}
	} catch (e) {
		/* fall through */
	}
	if (data.exception) return String(data.exception).split(":").slice(1).join(":").trim();
	return null;
}

function stripHtml(text) {
	const div = document.createElement("div");
	div.innerHTML = text || "";
	return div.textContent || div.innerText || "";
}

async function handle(response) {
	let data = {};
	try {
		data = await response.json();
	} catch (e) {
		/* non-JSON error page */
	}
	if (response.status === 403 && !data._server_messages) {
		window.location.href = "/login?redirect-to=/driver";
		throw new Error("Session expired");
	}
	if (!response.ok) {
		throw new Error(stripHtml(serverMessage(data)) || `Request failed (${response.status})`);
	}
	return data.message;
}

// Frappe 16 accepts only POST here, so a plain link would not log anyone out.
export async function logout() {
	await fetch("/api/method/logout", {
		method: "POST",
		headers: { Accept: "application/json", "X-Frappe-CSRF-Token": csrfToken() },
		credentials: "same-origin",
	});
	window.location.href = "/login?redirect-to=/driver";
}

export async function get(method, args = {}) {
	const params = new URLSearchParams();
	Object.entries(args).forEach(([k, v]) => v !== undefined && v !== null && params.append(k, v));
	const response = await fetch(`${METHOD_PREFIX}${method}?${params.toString()}`, {
		headers: { Accept: "application/json", "X-Frappe-CSRF-Token": csrfToken() },
		credentials: "same-origin",
	});
	return handle(response);
}

export async function post(method, args = {}) {
	const body = {};
	Object.entries(args).forEach(([k, v]) => {
		if (v !== undefined && v !== null && v !== "") body[k] = typeof v === "boolean" ? (v ? 1 : 0) : v;
	});
	const response = await fetch(`${METHOD_PREFIX}${method}`, {
		method: "POST",
		headers: {
			Accept: "application/json",
			"Content-Type": "application/json",
			"X-Frappe-CSRF-Token": csrfToken(),
		},
		credentials: "same-origin",
		body: JSON.stringify(body),
	});
	return handle(response);
}

// Downscale camera photos before upload: phones produce 4-12 MB images.
function shrinkImage(file, maxSize = 1600, quality = 0.8) {
	return new Promise((resolve) => {
		if (!file.type.startsWith("image/") || file.type === "image/gif") return resolve(file);
		const img = new Image();
		const url = URL.createObjectURL(file);
		img.onload = () => {
			const scale = Math.min(1, maxSize / Math.max(img.width, img.height));
			if (scale === 1 && file.size < 1024 * 1024) {
				URL.revokeObjectURL(url);
				return resolve(file);
			}
			const canvas = document.createElement("canvas");
			canvas.width = Math.round(img.width * scale);
			canvas.height = Math.round(img.height * scale);
			canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
			canvas.toBlob(
				(blob) => {
					URL.revokeObjectURL(url);
					resolve(blob ? new File([blob], file.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" }) : file);
				},
				"image/jpeg",
				quality
			);
		};
		img.onerror = () => {
			URL.revokeObjectURL(url);
			resolve(file);
		};
		img.src = url;
	});
}

export async function upload(file) {
	const ready = await shrinkImage(file);
	const form = new FormData();
	form.append("file", ready, ready.name);
	form.append("is_private", "1");
	form.append("folder", "Home");
	const response = await fetch("/api/method/upload_file", {
		method: "POST",
		headers: { Accept: "application/json", "X-Frappe-CSRF-Token": csrfToken() },
		credentials: "same-origin",
		body: form,
	});
	const message = await handle(response);
	return message.file_url;
}
