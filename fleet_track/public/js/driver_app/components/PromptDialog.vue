<template>
	<div class="fd-sheet-backdrop" @click.self="$emit('close')">
		<form class="fd-sheet" @submit.prevent="submit">
			<h3>{{ title }}</h3>
			<p v-if="message" class="fd-muted">{{ message }}</p>
			<label class="fd-label">{{ label }}</label>
			<input
				ref="input"
				v-model="value"
				class="fd-input fd-input--lg"
				type="number"
				inputmode="decimal"
				step="any"
				:min="min || 0"
				required
			/>
			<template v-if="withNotes">
				<label class="fd-label">{{ __("Notes (optional)") }}</label>
				<textarea v-model="notes" class="fd-input" rows="2"></textarea>
			</template>
			<div class="fd-sheet__actions">
				<button type="button" class="fd-btn fd-btn--ghost" @click="$emit('close')">{{ __("Cancel") }}</button>
				<button type="submit" class="fd-btn" :class="'fd-btn--' + (tone || 'primary')">{{ confirmLabel }}</button>
			</div>
		</form>
	</div>
</template>

<script setup>
import { nextTick, onMounted, ref } from "vue";

const props = defineProps({
	title: String,
	message: String,
	label: String,
	confirmLabel: String,
	initial: [Number, String],
	min: [Number, String],
	withNotes: Boolean,
	tone: String,
});
const emit = defineEmits(["close", "confirm"]);
const value = ref(props.initial || "");
const notes = ref("");
const input = ref(null);

function submit() {
	emit("confirm", { value: value.value, notes: notes.value });
}

onMounted(() => nextTick(() => input.value && input.value.focus()));
</script>
