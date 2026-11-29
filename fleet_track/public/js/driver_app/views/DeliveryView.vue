<template>
	<section v-if="stop">
		<button class="fd-back" @click="back(`/trip/${encodeURIComponent(tripId)}`)">‹ {{ __("Trip") }}</button>
		<h2>{{ stop.stop_name }}</h2>
		<p class="fd-muted">{{ stop.address }}</p>

		<form class="fd-card fd-form" @submit.prevent="submit">
			<label class="fd-label">{{ __("Outcome") }}</label>
			<div class="fd-segment">
				<button
					v-for="o in outcomes"
					:key="o.value"
					type="button"
					:class="{ active: form.status === o.value, ['fd-segment--' + o.tone]: form.status === o.value }"
					@click="form.status = o.value"
				>
					{{ o.label }}
				</button>
			</div>

			<template v-if="form.status !== 'Failed'">
				<label class="fd-label">{{ __("Received by") }} *</label>
				<input v-model.trim="form.recipient_name" class="fd-input" :placeholder="stop.contact_name || __('Full name')" required />
				<label class="fd-label">{{ __("Phone") }}</label>
				<input v-model.trim="form.recipient_phone" class="fd-input" type="tel" inputmode="tel" />
				<label class="fd-label">{{ __("Signature") }}{{ requireSignature ? " *" : "" }}</label>
				<SignaturePad v-model="form.signature" />
			</template>
			<template v-else>
				<label class="fd-label">{{ __("Reason") }} *</label>
				<select v-model="form.failure_reason" class="fd-input" required>
					<option value="" disabled>{{ __("Select…") }}</option>
					<option v-for="r in failureReasons" :key="r" :value="r">{{ __(r) }}</option>
				</select>
			</template>

			<label class="fd-label">{{ __("Photo") }}{{ requirePhoto && form.status !== "Failed" ? " *" : "" }}</label>
			<PhotoInput v-model="form.photo" :label="__('Photo of goods / doorstep')" />

			<label class="fd-label">{{ __("Notes") }}</label>
			<textarea v-model="form.notes" class="fd-input" rows="2"></textarea>

			<button type="submit" class="fd-btn fd-btn--primary fd-btn--block fd-btn--lg">{{ __("Save Proof of Delivery") }}</button>
		</form>
	</section>
	<div v-else class="fd-empty">{{ __("Loading…") }}</div>
</template>

<script>
import { get, post } from "../api";
import { back, currentPosition, navigate, run, setting, state, toast } from "../store";
import SignaturePad from "../components/SignaturePad.vue";
import PhotoInput from "../components/PhotoInput.vue";

export default {
	name: "DeliveryView",
	components: { SignaturePad, PhotoInput },
	props: { tripId: String, stopId: String },
	data() {
		return {
			stop: null,
			form: {
				status: "Delivered",
				recipient_name: "",
				recipient_phone: "",
				signature: "",
				failure_reason: "",
				photo: "",
				notes: "",
			},
			outcomes: [
				{ value: "Delivered", label: __("Delivered"), tone: "success" },
				{ value: "Partially Delivered", label: __("Partial"), tone: "warning" },
				{ value: "Failed", label: __("Failed"), tone: "danger" },
			],
		};
	},
	computed: {
		failureReasons: () => state.context.options.failure_reasons || [],
		requireSignature: () => !!setting("require_signature", 0),
		requirePhoto: () => !!setting("require_photo", 0),
	},
	async mounted() {
		try {
			const trip = await get("get_trip", { trip: this.tripId });
			this.stop = trip.stops.find((s) => s.name === this.stopId);
			if (!this.stop) throw new Error(__("Stop not found"));
			this.form.recipient_phone = this.stop.contact_phone || "";
		} catch (e) {
			toast(e.message, "error");
			navigate("/");
		}
	},
	methods: {
		back,
		async submit() {
			if (this.form.status !== "Failed") {
				if (this.requireSignature && !this.form.signature)
					return toast(__("Please collect the signature."), "error");
				if (this.requirePhoto && !this.form.photo) return toast(__("Please take a photo."), "error");
			}
			const pos = await currentPosition(5000);
			const result = await run(
				() => post("submit_delivery", { trip: this.tripId, stop: this.stopId, ...this.form, ...(pos || {}) }),
				__("Proof of delivery saved")
			);
			if (result) navigate(`/trip/${encodeURIComponent(this.tripId)}`);
		},
	},
};
</script>
