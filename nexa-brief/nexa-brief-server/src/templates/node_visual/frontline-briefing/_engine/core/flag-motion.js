// Desplazamientos precalculados: se evalúan en cualquier instante del plano,
// sin depender de los fotogramas anteriores.
let motion;

export function loadFlagMotion() {
  return motion ??= import('../presets/flag-motion.js').then(({ meta, packed }) => {
    const bytes = Uint8Array.from(atob(packed), char => char.charCodeAt(0));
    const samples = new DataView(bytes.buffer);
    const values = new Float32Array(bytes.length / 2);
    for (let i = 0; i < values.length; i++) values[i] = samples.getInt16(i * 2, true) / meta.quantization;
    return { ...meta, values };
  });
}

export function flagPose(motion, wind, time) {
  const { firstWind, lastWind, frames, fps, xSegments, ySegments, values } = motion;
  const fpsTime = time * fps;
  const frame = ((fpsTime % frames) + frames) % frames;
  const a = Math.floor(frame), b = (a + 1) % frames;
  const windIndex = Math.min(lastWind, Math.max(firstWind, wind)) - firstWind;
  const low = Math.floor(windIndex), high = Math.min(lastWind - firstWind, low + 1);
  const stride = (xSegments + 1) * (ySegments + 1) * 3;
  return {
    values, stride, timeMix: frame - a, windMix: windIndex - low,
    lowA: (low * frames + a) * stride, lowB: (low * frames + b) * stride,
    highA: (high * frames + a) * stride, highB: (high * frames + b) * stride,
  };
}

export function applyFlagPose(motion, wind, time, position, flat, dimensions) {
  const { values, stride, lowA, lowB, highA, highB, timeMix, windMix } = flagPose(motion, wind, time);
  for (let i = 0; i < stride; i++) {
    const low = values[lowA + i] + (values[lowB + i] - values[lowA + i]) * timeMix;
    const high = values[highA + i] + (values[highB + i] - values[highA + i]) * timeMix;
    position[i] = flat[i] + (low + (high - low) * windMix) * dimensions[i % 3];
  }
}
