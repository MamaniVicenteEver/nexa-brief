// Muted project clips: one decoder and one reusable WebGL texture per layer.
// The caller awaits seeks before drawing, including for frame capture.
export async function loadVideo(url) {
  const video = document.createElement('video');
  video.muted = true; video.playsInline = true; video.preload = 'auto'; video.crossOrigin = 'anonymous';
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(new Error('No se pudo cargar el clip')), 20000);
    const finish = error => {
      clearTimeout(timer); video.removeEventListener('loadeddata', loaded); video.removeEventListener('error', failed);
      error ? reject(error) : resolve();
    };
    const loaded = () => finish();
    const failed = () => finish(new Error('No se pudo cargar el clip'));
    video.addEventListener('loadeddata', loaded, { once: true });
    video.addEventListener('error', failed, { once: true });
    video.src = url; video.load();
  });
  if (!video.videoWidth || !video.videoHeight || !Number.isFinite(video.duration)) throw new Error('Clip inválido');
  return video;
}

export function seekVideo(state, requested, gl) {
  // Serializing seeks on one element avoids a late decode overwriting a newer seek.
  const run = async () => {
    const video = state.video;
    const target = Math.max(0, Math.min(requested, Math.max(0, video.duration - 0.001)));
    if (state.videoTime !== target) {
      if (Math.abs(video.currentTime - target) > 0.00001 || video.readyState < 2) {
        await new Promise((resolve, reject) => {
          const timer = setTimeout(() => finish(new Error('No se pudo posicionar el clip')), 15000);
          const finish = error => {
            clearTimeout(timer); video.removeEventListener('seeked', done); video.removeEventListener('error', failed);
            error ? reject(error) : resolve();
          };
          const done = () => finish();
          const failed = () => finish(new Error('No se pudo posicionar el clip'));
          video.addEventListener('seeked', done, { once: true });
          video.addEventListener('error', failed, { once: true });
          video.currentTime = target;
        });
      }
      gl.update(state.tex, video, true);
      state.videoTime = target;
    }
  };
  state.videoQueue = (state.videoQueue || Promise.resolve()).catch(() => {}).then(run);
  return state.videoQueue;
}
