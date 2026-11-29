const sampleRate = 16000;
const maxSamples = sampleRate * 8;

export function localVoice() {
  return window.speechSynthesis?.getVoices().find((voice) => voice.localService && /^en(?:-|_|$)/i.test(voice.lang));
}

export function createConversationRecorder(onLimit) {
  let active;

  function cancel() {
    if (!active) return;
    const capture = active;
    active = undefined;
    if (capture.worklet) {
      capture.worklet.port.onmessage = null;
      capture.worklet.port.close();
      capture.worklet.disconnect();
    }
    capture.input?.disconnect();
    capture.stream?.getTracks().forEach((track) => track.stop());
    void capture.context.close().catch(() => {});
  }

  async function start() {
    if (active) throw new Error("The microphone is already open.");
    const context = new AudioContext({ sampleRate });
    const capture = { context, pcm: new DataView(new ArrayBuffer(maxSamples * 2)), samples: 0 };
    active = capture;
    try {
      if (context.sampleRate !== sampleRate) throw new Error("This browser cannot record at 16 kHz. Try Chrome.");
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 }, video: false });
      if (active !== capture) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      capture.stream = stream;
      await context.audioWorklet.addModule("/microphone.js");
      if (active !== capture) return;
      await context.resume();
      if (active !== capture) return;
      capture.input = context.createMediaStreamSource(stream);
      capture.worklet = new AudioWorkletNode(context, "pcm-frames", { channelCount: 1 });
      capture.worklet.port.onmessage = ({ data }) => {
        if (active !== capture || capture.samples === maxSamples) return;
        const length = Math.min(data.length, maxSamples - capture.samples);
        for (let index = 0; index < length; index += 1) {
          const amplitude = Math.max(-1, Math.min(1, data[index]));
          capture.pcm.setInt16(capture.samples * 2, Math.round(amplitude * (amplitude < 0 ? 32768 : 32767)), true);
          capture.samples += 1;
        }
        if (capture.samples === maxSamples) onLimit();
      };
      capture.input.connect(capture.worklet);
      capture.worklet.connect(context.destination);
      stream.getAudioTracks().forEach((track) => track.addEventListener("ended", () => {
        if (active === capture) onLimit();
      }, { once: true }));
    } catch (error) {
      if (active === capture) cancel();
      throw error;
    }
  }

  function stop() {
    const clip = active?.pcm.buffer.slice(0, active.samples * 2);
    cancel();
    return clip;
  }

  return { start, stop, cancel };
}
