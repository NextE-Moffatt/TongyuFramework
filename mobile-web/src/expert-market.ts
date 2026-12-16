import type { Expert, ExpertTeam } from './api/agents'

// Keep the category names and keyword precedence aligned with the desktop market.
const categories = [
  { label: '运维管理', keywords: ['运维', 'Linux', 'Windows', '网络'] },
  { label: '数据分析', keywords: ['数据', '行业', '市场', '战略'] },
  { label: '科研学习', keywords: ['论文', '科研', '研究', '实验', '学术', '学习', '视觉'] },
  { label: '技术工程', keywords: ['开发', '代码', '架构', '模型', '智能体', 'Python', '软件'] },
  { label: '协同办公', keywords: ['办公', '文档', '项目', '助理'] },
] as const
export const expertCategories = ['全部', '科研学习', '技术工程', '协同办公', '数据分析', '运维管理', '综合事务'] as const

export function expertCategory({ name }: Expert) {
  return categories.find(({ keywords }) => keywords.some(keyword => name.includes(keyword)))?.label ?? '综合事务'
}

export const featuredExpertGroups = [
  { label: '科研学习', theme: 'research', ids: ['literature-expert', 'research-team'] },
  { label: '技术工程', theme: 'engineering', ids: ['senior-dev-expert', 'coding-team'] },
  { label: '学术写作', theme: 'writing', ids: ['academic-polish-expert'] },
  { label: '办公协同', theme: 'office', ids: ['office-team'] },
] as const

export const professionalTeamDescriptions = new Map([
  ['literature-expert', '证据整理 · 文献分析 · 研究发现'],
  ['senior-dev-expert', '架构设计 · 代码实现 · 质量审查'],
  ['academic-polish-expert', '论文润色 · 学术表达 · 逻辑复核'],
])

export function publicDirectory(experts: Expert[], teams: ExpertTeam[]) {
  const internalRoles = new Set(teams
    .filter(team => professionalTeamDescriptions.has(team.id))
    .flatMap(team => team.members.filter(id => id.startsWith('public-'))))
  return experts.filter(expert => expert.enabled && !internalRoles.has(expert.id))
}
