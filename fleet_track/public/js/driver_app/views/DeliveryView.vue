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

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { get, post } from "../api";
import { back, currentPosition, navigate, run, setting, state, toast } from "../store";
import SignaturePad from "../components/SignaturePad.vue";
import PhotoInput from "../components/PhotoInput.vue";

const props = defineProps({ tripId: String, stopId: String });
const stop = ref(null);
const form = reactive({
	status: "Delivered",
	recipient_name: "",
	recipient_phone: "",
	signature: "",
	failure_reason: "",
	photo: "",
	notes: "",
});

const outcomes = [
	{ value: "Delivered", label: __("Delivered"), tone: "success" },
	{ value: "Partially Delivered", label: __("Partial"), tone: "warning" },
	{ value: "Failed", label: __("Failed"), tone: "danger" },
];
const failureReasons = computed(() => state.context.options.failure_reasons || []);
const requireSignature = computed(() => !!setting("require_signature", 0));
const requirePhoto = computed(() => !!setting("require_photo", 0));

onMounted(async () => {
	try {
		const trip = await get("get_trip", { trip: props.tripId });
		stop.value = trip.stops.find((s) => s.name === props.stopId);
		if (!stop.value) throw new Error(__("Stop not found"));
		form.recipient_phone = stop.value.contact_phone || "";
	} catch (e) {
		toast(e.message, "error");
		navigate("/");
	}
});

async function submit() {
	if (form.status !== "Failed") {
		if (requireSignature.value && !form.signature) return toast(__("Please collect the signature."), "error");
		if (requirePhoto.value && !form.photo) return toast(__("Please take a photo."), "error");
	}
	const pos = await currentPosition(5000);
	const result = await run(
		() => post("submit_delivery", { trip: props.tripId, stop: props.stopId, ...form, ...(pos || {}) }),
		__("Proof of delivery saved")
	);
	if (result) navigate(`/trip/${encodeURIComponent(props.tripId)}`);
}
</script>
