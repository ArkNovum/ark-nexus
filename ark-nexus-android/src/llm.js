import { Filesystem, Directory } from '@capacitor/filesystem';
import { initLlama, releaseAllLlama } from 'llama-cpp-capacitor';
const dir = Directory.Data, P = f => 'models/' + f;
let ctx = null;
window.LLM = {
  get ctx() { return ctx; },
  async has(f) { try { return (await Filesystem.stat({ path: P(f), directory: dir })).size > 1e6; } catch (e) { return false; } },
  async download(url, f, cb) {
    try { await Filesystem.deleteFile({ path: P(f) + '.part', directory: dir }); } catch (e) {}
    const h = await Filesystem.addListener('progress', e => { if (e.url === url && e.contentLength > 0) cb(e.bytes / e.contentLength); });
    try {
      await Filesystem.downloadFile({ url, path: P(f) + '.part', directory: dir, progress: true, recursive: true });
      await Filesystem.rename({ from: P(f) + '.part', to: P(f), directory: dir, toDirectory: dir });
    } finally { h.remove(); }
  },
  async load(f) {
    await this.unload();
    const { uri } = await Filesystem.getUri({ path: P(f), directory: dir });
    const th = Math.max(2, Math.min(6, (navigator.hardwareConcurrency || 4) - 2));
    ctx = await initLlama({ model: uri, n_ctx: 2048, n_threads: th, n_gpu_layers: 0, use_mlock: false });
    return ctx;
  },
  async unload() { if (ctx) { try { await releaseAllLlama(); } catch (e) {} ctx = null; } },
  async remove(f) { await this.unload(); await Filesystem.deleteFile({ path: P(f), directory: dir }); },
  async save(name, text) {
    for (const d of [Directory.Documents, Directory.External]) {
      try { const r = await Filesystem.writeFile({ path: 'ARK-NEXUS/' + name, data: text, directory: d, encoding: 'utf8', recursive: true }); return r.uri; } catch (e) {}
    }
    throw new Error('No se pudo guardar el archivo');
  }
};
