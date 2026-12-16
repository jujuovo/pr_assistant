// 审核结论的展示口径：三级审核上线后，同一句"退回"可能来自一级审核员、二级审核员
// 或教师终审，同一条材料事件也可能只是学生自己的操作。这里把"谁做的 + 做了什么"
// 收敛成一个中文标签，避免各页面各写一套。

export const REVIEWER_ROLE_LABELS = {
  reviewer_level1: '一级审核员',
  reviewer_level2: '二级审核员',
  teacher: '教师',
  admin: '管理员',
  student: '学生'
}

export const REVIEW_STAGE_LABELS = { 1: '一级审核', 2: '二级审核', 3: '教师终审' }

export const REVIEW_DECISION_LABELS = {
  approve: '通过',
  verified: '通过',
  return: '退回修改',
  needs_correction: '退回修改',
  rejected: '退回修改'
}

// 真正的审核动作；其余都是学生在材料上的操作。
const REVIEW_ACTIONS = new Set([
  'stage_reviewed',
  'reviewed',
  'competition_approved',
  'competition_returned'
])

const MATERIAL_ACTION_LABELS = {
  created: '创建材料',
  attachments_added: '添加附件',
  edited: '修改材料',
  submitted: '提交审核',
  abandoned: '放弃材料',
  ocr_returned: 'OCR 核验退回',
  competition_ocr_started: '发起原件识别',
  competition_correction_version_created: '创建补正版本'
}

/**
 * 一条材料事件的标题。
 *
 * 后端会给每条事件都盖上 `review_stage`（记录当时所处阶段），所以只看阶段号会把
 * 学生的"创建/附件/提交"误标成"一级审核"。只有审核动作才用阶段名；没有 action 的
 * 历史事件仍回退到阶段名，避免旧数据整体退化成"材料操作"。
 */
export function eventLabel(event) {
  const action = event?.action
  if (!action || REVIEW_ACTIONS.has(action)) {
    return REVIEW_STAGE_LABELS[event?.review_stage] || '审核'
  }
  return MATERIAL_ACTION_LABELS[action] || '材料操作'
}

const TONES = {
  approve: 'passed',
  verified: 'passed',
  return: 'not-passed',
  rejected: 'not-passed',
  needs_correction: 'not-passed'
}

/**
 * 审核结论徽标的色调与文字，例如「一级审核员未通过」。
 *
 * 角色未知时保留原来的「教师」措辞，兼容没有 actor 的旧数据和只做教师终审的竞赛链路。
 */
export function reviewOutcome(review) {
  const tone = TONES[review?.decision]
  if (!tone) return null
  const noun = REVIEWER_ROLE_LABELS[review?.actor?.role] || '教师'
  return { tone, label: `${noun}${tone === 'passed' ? '已通过' : '未通过'}` }
}
