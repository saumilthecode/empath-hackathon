const capacity = 360;
const sampleGap = Array(12).fill(null);

export function createPulseTrace() {
  let source;
  let latestCount = 0;
  let previous = [];
  let trace = [];
  return (connection, samples) => {
    if (source !== connection || connection === null) {
      source = connection;
      latestCount = 0;
      previous = trace = [];
    }
    if (connection === null) return samples;
    if (samples.length < latestCount) previous = trace;
    latestCount = samples.length;
    if (!samples.length) return previous;
    const space = capacity - sampleGap.length - samples.length;
    if (space < 2) previous = [];
    trace = previous.length ? [...previous.slice(-space), ...sampleGap, ...samples] : samples;
    return trace;
  };
}

export function describePulseSamples(samples) {
  if (!samples.length) return "";
  return `Raw ADC ${samples.at(-1)} · window ${Math.min(...samples)}–${Math.max(...samples)}`;
}

export function drawPulseWaveform(graph, samples, { faint = false } = {}) {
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

  const values = samples.filter(Number.isFinite);
  if (values.length < 2) return;
  const lowest = Math.min(...values);
  const highest = Math.max(...values);
  const padding = Math.max(6, (60 - highest + lowest) / 2);
  const range = highest - lowest + 2 * padding;
  ctx.strokeStyle = faint ? "#6c8275" : "#164b38";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  let continuous = false;
  for (const [index, sample] of samples.entries()) {
    if (sample === null) {
      continuous = false;
      continue;
    }
    const x = (capacity - samples.length + index) * (width - 1) / (capacity - 1);
    const y = height - 3 - (sample - lowest + padding) * (height - 6) / range;
    if (continuous) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
    continuous = true;
  }
  ctx.stroke();
}
