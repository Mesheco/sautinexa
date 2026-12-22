// Opens the chosen microphone and delivers its sound in the form the backend needs.

export interface Microphone {
  /** Which device is really in use. */
  deviceId: string;
  close: () => void;
}

export interface MicrophoneEvents {
  onAudio: (audio: ArrayBuffer, level: number) => void;
  onLost: () => void;
}

/** Turns the browser's error names into advice for the operator. */
export function explainMicrophoneProblem(problem: unknown): string {
  const name = problem instanceof DOMException ? problem.name : "";
  if (name === "NotAllowedError")
    return "The microphone is blocked. Click the icon at the left of the address bar, allow the microphone, and try again. If it is already allowed there, open Windows Settings > Privacy & security > Microphone.";
  if (name === "NotFoundError" || name === "OverconstrainedError")
    return "That microphone was not found. Check that it is plugged in, then choose it again.";
  if (name === "NotReadableError")
    return "Another program is using the microphone. Close it and try again.";
  return "The microphone could not be opened. Unplug it, plug it in again, and retry.";
}

export async function listMicrophones(): Promise<MediaDeviceInfo[]> {
  const devices = (await navigator.mediaDevices?.enumerateDevices()) ?? [];
  // Browsers hide the names until the microphone has been allowed once.
  return devices.filter((d) => d.kind === "audioinput" && d.deviceId && d.label);
}

export async function openMicrophone(
  deviceId: string,
  { onAudio, onLost }: MicrophoneEvents,
): Promise<Microphone> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      deviceId: deviceId ? { exact: deviceId } : undefined,
      // These two are made for phone calls and can damage a sermon from a mixer.
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: true,
    },
  });
  // The browser converts any microphone to the 16 kHz that the speech models expect.
  const context = new AudioContext({ sampleRate: 16_000 });
  const close = () => {
    for (const track of stream.getTracks()) track.stop();
    context.close();
  };
  try {
    await context.audioWorklet.addModule("/microphone.js");
    const node = new AudioWorkletNode(context, "microphone", { numberOfOutputs: 0 });
    node.port.onmessage = ({ data }) => onAudio(data.audio, data.level);
    context.createMediaStreamSource(stream).connect(node);
    await context.resume();
  } catch (problem) {
    close();
    throw problem;
  }
  const [track] = stream.getAudioTracks();
  track.addEventListener("ended", onLost);
  return { deviceId: track.getSettings().deviceId ?? "", close };
}
