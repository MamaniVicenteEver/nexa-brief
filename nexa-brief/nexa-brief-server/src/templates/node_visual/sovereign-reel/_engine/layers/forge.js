import { canvas2d } from '../core/assets.js';
import { rand } from '../core/math.js';
import { image } from './basic.js';

// The forge rig uses one worker height as its unit, with the origin at the boots.
// The hammer drives both wrists. Poses and sparks use scene time, including when seeking backwards.
const LEFT = -.31, TOP = -1.25, WIDTH = 1.13, HEIGHT = 1.38;
const RESOLUTION = 420;
const CONTACT = [.415, -.365];
const POSES = [
  [-1.05, .34, -.50, .34, 0],
  [-.65, .18, -.89, -1.03, -.035],
  [-.28, -.20, -1.09, -2.09, -.075],
  [-.115, .20, -1.045, -1.28, -.032],
  [0, CONTACT[0], -.447, .42, .105],
  [.095, .405, -.54, .17, .075],
  [.29, .396, -.523, .35, .035],
  [.64, .34, -.50, .34, 0],
];

function pose(time) {
  const index = POSES.findIndex(([at]) => at > time);
  if (index === 0 || index === -1) return index === 0 ? POSES[0] : POSES.at(-1);
  const a = POSES[index - 1], b = POSES[index], t = (time - a[0]) / (b[0] - a[0]);
  // Accelerate into contact; let the raised and recovered poses settle.
  const u = b[0] === 0 ? t * t : t * t * (3 - 2 * t);
  return [time, ...a.slice(1).map((value, i) => value + (b[i + 1] - value) * u)];
}

function bevel(ctx, points, fill, outline) {
  ctx.beginPath();
  points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  if (outline) {
    ctx.strokeStyle = outline;
    ctx.lineWidth = .005;
    ctx.stroke();
  }
}

function drawBench(ctx, heat) {
  const [x, y] = CONTACT;
  ctx.save();
  ctx.translate(x, y);
  const side = ctx.createLinearGradient(-.15, 0, .16, .16);
  side.addColorStop(0, '#74655b'); side.addColorStop(.3, '#40312b'); side.addColorStop(1, '#19151a');
  const stump = ctx.createLinearGradient(-.07, 0, .1, .2);
  stump.addColorStop(0, '#49352b'); stump.addColorStop(.5, '#2f211b'); stump.addColorStop(1, '#171316');
  bevel(ctx, [[-.109, .12], [.109, .12], [.126, .356], [.087, .371], [-.13, .361]], stump, '#1a1315');
  for (let i = 0; i < 13; i++) {
    const x = -.107 + i * .017;
    ctx.strokeStyle = i % 2 ? '#a86e443c' : '#170d1678';
    ctx.lineWidth = .0028;
    ctx.beginPath(); ctx.moveTo(x, .16); ctx.lineTo(x - .013 + rand(8, i) * .028, .352); ctx.stroke();
  }
  bevel(ctx, [[-.173, .011], [.184, .011], [.127, .047], [.052, .061], [.035, .108], [.103, .118],
    [.117, .144], [-.123, .144], [-.112, .116], [-.055, .099], [-.067, .059], [-.133, .042]], side, '#191317');
  bevel(ctx, [[-.181, .009], [-.143, -.016], [.134, -.019], [.185, .01], [.127, .021], [-.13, .022]], '#8a7461', '#463833');
  bevel(ctx, [[-.079, .003], [-.03, -.017], [.093, -.017], [.073, .006]], heat > .28 ? '#ffac4d' : '#aa4b2b');
  ctx.restore();
}

function elbow(shoulder, hand, bend) {
  const dx = hand[0] - shoulder[0], dy = hand[1] - shoulder[1];
  const d = Math.max(.001, Math.hypot(dx, dy));
  const length = Math.max(.178, d * .52);
  const h = Math.sqrt(Math.max(.001, length ** 2 - (d / 2) ** 2));
  return [(shoulder[0] + hand[0]) / 2 - bend * dy / d * h,
    (shoulder[1] + hand[1]) / 2 + bend * dx / d * h];
}

function drawLimb(ctx, a, b, start, end, far, sleeve) {
  ctx.save();
  ctx.translate(a[0], a[1]);
  ctx.rotate(Math.atan2(b[1] - a[1], b[0] - a[0]));
  const len = Math.hypot(b[1] - a[1], b[0] - a[0]);
  const gradient = ctx.createLinearGradient(0, -start, 0, start);
  gradient.addColorStop(0, far ? '#89412e' : sleeve ? '#bb513a' : '#de8754');
  gradient.addColorStop(.39, far ? '#784033' : sleeve ? '#8d291f' : '#ac5738');
  gradient.addColorStop(1, '#3b2022');
  bevel(ctx, [[-.018, -start * .46], [.018, -start], [len * .56, -start * .81], [len + .013, -end],
    [len + .019, end * .54], [len * .84, end * 1.16], [.025, start * .84], [-.021, start * .38]], gradient, '#3a1c1e');
  ctx.save();
  ctx.clip();
  for (let i = 0; i < 34; i++) {
    const x = len * rand(11, i), y = (rand(23, i) - .5) * start * 2;
    ctx.strokeStyle = i % 3 ? '#32131691' : '#f4b07778';
    ctx.lineWidth = .0015;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + .008 + rand(17, i) * .02, y + .005); ctx.stroke();
  }
  ctx.restore();
  ctx.restore();
}

function drawArm(ctx, shoulder, hand, far) {
  const joint = elbow(shoulder, hand, far ? -.85 : 1);
  drawLimb(ctx, shoulder, joint, far ? .038 : .052, .026, far, true);
  drawLimb(ctx, joint, hand, .032, .021, far, false);
}

function drawGlove(ctx, [x, y], angle, far) {
  ctx.save();
  ctx.translate(x, y); ctx.rotate(angle);
  bevel(ctx, [[-.022, -.026], [.015, -.028], [.032, -.011], [.029, .018], [.008, .034], [-.02, .026], [-.032, .005]],
    far ? '#673c2e' : '#ac704b', '#2e1c1b');
  ctx.strokeStyle = '#38241f';
  ctx.lineWidth = .003;
  for (let i = 0; i < 3; i++) {
    ctx.beginPath(); ctx.moveTo(-.012 + i * .011, -.019); ctx.lineTo(-.018 + i * .011, .009); ctx.stroke();
  }
  ctx.restore();
}

function drawHammer(ctx, x, y, angle) {
  ctx.save();
  ctx.translate(x, y); ctx.rotate(angle);
  const wood = ctx.createLinearGradient(0, -.017, 0, .017);
  wood.addColorStop(0, '#cd8b57'); wood.addColorStop(.42, '#7d4b2d'); wood.addColorStop(1, '#352320');
  bevel(ctx, [[-.403, -.013], [-.015, -.011], [.026, -.007], [.019, .013], [-.401, .018]], wood, '#2a1a1d');
  const head = ctx.createLinearGradient(-.043, -.089, .044, .087);
  head.addColorStop(0, '#756355'); head.addColorStop(.34, '#585056'); head.addColorStop(1, '#261c22');
  bevel(ctx, [[-.034, -.088], [.027, -.088], [.045, -.074], [.039, .075], [.025, .089],
    [-.045, .087], [-.049, .069], [-.047, -.073]], head, '#231a1c');
  bevel(ctx, [[-.033, -.085], [.025, -.084], [.036, -.074], [-.039, -.071]], '#a19379');
  bevel(ctx, [[-.043, .067], [.035, .068], [.027, .082], [-.043, .082]], '#887868');
  ctx.restore();
}

function drawImpact(ctx, time, seed, count) {
  if (time < 0 || time > .44) return;
  const [x, y] = CONTACT;
  const light = ctx.createRadialGradient(x, y, 0, x, y, .30);
  light.addColorStop(0, '#ffe3a3'); light.addColorStop(.15, '#ff782788'); light.addColorStop(1, '#ff792700');
  ctx.save();
  ctx.globalAlpha = Math.max(0, 1 - time * 9) * .84;
  ctx.fillStyle = light;
  ctx.fillRect(x - .30, y - .30, .60, .60);
  for (let i = 0; i < count; i++) {
    const life = .15 + rand(seed + 4, i) * .29;
    if (time >= life) continue;
    const fade = 1 - time / life, angle = -2.9 + rand(seed, i) * 2.7;
    const speed = .32 + rand(seed + 6, i) * 1.01, vx = Math.cos(angle) * speed, vy = Math.sin(angle) * speed;
    const px = x + vx * time, py = y + vy * time + time * time * 1.5;
    ctx.globalAlpha = fade;
    ctx.strokeStyle = i % 4 ? '#ffb656' : '#fff0b9';
    ctx.lineWidth = .002 + .009 * rand(seed + 1, i) * fade;
    ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px - vx * .035, py - (vy + time * 3) * .035); ctx.stroke();
  }
  ctx.restore();
}

function paintWorker(state, phase, station, sparkCount) {
  const { canvas, ctx, body } = state;
  ctx.resetTransform();
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.setTransform(canvas.width / WIDTH, 0, 0, canvas.height / HEIGHT, -LEFT * canvas.width / WIDTH, -TOP * canvas.height / HEIGHT);
  const [, hx, hy, angle, lean] = pose(phase);
  const along = d => [hx - d * Math.cos(angle), hy - d * Math.sin(angle)];
  const nearHand = along(.36), farHand = along(.25);
  const leanShift = lean * .78;
  const shadow = ctx.createRadialGradient(0, -.018, .025, 0, -.018, .40);
  shadow.addColorStop(0, '#0b070bbd'); shadow.addColorStop(1, '#0b070b00');
  ctx.save(); ctx.scale(1.39, .21); ctx.fillStyle = shadow; ctx.fillRect(-.41, -.46, .82, .82); ctx.restore();
  drawArm(ctx, [.039 + leanShift, -.763], farHand, true);
  ctx.save();
  ctx.transform(1, 0, -lean, 1, 0, 0);
  ctx.drawImage(body, -.211, -1, body.width / body.height, 1);
  ctx.restore();
  drawBench(ctx, phase >= 0 ? Math.max(0, 1 - phase * 2.8) : 0);
  drawHammer(ctx, hx, hy, angle);
  drawGlove(ctx, farHand, angle, true);
  drawArm(ctx, [-.043 + leanShift, -.773], nearHand, false);
  drawGlove(ctx, nearHand, angle, false);
  drawImpact(ctx, phase, station.seed ?? 8, sparkCount);
}

export const forgeWorkers = {
  prepare(R, layer) {
    const body = R.images[layer.body];
    if (!body) throw new Error('Forja secuencial: falta la imagen del obrero.');
    const stations = [...layer.stations].sort((a, b) => a.y - b.y);
    const canvas = canvas2d(WIDTH * RESOLUTION, HEIGHT * RESOLUTION);
    const ctx = canvas.getContext('2d');
    return { body, stations, canvas, ctx, texture: R.gl.texture(canvas, { mipmap: false }) };
  },
  draw(R, layer, state, frame) {
    const count = layer.sparkCount ?? 22;
    for (const station of state.stations) {
      const height = station.height, phase = (frame.t - station.impactAt) / (station.tempo ?? 1);
      paintWorker(state, phase, station, count);
      R.gl.update(state.texture, state.canvas);
      const x = station.x + (LEFT + WIDTH / 2) * height;
      const y = station.y + (TOP + HEIGHT / 2) * height;
      image.draw(R, { x, y, w: WIDTH * height, h: HEIGHT * height, fit: 'rect', tint: station.tint, bright: station.bright },
        { tex: state.texture, w: state.canvas.width, h: state.canvas.height }, frame);
    }
  },
};
