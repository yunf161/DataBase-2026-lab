// PNG 从原生 SVG 渲染。依赖：Node.js 和 sharp（可通过 NODE_PATH 指定已安装位置）。
const fs = require('fs');
const path = require('path');
const sharp = require('sharp');
const code = path.resolve(__dirname, '..', '..');
const root = path.basename(code) === 'code' && fs.existsSync(path.join(code, '..', 'coursework'))
  ? path.dirname(code) : code;
const design = path.join(root, 'coursework', 'phase2', 'design');
(async () => {
  for (const [directory, stem] of [
    ['er', 'week5-er'],
    ['normalization', 'week6-er'],
    ['application', 'app-er'],
  ]) {
    const base = path.join(design, directory, stem);
    await sharp(fs.readFileSync(base + '.svg')).png().toFile(base + '.png');
    console.log('Rendered ' + base + '.png');
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
