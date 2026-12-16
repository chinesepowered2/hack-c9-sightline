import { afterEach, describe, expect, it, vi } from 'vitest';
import { clearLoaderCaches, loadManifest, loadTeamMapBundle } from '../src/data/loaders';
import type { Manifest } from '../src/data/types';
import { SYNTHETIC_MANIFEST, SYNTHETIC_TEAM_MAP } from './fixtures/synthetic';

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

async function gzipResponse(body: unknown): Promise<Response> {
  const stream = new Blob([JSON.stringify(body)]).stream().pipeThrough(new CompressionStream('gzip'));
  const buf = await new Response(stream).arrayBuffer();
  return new Response(buf, { status: 200 });
}

function stubFetch(manifest: Manifest, dataResponder: (url: string) => Response | Promise<Response>): string[] {
  const seen: string[] = [];
  vi.stubGlobal('fetch', (input: RequestInfo | URL) => {
    const url = String(input);
    seen.push(url);
    if (url.endsWith('manifest.json')) {
      return Promise.resolve(jsonResponse(manifest));
    }
    return Promise.resolve(dataResponder(url));
  });
  return seen;
}

afterEach(() => {
  vi.unstubAllGlobals();
  clearLoaderCaches();
});

describe('data loaders with gzipped exports', () => {
  it('appends .gz when the manifest declares gzip and decompresses the payload', async () => {
    const seen = stubFetch(SYNTHETIC_MANIFEST, (url) => {
      expect(url.endsWith('teams/52324/maps/haven.json.gz')).toBe(true);
      return gzipResponse(SYNTHETIC_TEAM_MAP);
    });
    const manifest = await loadManifest();
    expect(manifest.compression).toBe('gzip');
    const bundle = await loadTeamMapBundle('52324', 'haven');
    expect(bundle.team_id).toBe('52324');
    expect(bundle.ability_margins['alarmbot|defender|landing']?.n_rounds).toBe(14);
    expect(seen.some((u) => u.endsWith('haven.json.gz'))).toBe(true);
  });

  it('parses already-decoded responses served at .gz paths (host forced Content-Encoding)', async () => {
    stubFetch(SYNTHETIC_MANIFEST, (url) => {
      expect(url.endsWith('haven.json.gz')).toBe(true);
      return jsonResponse(SYNTHETIC_TEAM_MAP);
    });
    const bundle = await loadTeamMapBundle('52324', 'haven');
    expect(bundle.map).toBe('haven');
  });

  it('keeps plain .json support when the manifest declares no compression', async () => {
    const plainManifest: Manifest = { ...SYNTHETIC_MANIFEST, compression: 'none' };
    stubFetch(plainManifest, (url) => {
      expect(url.endsWith('teams/52324/maps/haven.json')).toBe(true);
      return jsonResponse(SYNTHETIC_TEAM_MAP);
    });
    const bundle = await loadTeamMapBundle('52324', 'haven');
    expect(bundle.team_name).toBe('FlyQuest Red');
  });
});