/**
 * Gateway · sidecar WhatsApp (Baileys).
 *
 * Fino de propósito: mantém o socket, envia, baixa mídia e repassa o que chega.
 * Quem decide (token, ACL de chats e arquivos, limites, auditoria, webhooks) é o núcleo Python (:3050).
 *
 * Endpoints compatíveis com a ponte antiga do Falador (mesma porta 3051, mesmo JSON):
 *   GET /status · GET /groups · POST /set-target · POST /send-text · /send-video · /send-document
 * Endpoints internos (header X-Internal-Token), usados só pelo núcleo: /internal/*
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import makeWASocket, {
  useMultiFileAuthState, DisconnectReason, fetchLatestBaileysVersion, Browsers, downloadMediaMessage
} from '@whiskeysockets/baileys';
import QRCode from 'qrcode';
import pino from 'pino';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..', '..');

// .env do Gateway (mesmo arquivo do núcleo)
const envPath = path.join(ROOT, '.env');
if (fs.existsSync(envPath)) {
  for (const raw of fs.readFileSync(envPath, 'utf-8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#') || !line.includes('=')) continue;
    const i = line.indexOf('=');
    const k = line.slice(0, i).trim();
    if (!process.env[k]) process.env[k] = line.slice(i + 1).trim().replace(/^['"]|['"]$/g, '');
  }
}

const HOST = '127.0.0.1';
const PORT = parseInt(process.env.WA_PORT || '3051', 10);
const CORE = (process.env.GATEWAY_CORE_URL || `http://127.0.0.1:${process.env.GATEWAY_PORT || 3050}`).replace(/\/$/, '');
const INTERNAL = process.env.INTERNAL_TOKEN || '';
const ADMIN = process.env.ADMIN_TOKEN || '';
const DATA = path.resolve(ROOT, process.env.GATEWAY_DATA_DIR || 'data');
const AUTH_DIR = path.resolve(process.env.WA_AUTH_DIR || path.join(DATA, 'whatsapp_auth'));
const MEDIA_DIR = path.join(DATA, 'media');
const SPOOL = path.join(DATA, 'wa_inbound_spool.jsonl');
const MEDIA_MAX_MB = Number(process.env.MEDIA_MAX_MB || 200);
if (!INTERNAL) { console.error('INTERNAL_TOKEN ausente no .env'); process.exit(1); }
fs.mkdirSync(AUTH_DIR, { recursive: true });
fs.mkdirSync(MEDIA_DIR, { recursive: true });

const logger = pino({ level: process.env.WA_LOG_LEVEL || 'silent' });
const log = (...a) => console.log(new Date().toISOString(), '[wa]', ...a);

let sock = null;
let status = 'starting';
let qrDataUrl = null;
let selfJid = null;
let selfLid = null;
let selfName = null;
let lastError = null;
let qrAnnounced = false;
let groupsCache = [];
let groupsAt = 0;
const recent = new Map(); // id -> mensagem recebida (para citar)

// ---------- núcleo ----------
async function core(method, p, body, timeoutMs = 15000) {
  const r = await fetch(`${CORE}${p}`, {
    method, headers: { 'Content-Type': 'application/json', 'X-Internal-Token': INTERNAL },
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(timeoutMs)
  });
  let data = {};
  try { data = await r.json(); } catch {}
  return { status: r.status, data };
}

function coreEvent(event, error) {
  core('POST', '/internal/whatsapp/event', { event, error }).catch(() => {});
}

// Repasse do que chega: se o núcleo estiver fora, guarda em arquivo e tenta de novo
let flushing = false;
async function forwardInbound(type, messages) {
  const payload = { type, messages, self_jid: selfJid, self_lid: selfLid };
  try {
    const r = await core('POST', '/internal/whatsapp/inbound', payload, 20000);
    if (r.status !== 200) throw new Error(`core ${r.status}`);
  } catch (e) {
    fs.appendFileSync(SPOOL, JSON.stringify(payload) + '\n');
    log('núcleo indisponível; mensagem guardada no spool:', e.message);
  }
}
async function flushSpool() {
  if (flushing || !fs.existsSync(SPOOL)) return;
  flushing = true;
  try {
    const lines = fs.readFileSync(SPOOL, 'utf-8').split('\n').filter(Boolean);
    const keep = [];
    for (const l of lines) {
      try {
        const r = await core('POST', '/internal/whatsapp/inbound', JSON.parse(l), 20000);
        if (r.status !== 200) keep.push(l);
      } catch { keep.push(l); }
    }
    if (keep.length) fs.writeFileSync(SPOOL, keep.join('\n') + '\n'); else fs.rmSync(SPOOL, { force: true });
  } finally { flushing = false; }
}
setInterval(flushSpool, 15000);

// ---------- socket ----------
async function start() {
  try {
    const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
    let version = [2, 3000, 1015901307];
    try { const v = await fetchLatestBaileysVersion(); if (v?.version) version = v.version; } catch {}
    sock = makeWASocket({
      version, logger, auth: state, printQRInTerminal: false, browser: Browsers.macOS('Desktop'),
      syncFullHistory: false, markOnlineOnConnect: false
    });
    sock.ev.on('creds.update', saveCreds);
    sock.ev.on('connection.update', async ({ connection, lastDisconnect, qr }) => {
      if (qr) {
        status = 'qr_ready';
        qrDataUrl = await QRCode.toDataURL(qr, { width: 320, margin: 2 });
        if (!qrAnnounced) {           // o QR troca a cada ~20 s; avisa o núcleo uma vez só
          qrAnnounced = true;
          log('QR pronto: abra o painel do Gateway (aba WhatsApp)');
          coreEvent('qr_required');
        }
      }
      if (connection === 'open') {
        status = 'connected'; qrDataUrl = null; lastError = null; qrAnnounced = false;
        const raw = sock.user?.id || '';
        const phone = raw.split(':')[0].split('@')[0];
        selfJid = phone ? `${phone}@s.whatsapp.net` : raw;
        selfLid = sock.user?.lid ? sock.user.lid.split(':')[0].split('@')[0] + '@lid' : null;
        selfName = sock.user?.name || sock.user?.verifiedName || phone;
        log(`conectado: ${selfName} (${selfJid})`);
        coreEvent('session_connected');
        flushSpool();
      }
      if (connection === 'close') {
        const code = lastDisconnect?.error?.output?.statusCode;
        lastError = lastDisconnect?.error?.message || `código ${code}`;
        log(`conexão fechada (${lastError})`);
        if (code === DisconnectReason.loggedOut) {
          status = 'disconnected'; selfJid = null; selfLid = null; selfName = null;
          coreEvent('session_lost', 'loggedOut: sessão removida do celular; novo QR necessário');
          fs.rmSync(AUTH_DIR, { recursive: true, force: true });
          fs.mkdirSync(AUTH_DIR, { recursive: true });
          setTimeout(start, 2000);
        } else {
          if (status === 'connected') coreEvent('session_lost', lastError);
          status = 'starting';
          setTimeout(start, 4000);
        }
      }
    });
    sock.ev.on('messages.upsert', ({ messages, type }) => {
      for (const m of messages || []) {
        if (m?.key?.id) {
          recent.set(m.key.id, m);
          if (recent.size > 1000) recent.delete(recent.keys().next().value);
        }
      }
      forwardInbound(type, messages || []);
    });
  } catch (e) {
    lastError = e.message;
    log('erro ao iniciar socket:', e);
    setTimeout(start, 5000);
  }
}

// ---------- envio ----------
function htmlToWa(t) {
  return String(t || '')
    .replace(/<(b|strong)>(.*?)<\/\1>/gis, '*$2*').replace(/<(i|em)>(.*?)<\/\1>/gis, '_$2_')
    .replace(/<code>(.*?)<\/code>/gis, '`$1`').replace(/<[^>]+>/g, '');
}

function probe(p) {
  return new Promise((res) => execFile('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries',
    'stream=width,height', '-of', 'csv=p=0:s=x', p], { timeout: 30000 }, (err, out) => {
    const m = !err && /^(\d+)x(\d+)/.exec(String(out).trim());
    res(m ? { width: Number(m[1]), height: Number(m[2]) } : {});
  }));
}

function quotedFor(id, to) {
  if (!id) return undefined;
  return recent.get(id) || { key: { id, remoteJid: to, fromMe: false }, message: { conversation: '' } };
}

async function doSend(kind, to, b) {
  const opts = b.quoted_id ? { quoted: quotedFor(b.quoted_id, to) } : undefined;
  let content; let bytes = 0;
  if (kind === 'text') {
    const text = htmlToWa(b.text);
    if (!text) throw Object.assign(new Error('Texto vazio.'), { http: 400 });
    content = { text };
  } else if (kind === 'video') {
    const p = b.video_path;
    if (!p || !fs.existsSync(p)) throw Object.assign(new Error(`Arquivo de vídeo não encontrado: ${p}`), { http: 400 });
    const buf = fs.readFileSync(p); bytes = buf.length;
    const caption = htmlToWa(b.caption || `🎬 ${path.basename(p)}`);
    if (bytes / 1048576 > 62 || b.as_document === true) {
      content = { document: buf, mimetype: 'video/mp4', fileName: path.basename(p), caption };
    } else {
      const dims = (Number(b.width) > 0 && Number(b.height) > 0) ? { width: Number(b.width), height: Number(b.height) } : await probe(p);
      content = { video: buf, mimetype: 'video/mp4', ...dims, caption };
    }
  } else if (kind === 'document') {
    const p = b.file_path;
    if (!p || !fs.existsSync(p)) throw Object.assign(new Error(`Arquivo não encontrado: ${p}`), { http: 400 });
    const buf = fs.readFileSync(p); bytes = buf.length;
    content = { document: buf, fileName: b.filename || path.basename(p), mimetype: b.mimetype || 'application/octet-stream',
      caption: htmlToWa(b.caption || '') };
  } else {
    throw Object.assign(new Error(`tipo desconhecido: ${kind}`), { http: 400 });
  }
  const msg = await sock.sendMessage(to, content, opts);
  return { message_id: msg?.key?.id, bytes };
}

// ---------- HTTP ----------
function readBody(req) {
  return new Promise((res, rej) => {
    let s = '';
    req.on('data', (c) => { s += c; if (s.length > 10 * 1024 * 1024) rej(new Error('Payload too large')); });
    req.on('end', () => { try { res(s ? JSON.parse(s) : {}); } catch (e) { rej(e); } });
    req.on('error', rej);
  });
}
function json(res, code, data) {
  res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(data));
}
const bearer = (req) => (req.headers.authorization || '').replace(/^Bearer\s+/i, '').trim();
const isInternal = (req) => INTERNAL && req.headers['x-internal-token'] === INTERNAL;
const connected = () => status === 'connected' && sock;

function statusPayload(withQr) {
  return {
    connected: status === 'connected', status, self_jid: selfJid, self_lid: selfLid, user_name: selfName,
    qr_available: Boolean(qrDataUrl), qr_data_url: withQr ? qrDataUrl : null, last_error: lastError,
    panel: `${CORE}/#whatsapp`
  };
}

async function groups(refresh) {
  if (!groupsCache.length || refresh || Date.now() - groupsAt > 10 * 60 * 1000) {
    const g = await sock.groupFetchAllParticipating();
    groupsCache = Object.values(g).map((x) => ({ id: x.id, subject: x.subject || x.id, participants_count: x.participants?.length || 0 }))
      .sort((a, b) => a.subject.localeCompare(b.subject, 'pt-BR'));
    groupsAt = Date.now();
  }
  return groupsCache;
}

// Envio pela API compatível: autoriza no núcleo, envia, reporta.
async function compatSend(req, res, kind) {
  if (!connected()) return json(res, 503, { ok: false, error: `WhatsApp não conectado (status=${status}).` });
  const b = await readBody(req);
  const token = bearer(req);
  const auth = await core('POST', '/internal/whatsapp/authorize', {
    token, action: kind, to: b.to, file_path: kind === 'video' ? (b.video_path || '') : (kind === 'document' ? (b.file_path || '') : null),
    self_jid: selfJid, self_lid: selfLid, client_ref: b.client_ref
  });
  if (auth.status !== 200) return json(res, auth.status, auth.data);
  if (auth.data.duplicate) return json(res, 200, { ok: true, duplicate: true, ...auth.data.previous });
  const t0 = Date.now();
  try {
    const r = await doSend(kind, auth.data.to, b);
    core('POST', '/internal/whatsapp/sent', { app: auth.data.app, action: kind, to: auth.data.to, message_id: r.message_id,
      ok: true, bytes: r.bytes, latency_ms: Date.now() - t0, client_ref: b.client_ref }).catch(() => {});
    const out = { ok: true, message_id: r.message_id, to: auth.data.to };
    if (r.bytes) out.size_mb = Number((r.bytes / 1048576).toFixed(2));
    return json(res, 200, out);
  } catch (e) {
    core('POST', '/internal/whatsapp/sent', { app: auth.data.app, action: kind, to: auth.data.to, ok: false,
      error: e.message, latency_ms: Date.now() - t0 }).catch(() => {});
    return json(res, e.http || 500, { ok: false, error: e.message });
  }
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${HOST}:${PORT}`);
  const p = url.pathname;
  try {
    // ----- compatível -----
    if (req.method === 'GET' && p === '/status') {
      const withQr = Boolean(ADMIN) && bearer(req) === ADMIN;
      const dt = await core('GET', `/internal/whatsapp/default-target?token=${encodeURIComponent(bearer(req))}`).catch(() => ({ data: {} }));
      const target = dt.data?.jid || selfJid;
      return json(res, 200, { ...statusPayload(withQr), default_target: target,
        default_target_name: dt.data?.name || (target === selfJid ? 'Você mesmo (Pessoal)' : target) });
    }
    if (req.method === 'GET' && p === '/groups') {
      if (!connected()) return json(res, 400, { ok: false, error: 'WhatsApp não está conectado.' });
      const all = await groups(url.searchParams.get('refresh') === '1');
      const r = await core('POST', '/internal/whatsapp/filter-groups', { token: bearer(req), groups: all,
        self_jid: selfJid, self_lid: selfLid });
      return json(res, r.status, r.data);
    }
    if (req.method === 'POST' && p === '/set-target') {
      const b = await readBody(req);
      const r = await core('POST', '/internal/whatsapp/set-target', { token: bearer(req), jid: b.jid, name: b.name,
        self_jid: selfJid, self_lid: selfLid });
      if (r.status !== 200) return json(res, r.status, r.data);
      return json(res, 200, { ok: true, default_target: r.data.jid || selfJid, default_target_name: b.name || 'Você mesmo (Pessoal)' });
    }
    if (req.method === 'POST' && p === '/send-text') return compatSend(req, res, 'text');
    if (req.method === 'POST' && p === '/send-video') return compatSend(req, res, 'video');
    if (req.method === 'POST' && p === '/send-document') return compatSend(req, res, 'document');
    if (req.method === 'GET' && (p === '/' || p === '/qr')) {
      res.writeHead(302, { Location: `${CORE}/#whatsapp` });
      return res.end();
    }

    // ----- interno -----
    if (p.startsWith('/internal/')) {
      if (!isInternal(req)) return json(res, 401, { ok: false, error: 'token interno inválido' });
      if (req.method === 'GET' && p === '/internal/status') return json(res, 200, statusPayload(true));
      if (!connected()) return json(res, 503, { ok: false, error: `WhatsApp não conectado (status=${status})` });
      if (req.method === 'GET' && p === '/internal/groups') {
        return json(res, 200, { ok: true, groups: await groups(url.searchParams.get('refresh') === '1') });
      }
      if (req.method === 'POST' && p === '/internal/send') {
        const b = await readBody(req);
        try {
          const r = await doSend(b.kind, b.to, b);
          return json(res, 200, { ok: true, message_id: r.message_id, to: b.to, bytes: r.bytes,
            size_mb: r.bytes ? Number((r.bytes / 1048576).toFixed(2)) : undefined });
        } catch (e) { return json(res, e.http || 500, { ok: false, error: e.message }); }
      }
      if (req.method === 'POST' && p === '/internal/media/download') {
        const b = await readBody(req);
        const raw = b.raw;
        const buf = await downloadMediaMessage(raw, 'buffer', {}, { logger, reuploadRequest: sock.updateMediaMessage });
        const mb = buf.length / 1048576;
        if (mb > MEDIA_MAX_MB) return json(res, 413, { ok: false, error: `mídia com ${mb.toFixed(1)} MB (máx ${MEDIA_MAX_MB})` });
        const m = raw.message || {};
        const inner = m.videoMessage || m.imageMessage || m.documentMessage || m.audioMessage || m.stickerMessage || {};
        const mimetype = inner.mimetype || 'application/octet-stream';
        const ext = (inner.fileName && path.extname(inner.fileName)) || '.' + (mimetype.split('/')[1] || 'bin').split(';')[0];
        const safeApp = String(b.app || 'x').replace(/[^a-z0-9_-]/gi, '');
        const dir = path.join(MEDIA_DIR, safeApp);
        fs.mkdirSync(dir, { recursive: true });
        const out = path.join(dir, `${String(raw.key.id).replace(/[^A-Za-z0-9_-]/g, '')}${ext}`);
        fs.writeFileSync(out, buf);
        return json(res, 200, { ok: true, path: out, mimetype, size_mb: Number(mb.toFixed(2)) });
      }
      if (req.method === 'GET' && p === '/internal/invite-info') {
        const code = (url.searchParams.get('invite') || '').split('/').pop().split('?')[0];
        const g = await sock.groupGetInviteInfo(code);
        return json(res, 200, { ok: true, jid: g.id, subject: g.subject, size: g.size, owner: g.owner });
      }
      if (req.method === 'POST' && p === '/internal/join-group') {
        const b = await readBody(req);
        const code = String(b.invite || '').split('/').pop().split('?')[0];
        const jid = await sock.groupAcceptInvite(code);
        groupsAt = 0;
        return json(res, 200, { ok: true, jid });
      }
      if (req.method === 'POST' && p === '/internal/group-create') {
        const b = await readBody(req);
        const g = await sock.groupCreate(b.subject || 'Gateway · Admin', b.participants || []);
        groupsAt = 0;
        return json(res, 200, { ok: true, jid: g.id, subject: g.subject });
      }
    }
    return json(res, 404, { error: 'Not found' });
  } catch (e) {
    log('erro', p, e?.message);
    return json(res, 500, { ok: false, error: e?.message || String(e) });
  }
});

server.on('error', (err) => {
  console.error(`falha ao abrir ${HOST}:${PORT}:`, err.message);
  process.exit(1);
});
server.listen(PORT, HOST, () => {
  log(`sidecar em http://${HOST}:${PORT} · núcleo ${CORE} · sessão ${AUTH_DIR}`);
  if (process.env.WA_NO_SOCKET !== '1') start();
});
