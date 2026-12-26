// Read-only lceda-pro invoke --code-file function body. No editor writes or file I/O.
const { project, pcb, tab, refs } = __CLI__.args
const text = value => typeof value === "string" && value.trim().length > 0
if (![project, pcb, tab].every(text) || !Array.isArray(refs) || !refs.length ||
    !refs.every(text) || new Set(refs).size !== refs.length) {
  throw Error("需要 project、pcb、tab 和不重复的 refs 位号列表")
}

async function checkTarget() {
  const p = await eda.dmt_Project.getCurrentProjectInfo()
  const d = await eda.dmt_SelectControl.getCurrentDocumentInfo()
  if (p?.uuid !== project || d?.parentProjectUuid !== project ||
      d?.documentType !== 3 || d?.uuid !== pcb || d?.tabId !== tab) {
    throw Error("工程、PCB 或标签页不匹配")
  }
}

function pose(obj) {
  const primitiveId = obj.getState_PrimitiveId()
  const x = obj.getState_X(), y = obj.getState_Y()
  const layer = obj.getState_Layer(), rotation = obj.getState_Rotation()
  if (!text(primitiveId) || ![x, y, rotation].every(Number.isFinite) ||
      !Number.isInteger(layer)) throw Error("图元位置、层或角度不可读")
  return { primitiveId, x, y, layer, rotation }
}

async function readParts() {
  const all = await eda.pcb_PrimitiveComponent.getAll()
  if (!Array.isArray(all) || !all.length) throw Error("无可读器件")
  const seen = new Set(), ids = new Set()
  const parts = all.map(c => {
    const designator = c.getState_Designator(), locked = c.getState_PrimitiveLock()
    const part = pose(c)
    if (!text(designator) || seen.has(designator) || ids.has(part.primitiveId) ||
        ![1, 2].includes(part.layer) || typeof locked !== "boolean") {
      throw Error("器件位号、ID、层或锁定状态无效 " + designator)
    }
    seen.add(designator)
    ids.add(part.primitiveId)
    return { ...part, designator, locked }
  })
  for (const ref of refs) if (!seen.has(ref)) throw Error("缺少器件 " + ref)
  return parts.sort((a, b) => a.designator < b.designator ? -1 : 1)
}

await checkTarget()
const initial = await readParts()
const components = []
for (const part of initial) {
  const { primitiveId: id, designator: ref } = part
  const box = await eda.pcb_Primitive.getPrimitivesBBox([id])
  if (!box || ![box.minX, box.minY, box.maxX, box.maxY].every(Number.isFinite) ||
      !(box.minX < box.maxX && box.minY < box.maxY)) {
    throw Error("器件外包框不可读 " + ref)
  }
  const { minX, minY, maxX, maxY } = box
  const row = { ...part, bbox: { minX, minY, maxX, maxY },
    availability: { bbox: "available", pads: "not_requested" } }
  if (refs.includes(ref)) {
    await checkTarget()
    const pins = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)
    if (!Array.isArray(pins) || !pins.length) throw Error("无器件焊盘 " + ref)
    row.pads = pins.map(p => {
      const number = p.getState_PadNumber(), net = p.getState_Net()
      if (p.getState_ParentComponentPrimitiveId() !== id ||
          !(text(number) || Number.isInteger(number)) || typeof net !== "string") {
        throw Error("焊盘归属、编号或网名不可读 " + ref)
      }
      return { ...pose(p), padNumber: String(number), net }
    })
    row.availability.pads = "available"
  }
  components.push(row)
}
await checkTarget()
if (JSON.stringify(initial) !== JSON.stringify(await readParts())) {
  throw Error("采集过程中器件列表或姿态发生变化")
}
await checkTarget()
return {
  format: "easyeda-pcb-craft/placement-v1", units: "mil", y: "up",
  capture: { projectUuid: project, documentUuid: pcb, documentType: "pcb",
    tabId: tab, identityVerified: true, requestedRefs: refs },
  componentsAvailability: "available", components,
  partial: ["仅含器件姿态、外包框和指定器件焊盘的定位数据。",
    "未采集焊盘铜形、板框、走线、孔、铺铜、规则或禁布区。分次读取不保证原子性。"]
}
