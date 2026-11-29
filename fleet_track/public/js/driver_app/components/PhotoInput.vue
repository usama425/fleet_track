<template>
	<div class="fd-photo">
		<label class="fd-photo__button" :class="{ 'fd-photo__button--done': modelValue }">
			<input type="file" accept="image/*" capture="environment" @change="pick" hidden />
			<img v-if="preview" :src="preview" alt="" />
			<span v-else>📷 {{ label || __("Take photo") }}</span>
		</label>
		<button v-if="modelValue" type="button" class="fd-link" @click="remove">{{ __("Remove") }}</button>
		<span v-if="uploading" class="fd-muted">{{ __("Uploading…") }}</span>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { upload } from "../api";
import { toast } from "../store";

defineProps({ modelValue: String, label: String });
const emit = defineEmits(["update:modelValue"]);
const preview = ref(null);
const uploading = ref(false);

async function pick(event) {
	const file = event.target.files && event.target.files[0];
	if (!file) return;
	preview.value = URL.createObjectURL(file);
	uploading.value = true;
	try {
		emit("update:modelValue", await upload(file));
	} catch (e) {
		preview.value = null;
		toast(e.message, "error");
	} finally {
		uploading.value = false;
		event.target.value = "";
	}
}

function remove() {
	preview.value = null;
	emit("update:modelValue", "");
}
</script>
