class PcmFrames extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samplesPerFrame = Math.round(sampleRate / 50);
    this.samples = new Float32Array(this.samplesPerFrame);
    this.position = 0;
  }

  process(inputs) {
    const channel = inputs[0][0];
    if (channel) {
      for (const sample of channel) {
        this.samples[this.position++] = sample;
        if (this.position === this.samplesPerFrame) {
          this.port.postMessage(this.samples, [this.samples.buffer]);
          this.samples = new Float32Array(this.samplesPerFrame);
          this.position = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("pcm-frames", PcmFrames);
