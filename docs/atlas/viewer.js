'use strict'

const byId = id => document.getElementById(id)
const tabs = [...document.querySelectorAll('nav button')]
const area = byId('canvas')
const picture = byId('image')
const topics = [
  ['先确定交付终点。验收失败要复现并回归，线上异常要核对恢复版本。', 'product-delivery/SKILL.md'],
  ['先找现有能力。按变化原因拆分模块，检查共享依赖方向、注释和真实迁移对象。', 'product-delivery/references/engineering-standards.md'],
  ['沿每个关键风险选测试。区分模拟和真实环境，并核验断言能否发现故障。', 'quality-verification/SKILL.md'],
  ['按交付物分流。推送前检查自动发布，发布后从真实入口核对版本和用户任务。', 'release-and-verify/SKILL.md'],
  ['确认新旧协议的权威来源、存量用户和数据。保留回退点，再清理已退出的实现。', 'product-delivery/references/change-impact.md'],
  ['保留本地证据与反例。把长期规则、可复用步骤、项目事实和一次性要求分开处理。', '../docs/learning.md'],
  ['看清本轮交到哪里。缺证据先验证，正式发布后从真实入口核对业务，再决定下一版。', '../docs/stages.md'],
  ['从链接和需求进入。读规则、问关键问题、实测与修复。中断后先对账，再做仍缺的部分。', '../START_HERE.md']
]
let scale = 1
let mode = 'width'
let drag = null

/** 按原图尺寸缩放，手动调整时尽量保留视口中央的位置。 */
function zoom(target, reset = false) {
  if (!picture.naturalWidth || !picture.complete) return
  const padding = 2 * parseFloat(getComputedStyle(area).paddingLeft)
  const availableWidth = area.clientWidth - padding
  const availableHeight = area.clientHeight - padding
  const old = picture.getBoundingClientRect()
  const viewport = area.getBoundingClientRect()
  const x = (viewport.left + area.clientWidth / 2 - old.left) / old.width
  const y = (viewport.top + area.clientHeight / 2 - old.top) / old.height
  mode = typeof target === 'string' ? target : 'manual'
  const width = availableWidth / picture.naturalWidth
  if (target === 'fit') scale = Math.min(width, availableHeight / picture.naturalHeight)
  else if (target === 'width') scale = width
  else scale = target
  scale = Math.max(0.06, Math.min(scale, 4))
  picture.style.width = Math.floor(scale * picture.naturalWidth) + 'px'
  byId('actual').textContent = Math.round(scale * 100) + '%'
  area.scrollLeft = reset ? 0 : x * picture.clientWidth - availableWidth / 2
  area.scrollTop = reset ? 0 : y * picture.clientHeight - availableHeight / 2
}

/** 仅加载清单中的本地图表，地址栏锚点可直达相应图表。 */
function show() {
  const index = Math.max(0, tabs.findIndex(tab => tab.dataset.chart === location.hash.slice(1)))
  const current = tabs[index]
  tabs.forEach(tab => tab.setAttribute('aria-pressed', String(tab === current)))
  const title = current.lastChild.textContent
  const base = '../diagrams/' + current.dataset.chart
  byId('title').textContent = title
  byId('hint').textContent = topics[index][0]
  byId('skill').href = '../../skills/' + topics[index][1]
  byId('number').textContent = '0' + (index + 1) + ' / ' + String(tabs.length).padStart(2, '0')
  byId('source').href = base + '.svg'
  byId('mermaid').href = base + '.mmd'
  picture.alt = title
  picture.onload = () => zoom('width', true)
  picture.src = base + '.svg'
  current.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}
tabs.forEach(tab => tab.addEventListener('click', () => { location.hash = tab.dataset.chart }))
byId('fit').onclick = () => zoom('fit', true)
byId('width').onclick = () => zoom('width', true)
byId('actual').onclick = () => zoom(1)
byId('smaller').onclick = () => zoom(scale / 1.25)
byId('larger').onclick = () => zoom(scale * 1.25)
window.addEventListener('hashchange', show)
window.addEventListener('resize', () => { if (mode !== 'manual') zoom(mode) })
document.addEventListener('keydown', event => {
  if (event.ctrlKey || event.altKey || event.metaKey) return
  if (/^[1-8]$/.test(event.key)) tabs[Number(event.key) - 1].click()
  if (event.key === '+' || event.key === '=') zoom(scale * 1.25)
  if (event.key === '-') zoom(scale / 1.25)
})
area.addEventListener('pointerdown', e => {
  if (e.pointerType === 'touch' || e.button !== 0) return
  drag = { x: e.clientX + area.scrollLeft, y: e.clientY + area.scrollTop }
  area.setPointerCapture(e.pointerId)
  area.classList.add('dragging')
})
area.addEventListener('pointermove', e => {
  if (!drag) return
  area.scrollLeft = drag.x - e.clientX
  area.scrollTop = drag.y - e.clientY
})
area.addEventListener('lostpointercapture', () => {
  drag = null
  area.classList.remove('dragging')
})
show()
