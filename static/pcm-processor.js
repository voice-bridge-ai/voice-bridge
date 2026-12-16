// Captures mic audio, downsamples to 16 kHz mono PCM16 in 50 ms chunks.
// Uses box-filter averaging (not sample dropping) to avoid aliasing when the
// AudioContext runs at 44.1/48 kHz.
class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const opts = options.processorOptions || {};
    this.targetRate = opts.targetSampleRate || 16000;
    this.ratio = sampleRate / this.targetRate; // input samples per output sample
    this.chunkSize = Math.round(this.targetRate * 0.05); // 50 ms
    this.out = new Float32Array(this.chunkSize);
    this.outLen = 0;
    this.acc = 0;
    this.accN = 0;
    this.phase = 0;
  }

  push(sample) {
    this.out[this.outLen++] = sample;
    if (this.outLen < this.chunkSize) return;

    const pcm16 = new Int16Array(this.chunkSize);
    let sumSq = 0;
    for (let i = 0; i < this.chunkSize; i++) {
      const s = Math.max(-1, Math.min(1, this.out[i]));
      sumSq += s * s;
      pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    this.port.postMessage({ buffer: pcm16.buffer, level: Math.sqrt(sumSq / this.chunkSize) }, [pcm16.buffer]);
    this.outLen = 0;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel) return true;

    if (this.ratio <= 1.0001) {
      for (let i = 0; i < channel.length; i++) this.push(channel[i]);
      return true;
    }

    for (let i = 0; i < channel.length; i++) {
      this.acc += channel[i];
      this.accN += 1;
      this.phase += 1;
      if (this.phase >= this.ratio) {
        this.phase -= this.ratio;
        this.push(this.acc / this.accN);
        this.acc = 0;
        this.accN = 0;
      }
    }
    return true;
  }
}

registerProcessor("pcm-capture-processor", PcmCaptureProcessor);
