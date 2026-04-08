import { mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const currentDir = dirname(fileURLToPath(import.meta.url));
const projectRoot = resolve(currentDir, '..');

const sharedOptions = {
  bundle: true,
  format: 'esm',
  minify: true,
  platform: 'node',
  sourcemap: false,
  target: 'node20',
  logLevel: 'info',
};

/**
 * 执行单个入口点打包。
 *
 * Args:
 * entryPoint: 源码入口。
 * outputFile: 输出文件。
 * external: 需要排除的外部依赖。
 *
 * Returns:
 * 返回打包 Promise。
 */
async function bundleEntry(entryPoint, outputFile, external = []) {
  const fullOutputFile = resolve(projectRoot, outputFile);
  await mkdir(dirname(fullOutputFile), { recursive: true });
  await build({
    ...sharedOptions,
    absWorkingDir: projectRoot,
    entryPoints: [entryPoint],
    outfile: outputFile,
    external,
  });
}

await Promise.all([
  bundleEntry('src/extension.ts', 'dist/extension.js', ['vscode']),
  bundleEntry('src/mcp/serverMain.ts', 'dist/mcp/serverMain.js'),
]);