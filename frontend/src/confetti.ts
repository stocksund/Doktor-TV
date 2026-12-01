// One deterministic drawing for live windows and the photograph at its capture time.
export function drawConfetti(canvas: HTMLCanvasElement, at: number, now: number) {
  const context = canvas.getContext('2d')!;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const ratio = Math.min(devicePixelRatio, 2);
  if (canvas.width !== width * ratio || canvas.height !== height * ratio) {
    canvas.width = width * ratio;
    canvas.height = height * ratio;
  }
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  const life = (now - at) * 60;
  if (life < 0 || life >= 220) return false;
  let seed = Math.round(at * 1000) | 0;
  const random = () => {
    seed = Math.imul(seed ^ (seed >>> 16), 0x45d9f3b);
    seed = Math.imul(seed ^ (seed >>> 16), 0x45d9f3b);
    return ((seed ^ (seed >>> 16)) >>> 0) / 4294967296;
  };
  const colors = ['#ff8b59', '#d8e7da', '#d5c396', '#a6b6d9', '#f6f3ee'];
  for (let i = 0; i < 130; i++) {
    const vx = (random() - 0.5) * 20;
    const vy = -random() * 13 - 3;
    const rotate = random() * Math.PI;
    const spin = (random() - 0.5) * 0.25;
    const size = random() * 5 + 4;
    const color = colors[Math.floor(random() * colors.length)];
    context.save();
    context.translate(width / 2 + vx * life, height * 0.65 + vy * life + 0.08 * life * life);
    context.rotate(rotate + spin * life);
    context.globalAlpha = Math.max(0, Math.min(1, (220 - life) / 45));
    context.fillStyle = color;
    context.fillRect(0, 0, size, size * 0.5);
    context.restore();
  }
  return true;
}
