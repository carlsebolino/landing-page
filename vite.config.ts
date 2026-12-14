import { defineConfig, type Plugin } from 'vite';
import { resolve } from 'node:path';

function versionMarkerPlugin(): Plugin {
  return {
    name: 'version-marker',
    apply: 'build',
    generateBundle() {
      const marker = {
        schemaVersion: 1,
        sourceVersion: process.env.BUILD_SOURCEVERSION ?? 'local-development',
        buildRunId: process.env.BUILD_BUILDID ?? 'local-development',
        builtAt: process.env.BUILD_QUEUEDTIME ?? 'local-development',
      };

      this.emitFile({
        type: 'asset',
        fileName: 'version.json',
        source: `${JSON.stringify(marker, undefined, 2)}\n`,
      });
    },
  };
}

export default defineConfig({
  appType: 'mpa',
  plugins: [versionMarkerPlugin()],
  build: {
    target: 'es2022',
    rolldownOptions: {
      input: {
        index: resolve(import.meta.dirname, 'index.html'),
        contribute: resolve(import.meta.dirname, 'Contribute.dc.html'),
        progress: resolve(import.meta.dirname, 'Progress.dc.html'),
        story: resolve(import.meta.dirname, 'Story.dc.html'),
        voices: resolve(import.meta.dirname, 'Voices.dc.html'),
      },
    },
  },
});
