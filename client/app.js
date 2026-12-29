import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { addWord, clearWords, endLine } from './words.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { VRMAnimationLoaderPlugin, createVRMAnimationClip } from '@pixiv/three-vrm-animation';

const $ = id => document.getElementById(id);
const renderer = new THREE.WebGLRenderer({ canvas: $('scene'), antialias: true, alpha: true });
const scene = new THREE.Scene();
const grid = new THREE.GridHelper(20, 40, 0x999999, 0xdddddd);
scene.add(grid);
const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
camera.position.set(0, 1.35, 2.5);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 1.15, 0); controls.minDistance = 0.6; controls.maxDistance = 6;
controls.update(); controls.saveState();
scene.add(new THREE.HemisphereLight(0xffffff, 0x888888, 1.4));
const light = new THREE.DirectionalLight(0xffffff, 1.6); light.position.set(-2, 4, 4); scene.add(light);
const resize = () => { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); };
addEventListener('resize', resize); resize();
$('camera-reset').onclick = () => controls.reset();
$('toggle').onclick = () => { $('panel').hidden = !$('panel').hidden; $('toggle').setAttribute('aria-expanded', !$('panel').hidden); };

// Cache hot DOM refs
const anchorEl = $('anchor');
const animToggle = $('anim');

// Titik 3D di pinggang Mika (diambil dari tulang pinggul saat model dimuat).
const TEXT_POINT = new THREE.Vector3(0, 0.95, 0.15);
const modeEl = $('mode');
let chat = false, room = null;
const translateEl = $('translate');
translateEl.checked = localStorage.getItem('translate') !== 'off';
const sendTranslate = () => socket?.readyState === 1 && socket.send(JSON.stringify({ translate: translateEl.checked }));
translateEl.onchange = () => { localStorage.setItem('translate', translateEl.checked ? 'on' : 'off'); sendTranslate(); translateEl.blur(); };
modeEl.value = localStorage.getItem('mode') || 'free';
modeEl.onchange = () => { localStorage.setItem('mode', modeEl.value); modeEl.blur(); };
const projected = new THREE.Vector3();
let lastPlaceT = -1e9;

function placeText(now) {
  if (now - lastPlaceT < 40) return;
  lastPlaceT = now;

  projected.copy(TEXT_POINT).project(camera);

  // Hide kalau titik di belakang kamera atau keluar layar → teks ikut hilang
  // bersama karakter, bukan "menempel" di tepi layar.
  if (projected.z > 1 || projected.z < -1 ||
      projected.x < -1.1 || projected.x > 1.1 ||
      projected.y < -1.1 || projected.y > 1.1) {
    anchorEl.style.opacity = '0';
    return;
  }
  anchorEl.style.opacity = '1';

  const s = THREE.MathUtils.clamp(2.5 / camera.position.distanceTo(TEXT_POINT), 0.7, 1.25);
  const screenX = (projected.x + 1) * innerWidth / 2;
  const screenY = (1 - projected.y) * innerHeight / 2;

  // tengah blok teks = titik pinggang
  const x = screenX - anchorEl.offsetWidth * s / 2, y = screenY - anchorEl.offsetHeight * s / 2;
  anchorEl.style.transform = `translate(${x}px, ${y}px) scale(${s})`;
}

const loader = new GLTFLoader();
loader.register(p => new VRMLoaderPlugin(p));
loader.register(p => new VRMAnimationLoaderPlugin(p));
let vrm, mixer, current, analyser, analyserData, nextIdle = 40, lastGesture = -99;
let vrmSign = 1, leftArmNode, rightArmNode, spineNode, headNode;
let idleClips = [];
const sub = $('status');
let info = { animations: { idle: [] } };
const clips = {};
function gesture(name) {
  const now = performance.now() / 1000;
  if (!animToggle.checked || current || now - lastGesture < 20) return;
  lastGesture = now; play(name);
}
let report = () => {};
function play(name) {
  if (!clips[name]) return;
  report(name);
  const a = clips[name].reset().fadeIn(0.3).play();
  if (current && current !== a) current.fadeOut(0.3);
  current = a;
}
async function load() {
try {
  vrm = (await loader.loadAsync(`vrm/${info.id}`)).userData.vrm;
  VRMUtils.rotateVRM0(vrm);
  scene.add(vrm.scene);
  vrm.scene.updateMatrixWorld(true);
  vrm.humanoid.getRawBoneNode('hips').getWorldPosition(TEXT_POINT);
  TEXT_POINT.z += 0.15;
  vrmSign = vrm.meta.metaVersion === '0' ? -1 : 1;
  leftArmNode = vrm.humanoid.getNormalizedBoneNode('leftUpperArm');
  rightArmNode = vrm.humanoid.getNormalizedBoneNode('rightUpperArm');
  spineNode = vrm.humanoid.getNormalizedBoneNode('spine');
  headNode = vrm.humanoid.getNormalizedBoneNode('head');
  mixer = new THREE.AnimationMixer(vrm.scene);
  for (const [dir, names] of Object.entries(info.animations)) for (const n of names) {
    try {
      const g = await loader.loadAsync(`anim/${info.id}/${dir}/${n}.vrma`);
      clips[n] = mixer.clipAction(createVRMAnimationClip(g.userData.vrmAnimations[0], vrm)).setLoop(THREE.LoopOnce);
    } catch (e) { console.warn('Animasi dilewati:', n, e); }
  }
  mixer.addEventListener('finished', e => { e.action.stop(); if (e.action === current) current = null; });
} catch (e) { console.error(e); sub.textContent = 'Model gagal dimuat. Cek ' + info.vrm_path + '.'; }
}
const ICONS = { sparkle: 'M12 2l2.2 7.8L22 12l-7.8 2.2L12 22l-2.2-7.8L2 12l7.8-2.2z', moon: 'M20 15.5A9 9 0 018.5 4 9 9 0 1020 15.5z',
  crown: 'M3 18l-1-11 6 4 4-7 4 7 6-4-1 11z', gem: 'M6 3h12l4 6-10 12L2 9z' };
const label = c => `<b style="--a:${c.colors[0]};--b:${c.colors[1]}">${c.name}</b><small>${c.tagline} <svg viewBox="0 0 24 24"><path d="${ICONS[c.icon] || ICONS.sparkle}"/></svg></small>`;
let cast = [], busy = false;

async function switchTo(id) {
  busy = true; hang?.(); clearWords(); $('call').disabled = true; sub.textContent = 'Memuat...';
  try {
    info = await (await fetch(`api/info?char=${id}`)).json();
    localStorage.setItem('char', info.id);
    if (vrm) { mixer.stopAllAction(); scene.remove(vrm.scene); VRMUtils.deepDispose(vrm.scene); vrm = null; }
    current = null; lastGesture = -99; for (const k in clips) delete clips[k];
    const [a, b] = info.colors, root = document.documentElement.style;
    root.setProperty('--mika-color', b); root.setProperty('--mika-outline', `color-mix(in srgb, ${a} 70%, black)`); root.setProperty('--a', a); root.setProperty('--b', b); root.setProperty('--ink', a);
    root.setProperty('--sea', `color-mix(in srgb, ${b} 22%, white)`); root.setProperty('--sea-line', b);
    document.body.style.background = info.room ? '#fff' : info.background;
    if (room) { scene.remove(room); VRMUtils.deepDispose(room); room = null; }
    if (info.room) loader.loadAsync(`bg/${info.id}`).then(g => { room = g.scene; scene.add(room); }).catch(console.error); grid.visible = info.grid;
    $('call').setAttribute('aria-label', `Call ${info.name}`); $('who-now').innerHTML = label(info);
    $('who-list').replaceChildren(...cast.filter(c => c.id !== info.id).map(c => {
      const el = document.createElement('button'); el.innerHTML = label(c);
      el.onclick = () => { if (busy) return; $('who-list').hidden = true; switchTo(c.id); };
      return el;
    }));
    idleClips = info.animations.idle || [];
    sub.textContent = '';
    await load();
  } finally { busy = false; $('call').disabled = false; }
}
$('who-now').onclick = () => { $('who-list').hidden = !$('who-list').hidden; };
const ready = fetch('api/characters').then(r => r.json()).then(list => { cast = list; return switchTo(localStorage.getItem('char') || list[0].id); });

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = clock.getDelta(), t = clock.elapsedTime;
  if (vrm) {
    mixer?.update(dt);
    if (!current && t > nextIdle && idleClips.length && animToggle.checked) {
      play(idleClips[Math.floor(Math.random() * idleClips.length)]);
      nextIdle = t + 40 + Math.random() * 30;
    }
    if (!current) {
      leftArmNode.rotation.set(0, 0, -1.25 * vrmSign);
      rightArmNode.rotation.set(0, 0, 1.25 * vrmSign);
      spineNode.rotation.x = Math.sin(t * 1.6) * 0.02;
      headNode.rotation.y = Math.sin(t * 0.4) * 0.12;
    }
    let mouth = 0;
    if (analyser) {
      analyser.getFloatTimeDomainData(analyserData);
      let sum = 0;
      const n = analyserData.length;
      for (let i = 0; i < n; i++) { const v = analyserData[i]; sum += v * v; }
      mouth = Math.min(1, Math.sqrt(sum / n) * 6);
    }
    vrm.expressionManager?.setValue('aa', mouth);
    vrm.expressionManager?.setValue('blink', t % 4 < 0.12 ? 1 : 0);
    vrm.update(dt);
  }
  controls.update();
  placeText(performance.now());
  renderer.render(scene, camera);
});

const worklet = `registerProcessor('mic', class extends AudioWorkletProcessor {
  buf = [];
  process([[ch]]) {
    if (ch) for (const v of ch) this.buf.push(Math.max(-1, Math.min(1, v)) * 32767);
    if (this.buf.length >= 1600) {
      const out = new Int16Array(this.buf.splice(0));
      if (out.length) this.port.postMessage(out);
    }
    return true;
  }
});`;

let hang, socket;
$('hangup').onclick = () => hang?.();
$('call').onclick = async () => {
  const btn = $('call'); btn.disabled = true; sub.textContent = 'Menyambungkan...';
  try {
    await ready;
    const inCtx = new AudioContext({ sampleRate: 16000 }), outCtx = new AudioContext({ sampleRate: 24000 });
    analyser = outCtx.createAnalyser();
    analyser.fftSize = 512;
    analyserData = new Float32Array(analyser.fftSize);
    const gain = outCtx.createGain(); analyser.connect(gain); gain.connect(outCtx.destination);
    $('volume').oninput = e => gain.gain.value = e.target.value; $('volume').oninput({ target: $('volume') });
    let ws;
    const send = d => {
      if (!ws || ws.readyState !== 1) return;
      if (d == null) return;
      if (typeof d === 'string') { if (!d.length) return; }
      else if (d.byteLength === 0 || d.length === 0) return;
      ws.send(d);
    };

    // State for streaming text + audio scheduling.
    // IMPORTANT: declared before `type()` uses them (fixes TDZ error).
    let next = 0, turn = 0, chain = Promise.resolve();
    let shown = '', words = [], idx = 0, heard = false, timer;
    const queue = new Set();

    // kecepatan teks = sisa durasi suara dibagi sisa huruf
    const type = () => {
      let wait = 0.08;
      const playing = queue.size > 0, remain = next - outCtx.currentTime;
      heard ||= playing;
      if (heard && idx < words.length && (!playing || idx < words.length - 1 || remain < 1)) {
        const word = words[idx++];
        const left = words.slice(idx).join(' ').length + word.length;
        wait = playing ? Math.min(0.6, Math.max(0.18, remain * (word.length + 1) / (left + 1))) : 0.25;
        addWord(word);
      }
      timer = setTimeout(type, wait * 1000);
    };
    type();
    const flush = () => { words = []; idx = 0; shown = ''; heard = false; turn++; queue.forEach(q => q.stop()); queue.clear(); next = 0; };
    let v;
    try {
      v = await vad.MicVAD.new({
        baseAssetPath: 'https://cdn.jsdelivr.net/npm/@ricky0123/vad-web@0.0.29/dist/',
        onnxWASMBasePath: 'https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/',
        onSpeechRealStart: () => { if (chat || modeEl.value === 'ptt') return; flush(); send(JSON.stringify({ barge: true })); },
        onSpeechEnd: a => {
          if (info.llm !== 'groq' || chat || modeEl.value === 'ptt') return;
          if (!a || a.length === 0) return;
          const pcm = new Int16Array(a.length);
          for (let i = 0; i < a.length; i++) pcm[i] = Math.max(-1, Math.min(1, a[i])) * 32767;
          send(pcm);
        },
      });
    } catch (e) { console.warn('VAD gagal:', e); if (info.llm !== 'gemini' && modeEl.value !== 'ptt') throw e; }
    // Mic sendiri: dipakai Gemini (dua mode) dan Groq (push to talk)
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    await inCtx.audioWorklet.addModule(URL.createObjectURL(new Blob([worklet], { type: 'text/javascript' })));
    const mic = new AudioWorkletNode(inCtx, 'mic');
    let holding = false, tail = 0, chunks = [];
    mic.port.onmessage = ({ data }) => {
      if (chat) return;
      const gemini = info.llm === 'gemini';
      if (modeEl.value !== 'ptt') { if (gemini) send(data); }
      else if (holding) { if (gemini) send(data); else chunks.push(...data); }
      // hening sebentar setelah Enter dilepas, supaya Gemini tahu giliranmu selesai
      else if (gemini && tail > 0) { tail--; send(new Int16Array(data.length)); }
    };
    inCtx.createMediaStreamSource(stream).connect(mic);
    const keys = new AbortController();
    const release = () => {
      if (!holding) return;
      holding = false; tail = 15; sub.textContent = 'Tahan Enter untuk ngomong.';
      if (info.llm !== 'gemini' && chunks.length) send(new Int16Array(chunks));
      chunks = [];
    };
    addEventListener('keydown', e => {
      if (e.key !== 'Enter' || chat || modeEl.value !== 'ptt' || ws?.readyState !== 1) return;
      e.preventDefault(); // biar Enter tidak menekan tombol yang sedang fokus
      if (e.repeat || holding) return;
      holding = true; chunks = []; flush(); send(JSON.stringify({ barge: true })); sub.textContent = 'Mendengarkan...';
    }, { signal: keys.signal });
    addEventListener('keyup', e => { if (e.key === 'Enter') release(); }, { signal: keys.signal });
    addEventListener('blur', release, { signal: keys.signal });
    ws = new WebSocket(`ws://${location.host}/ws?char=${info.id}`); ws.binaryType = 'arraybuffer';
    report = n => send(JSON.stringify({ anim: n }));
    socket = ws;
    v?.start();
    ws.onopen = () => { sendTranslate(); sub.textContent = chat ? '' : modeEl.value === 'ptt' ? 'Tahan Enter untuk ngomong.' : 'Ngomong aja.'; btn.hidden = true; $('hangup').hidden = false; $('connection').className = 'connection online'; $('connection').lastChild.textContent = 'Online'; play('sapa'); };
    hang = () => { ws.onmessage = null; ws.close(); };
    ws.onclose = () => { v?.destroy(); keys.abort(); stream.getTracks().forEach(x => x.stop()); clearTimeout(timer); btn.disabled = false; btn.hidden = false; $('hangup').hidden = true; flush(); clearWords(); inCtx.close(); outCtx.close(); $('connection').className = 'connection'; $('connection').lastChild.textContent = 'Offline'; };
    const enqueue = async (data, mine) => {
      if (!data || data.byteLength === 0) return;
      const pcm = Float32Array.from(new Int16Array(data, 0, data.byteLength >> 1), x => x / 32768);
      const buf = outCtx.createBuffer(1, pcm.length, 24000); buf.copyToChannel(pcm, 0);
      if (mine !== turn) return;
      const src = outCtx.createBufferSource(); src.buffer = buf; src.connect(analyser);
      next = Math.max(next, outCtx.currentTime); src.start(next); next += buf.duration;
      queue.add(src); src.onended = () => queue.delete(src);
    };
    ws.onmessage = ({ data }) => {
      if (typeof data !== 'string') { const mine = turn; chain = chain.then(() => enqueue(data, mine)).catch(console.error); return; }
      if (!data) return;
      let m;
      try { m = JSON.parse(data); } catch { return; }
      if (m.stop) flush();
      if (m.gesture) gesture(m.gesture);
      if (m.text) {
        // `!shown` guard handles the post-flush case where shown === '' (every
        // string .startsWith('') is true → old code skipped clearWords → pile-up).
        if (!shown || !m.text.startsWith(shown)) { endLine(); idx = 0; heard = !!m.late; }
        shown = m.text; words = m.text.split(/\s+/).filter(Boolean);
      }
      if (m.error) sub.textContent = 'Gagal: ' + m.error;
    };
  } catch (e) { console.error(e); sub.textContent = 'Gagal mulai: ' + e.message; btn.disabled = false; }
};

// ---- mode chat dan log ----
$('chatmode').onclick = () => {
  chat = !chat;
  document.body.classList.toggle('chat', chat);
  $('chatmode').textContent = chat ? 'Keluar dari mode chat' : 'Mode chat';
  $('panel').hidden = true;
  if (chat) { sub.textContent = ''; $('message').focus(); }
  else sub.textContent = modeEl.value === 'ptt' ? 'Tahan Enter untuk ngomong.' : '';
};
$('composer').onsubmit = async e => {
  e.preventDefault();
  const text = $('message').value.trim();
  if (!text) return;
  $('message').value = '';
  const chip = Object.assign(document.createElement('div'), { className: 'chip', textContent: text });
  document.body.append(chip);
  chip.animate([{ transform: 'translate(-50%, 0)' }, { transform: 'translate(40vw, -85vh) scale(0.05)' }], { duration: 650, easing: 'cubic-bezier(.6,-0.3,.7,1)' }).onfinish = () => chip.remove();
  if (socket?.readyState !== 1) $('call').click();
  for (let i = 0; i < 100 && socket?.readyState !== 1; i++) await new Promise(r => setTimeout(r, 100));
  if (socket?.readyState === 1) socket.send(JSON.stringify({ chat: text }));
  else sub.textContent = 'Belum tersambung.';
};
$('showlog').onclick = async () => {
  $('panel').hidden = true;
  if (!$('logpanel').hidden) { $('logpanel').hidden = true; return; }
  const turns = await (await fetch(`api/log?char=${info.id}`)).json();
  $('logpanel').replaceChildren(...turns.flatMap(t => [['me', t.user], ['her', t.bot]]).filter(x => x[1])
    .map(([who, text]) => Object.assign(document.createElement('p'), { className: who, textContent: text })));
  const close = Object.assign(document.createElement('button'), { type: 'button', className: 'close', textContent: '✕ Tutup log' });
  close.onclick = () => { $('logpanel').hidden = true; };
  $('logpanel').prepend(close);
  $('logpanel').hidden = false;
  $('logpanel').scrollTop = 1e9;
};
// menu dan Esc ikut menutup log
$('toggle').addEventListener('click', () => { $('logpanel').hidden = true; });
addEventListener('keydown', e => { if (e.key === 'Escape') { $('logpanel').hidden = true; $('panel').hidden = true; } });
