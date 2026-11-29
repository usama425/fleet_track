<template>
	<div class="fd-signature">
		<canvas
			ref="canvas"
			@pointerdown="startStroke"
			@pointermove="moveStroke"
			@pointerup="endStroke"
			@pointerleave="endStroke"
			@pointercancel="endStroke"
		></canvas>
		<div class="fd-signature__bar">
			<span class="fd-muted">{{ empty ? __("Ask the recipient to sign above") : __("Signed") }}</span>
			<button type="button" class="fd-link" @click="clear">{{ __("Clear") }}</button>
		</div>
	</div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";

const emit = defineEmits(["update:modelValue"]);
defineProps({ modelValue: String });

const canvas = ref(null);
const empty = ref(true);
let ctx = null;
let drawing = false;
let last = null;

function resize() {
	const el = canvas.value;
	if (!el) return;
	const ratio = window.devicePixelRatio || 1;
	const rect = el.getBoundingClientRect();
	el.width = rect.width * ratio;
	el.height = rect.height * ratio;
	ctx = el.getContext("2d");
	ctx.scale(ratio, ratio);
	ctx.lineWidth = 2.2;
	ctx.lineCap = "round";
	ctx.lineJoin = "round";
	ctx.strokeStyle = "#111827";
	clear();
}

function point(e) {
	const rect = canvas.value.getBoundingClientRect();
	return { x: e.clientX - rect.left, y: e.clientY - rect.top };
}

function startStroke(e) {
	e.preventDefault();
	canvas.value.setPointerCapture && canvas.value.setPointerCapture(e.pointerId);
	drawing = true;
	last = point(e);
}

function moveStroke(e) {
	if (!drawing) return;
	e.preventDefault();
	const p = point(e);
	ctx.beginPath();
	ctx.moveTo(last.x, last.y);
	ctx.lineTo(p.x, p.y);
	ctx.stroke();
	last = p;
	empty.value = false;
}

function endStroke() {
	if (!drawing) return;
	drawing = false;
	if (!empty.value) emit("update:modelValue", canvas.value.toDataURL("image/png"));
}

function clear() {
	if (!ctx) return;
	const el = canvas.value;
	ctx.save();
	ctx.setTransform(1, 0, 0, 1, 0, 0);
	ctx.fillStyle = "#ffffff";
	ctx.fillRect(0, 0, el.width, el.height);
	ctx.restore();
	empty.value = true;
	emit("update:modelValue", "");
}

onMounted(() => {
	resize();
	window.addEventListener("resize", resize);
});
onBeforeUnmount(() => window.removeEventListener("resize", resize));
</script>
