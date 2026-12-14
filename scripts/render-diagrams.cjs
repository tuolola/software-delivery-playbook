// Optional maintainer utility. No website or diagram source is sent to a service.
const fs = require('node:fs/promises')
const path = require('node:path')
const { createRequire } = require('node:module')
const { createHash } = require('node:crypto')

const root = path.resolve(__dirname, '..')
const directory = path.join(root, 'docs', 'diagrams')
const local = createRequire(path.resolve(process.env.RENDER_DEPS || root, 'package.json'))
const mermaid = path.join(path.dirname(local.resolve('mermaid')), 'mermaid.min.js')
const { chromium } = local('playwright-core')

/** 解析原始 Mermaid，并导出离线可放大的纯 SVG。 */
async function main() {
  const selection = new Set(process.argv.slice(2))
  const files = (await fs.readdir(directory)).filter(f =>
    f.endsWith('.mmd') && (!selection.size || selection.has(path.basename(f, '.mmd')))).sort()
  if (!files.length || (selection.size && files.length !== selection.size)) {
    throw new Error('请选择已存在的图名，例如 07-vibe-delivery')
  }
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
  try {
    const page = await browser.newPage({ viewport: { width: 1600, height: 900 } })
    await page.route('**/*', route => route.abort())
    await page.setContent('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><body></body></html>')
    await page.addScriptTag({ path: mermaid })
    await page.evaluate(() => {
      window.mermaid.initialize({
        startOnLoad: false, securityLevel: 'strict', theme: 'base', htmlLabels: false,
        deterministicIds: true, deterministicIDSeed: 'playbook',
        fontFamily: 'Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif',
        themeVariables: {
          fontSize: '16px', lineColor: '#536b83', clusterBkg: '#f6f9fd', clusterBorder: '#b9cce2',
          edgeLabelBackground: '#ffffff', textColor: '#102643', primaryTextColor: '#102643'
        },
        flowchart: {
          useMaxWidth: false, htmlLabels: false, curve: 'basis', nodeSpacing: 29,
          rankSpacing: 44, diagramPadding: 22, wrappingWidth: 300
        }
      })
    })
    for (const file of files) {
      const text = (await fs.readFile(path.join(directory, file), 'utf8')).replaceAll('\r\n', '\n')
      const checksum = createHash('sha256').update(text).digest('hex')
      const id = 'flow' + file.slice(0, 2)
      const result = await page.evaluate(async ({ text, id, checksum }) => {
        const parsed = await window.mermaid.parse(text)
        if (!parsed) throw new Error('Invalid Mermaid source')
        const { svg } = await window.mermaid.render(id, text)
        document.body.innerHTML = svg
        const chart = document.querySelector('svg')
        chart.style.backgroundColor = 'white'
        chart.setAttribute('data-source-sha256', checksum)
        if (chart.querySelector('script, foreignObject, image, a')) throw new Error('Unexpected SVG content')
        const box = chart.viewBox.baseVal
        const nodes = chart.querySelectorAll('.node').length
        const edges = chart.querySelectorAll('.edgePaths path').length
        if (!nodes || !edges || !box.width || !box.height) throw new Error('Empty diagram')
        return { svg: new XMLSerializer().serializeToString(chart), nodes, edges,
                 width: Math.ceil(box.width), height: Math.ceil(box.height) }
      }, { text, id, checksum })
      const { svg, ...stats } = result
      await fs.writeFile(path.join(directory, file.replace(/\.mmd$/, '.svg')), svg + '\n')
      console.log(file, stats)
      if (process.env.PREVIEW_DIR) {
        await page.locator('svg').screenshot({ path: path.join(process.env.PREVIEW_DIR, file + '.png') })
      }
    }
  } finally {
    await browser.close()
  }
}

main().catch(error => { console.error(error); process.exitCode = 1 })
