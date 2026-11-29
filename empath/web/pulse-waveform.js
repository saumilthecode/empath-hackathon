export function describePulseSamples(samples) {
  if (!samples.length) return "";
  return `Raw ADC ${samples.at(-1)} · window ${Math.min(...samples)}–${Math.max(...samples)}`;
}

export function drawPulseWaveform(graph, samples, { faint = false, capacity = 360 } = {}) {
  const width = graph.clientWidth;
  const height = graph.clientHeight;
  if (graph.hidden || !width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  const pixelsWide = Math.round(width * ratio);
  const pixelsHigh = Math.round(height * ratio);
  if (graph.width !== pixelsWide) graph.width = pixelsWide;
  if (graph.height !== pixelsHigh) graph.height = pixelsHigh;
  const ctx = graph.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);

  if (samples.length < 2) return;
  const lowest = Math.min(...samples);
  const highest = Math.max(...samples);
  const padding = Math.max(6, (60 - highest + lowest) / 2);
  const range = highest - lowest + 2 * padding;
  ctx.strokeStyle = faint ? "#6c8275" : "#164b38";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  for (const [index, sample] of samples.entries()) {
    const x = (capacity - samples.length + index) * (width - 1) / (capacity - 1);
    const y = height - 3 - (sample - lowest + padding) * (height - 6) / range;
    if (index) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
  }
  ctx.stroke();
}
