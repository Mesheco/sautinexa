// Runs beside the page and hands over the sound in small pieces, as 16-bit numbers.
// It has its own file because browsers run audio code separately from the page.

const PIECE = 1600; // a tenth of a second at 16,000 samples per second

class Microphone extends AudioWorkletProcessor {
  piece = new Int16Array(PIECE);
  filled = 0;
  loudest = 0;

  process([channels]) {
    const length = channels[0]?.length ?? 0;
    for (let i = 0; i < length; i++) {
      // Mix left and right, because a mixer may send the preacher on only one side.
      let sample = 0;
      for (const channel of channels) sample += channel[i];
      sample = Math.max(-1, Math.min(1, sample / channels.length));

      this.loudest = Math.max(this.loudest, Math.abs(sample));
      this.piece[this.filled++] = sample * 32767;
      if (this.filled === PIECE) {
        this.port.postMessage({ audio: this.piece.buffer, level: this.loudest }, [
          this.piece.buffer,
        ]);
        this.piece = new Int16Array(PIECE);
        this.filled = 0;
        this.loudest = 0;
      }
    }
    return true;
  }
}

registerProcessor("microphone", Microphone);
