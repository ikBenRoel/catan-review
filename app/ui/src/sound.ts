/** Two sounds only: dice rolling and a piece being put down. Synthesised on the
 *  spot, kept low and woody: nothing above about 1.5 kHz. */

export type Cue = "dice" | "road" | "settlement" | "city" | "robber";

type Ctx = BaseAudioContext;

/** A short puff of dull noise: the contact of wood on wood. */
function thud(ctx: Ctx, out: AudioNode, at: number, length: number, below: number, gain: number) {
  const buffer = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * length), ctx.sampleRate);
  const data = buffer.getChannelData(0);
  const rise = ctx.sampleRate * 0.003; // no click at the start
  for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * Math.min(1, i / rise) * Math.pow(1 - i / data.length, 4);
  const source = ctx.createBufferSource();
  source.buffer = buffer;
  const filter = ctx.createBiquadFilter();
  filter.type = "lowpass";
  filter.frequency.value = below;
  filter.Q.value = 0.5;
  const level = ctx.createGain();
  level.gain.value = gain;
  source.connect(filter).connect(level).connect(out);
  source.start(at);
}

function body(ctx: Ctx, out: AudioNode, at: number, pitch: number, length: number, gain: number) {
  const osc = ctx.createOscillator();
  osc.frequency.setValueAtTime(pitch, at);
  osc.frequency.exponentialRampToValueAtTime(pitch * 0.7, at + length);
  const level = ctx.createGain();
  level.gain.setValueAtTime(0.0001, at);
  level.gain.exponentialRampToValueAtTime(gain, at + 0.006);
  level.gain.exponentialRampToValueAtTime(0.0001, at + length);
  osc.connect(level).connect(out);
  osc.start(at);
  osc.stop(at + length + 0.02);
}

function knock(ctx: Ctx, out: AudioNode, at: number, pitch: number, gain: number) {
  thud(ctx, out, at, 0.05, pitch * 4, gain);
  body(ctx, out, at, pitch, 0.1, gain * 0.7);
}

/** Schedules ``cue`` at time ``at``. */
export function render(ctx: Ctx, out: AudioNode, cue: Cue, at: number) {
  const soft = ctx.createBiquadFilter();
  soft.type = "lowpass";
  soft.frequency.value = 1500;
  soft.connect(out);
  switch (cue) {
    case "dice": {
      // a few muffled bounces on cloth, then both dice settle
      let t = at;
      for (let k = 0; k < 5; k++) {
        const hit = 0.42 - k * 0.045;
        thud(ctx, soft, t, 0.045, 650 + Math.random() * 350, hit);
        body(ctx, soft, t, 170 + Math.random() * 60, 0.06, hit * 0.35);
        t += 0.06 + k * 0.012 + Math.random() * 0.02;
      }
      knock(ctx, soft, t + 0.03, 165, 0.38);
      knock(ctx, soft, t + 0.12, 140, 0.3);
      break;
    }
    case "road":
      knock(ctx, soft, at, 185, 0.34);
      break;
    case "settlement":
      knock(ctx, soft, at, 150, 0.42);
      knock(ctx, soft, at + 0.09, 205, 0.2);
      break;
    case "city":
      knock(ctx, soft, at, 105, 0.5);
      knock(ctx, soft, at + 0.11, 150, 0.32);
      break;
    case "robber":
      knock(ctx, soft, at, 82, 0.55);
      break;
  }
}

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let loudness = 0.6;

export function setVolume(on: boolean, volume: number) {
  loudness = on ? volume : 0;
  if (master) master.gain.value = loudness;
}

/** Browsers only allow sound after a click or key press; call it from one. */
export function unlock() {
  if (!ctx) {
    ctx = new AudioContext();
    master = ctx.createGain();
    master.gain.value = loudness;
    const limit = ctx.createDynamicsCompressor();
    master.connect(limit).connect(ctx.destination);
  }
  if (ctx.state === "suspended") void ctx.resume();
}

export function play(cue: Cue) {
  if (!ctx || !master || !loudness || ctx.state !== "running") return;
  render(ctx, master, cue, ctx.currentTime + 0.005);
}
