// 插图使用许可域：共享类型与展示组件（编辑/作者/权利人三端共用）
import { useState, type ReactNode } from 'react'
import { Badge, StatusPill } from './ui'

export interface Scope {
  journals: string[]
  languages: string[]
  language_labels: string[]
  channels: string[]
  channel_labels: string[]
  allow_adaptation: boolean
  valid_from: string
  valid_until: string
  credit_requirement: string
}

export interface Declaration {
  id: number
  source_id: number
  status: string
  status_label: string
  scope: Scope
  created_at: string
  withdrawn_at: string | null
}

export interface GrantRevision {
  id: number
  change_type: string
  snapshot: any
  at: string
  note: string
}

export interface Grant {
  id: number
  source_id: number
  status: string
  status_label: string
  scope: Scope
  request_note: string
  requested_at: string
  responded_at: string | null
  response_note: string
  rightsholder_name: string
  requested_by_name: string
  revisions?: GrantRevision[]
  dependents?: Dependent[]
  source_key?: string
  source_label?: string
}

export interface Dependent {
  instance_id: number
  code: string
  status: string
  status_label: string
  position: string
  planned_date: string
  journal: string
  language_label: string
  channel_label: string
}

export interface Source {
  id: number
  key: string
  label: string
  origin_type: string
  origin_label: string
  owner_author_name: string
  rightsholder_id: number | null
  rightsholder_name: string
  rightsholder_institution: string
  note: string
  created_at: string
  declarations?: Declaration[]
  grants?: Grant[]
}

export interface Block {
  id: number
  figure_id: number
  slot: string
  filename: string
  note: string
  source_id: number | null
  source_key: string
  source_label: string
  origin_type: string
  origin_label: string
  verified: boolean
  verified_by: string
  verified_at: string | null
  replace_note: string
}

export interface Figure {
  id: number
  label: string
  title: string
  note: string
  blocks: Block[]
}

export interface Missing {
  dim: string
  label: string
  detail: string
}

export interface EvidenceCandidate {
  evidence_type: string
  evidence_id: number
  evidence_label: string
  covered: boolean
  missing: Missing[]
}

export interface Check {
  block_id: number
  block_filename: string
  source_id: number | null
  evidence_type: string
  evidence_id: number | null
  evidence_label: string
  covered: boolean
  missing: Missing[]
  candidates: EvidenceCandidate[]
  computed_at: string
}

export interface RemovedLink {
  block_id: number
  block_filename: string
  removed_at: string
  remove_note: string
  acknowledged: boolean
}

export interface Instance {
  id: number
  candidate_id: number
  code: string
  position: string
  planned_date: string
  journal: string
  language: string
  language_label: string
  channel: string
  channel_label: string
  adapted: boolean
  credit_text: string
  suggested_credit: string
  status: string
  status_label: string
  covered: boolean
  first_covered_at: string | null
  released_at: string | null
  published_at: string | null
  status_note: string
  created_at: string
  updated_at: string
  blocks: Block[]
  removed_links: RemovedLink[]
  pending_removed_count: number
  checks: Check[]
  published_evidence?: { block_id: number; source_id: number; evidence_type: string; evidence_id: number }[]
}

export interface CandidateDetail {
  id: number
  manuscript_id: number
  manuscript_code: string
  manuscript_title: string
  manuscript_status: string
  author_name: string
  created_at: string
  instance_count: number
  published_count: number
  blocked_count: number
  figures: Figure[]
  sources: Source[]
  instances: Instance[]
  evidence_protocol: string
  evidence_protocol_text: string
}

export const INST_STATUS_COLOR: Record<string, string> = {
  pending: 'orange',
  released: 'blue',
  published: 'green',
}

export const GRANT_STATUS_COLOR: Record<string, string> = {
  requested: 'orange',
  confirmed: 'green',
  rejected: 'red',
  withdrawn: 'gray',
}

export function ScopeView({ scope }: { scope: Scope }) {
  return (
    <div className="small">
      <div>期刊：{scope.journals.join('、')}</div>
      <div>
        语言：{scope.language_labels.join('、')} · 渠道：{scope.channel_labels.join('、')} ·{' '}
        {scope.allow_adaptation ? '允许改编' : '仅原样使用'}
      </div>
      <div>期限：{scope.valid_from} ~ {scope.valid_until}</div>
      <div>署名要求：{scope.credit_requirement || '无'}</div>
    </div>
  )
}

export interface ScopeFormState {
  journals: string
  languages: string[]
  channels: string[]
  allow_adaptation: boolean
  valid_from: string
  valid_until: string
  credit_requirement: string
}

export const EMPTY_SCOPE: ScopeFormState = {
  journals: '图情学报',
  languages: ['zh'],
  channels: ['web'],
  allow_adaptation: true,
  valid_from: '',
  valid_until: '',
  credit_requirement: '',
}

export function scopePayload(f: ScopeFormState) {
  return {
    journals: f.journals.split(/[,，、;；]/).map((s) => s.trim()).filter(Boolean),
    languages: f.languages,
    channels: f.channels,
    allow_adaptation: f.allow_adaptation,
    valid_from: f.valid_from,
    valid_until: f.valid_until,
    credit_requirement: f.credit_requirement.trim(),
  }
}

export function ScopeEditor({ value, onChange }: { value: ScopeFormState; onChange: (v: ScopeFormState) => void }) {
  const toggle = (key: 'languages' | 'channels', v: string) => {
    const cur = value[key]
    onChange({ ...value, [key]: cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v] })
  }
  return (
    <div>
      <label className="field">
        <span className="field-label">期刊（多个用逗号分隔）</span>
        <input value={value.journals} onChange={(e) => onChange({ ...value, journals: e.target.value })} />
      </label>
      <div className="form-row">
        <div className="field">
          <span className="field-label">语言</span>
          <span className="check-row">
            <label><input type="checkbox" checked={value.languages.includes('zh')} onChange={() => toggle('languages', 'zh')} /> 中文</label>
            <label><input type="checkbox" checked={value.languages.includes('en')} onChange={() => toggle('languages', 'en')} /> 英文</label>
          </span>
        </div>
        <div className="field">
          <span className="field-label">渠道</span>
          <span className="check-row">
            <label><input type="checkbox" checked={value.channels.includes('web')} onChange={() => toggle('channels', 'web')} /> 网页</label>
            <label><input type="checkbox" checked={value.channels.includes('print')} onChange={() => toggle('channels', 'print')} /> 纸本</label>
          </span>
        </div>
      </div>
      <div className="form-row">
        <label className="field">
          <span className="field-label">有效期起</span>
          <input type="date" value={value.valid_from} onChange={(e) => onChange({ ...value, valid_from: e.target.value })} />
        </label>
        <label className="field">
          <span className="field-label">有效期止</span>
          <input type="date" value={value.valid_until} onChange={(e) => onChange({ ...value, valid_until: e.target.value })} />
        </label>
      </div>
      <label className="field">
        <span className="check-row">
          <label>
            <input type="checkbox" checked={value.allow_adaptation}
              onChange={(e) => onChange({ ...value, allow_adaptation: e.target.checked })} /> 允许改编使用
          </label>
        </span>
      </label>
      <label className="field">
        <span className="field-label">署名要求（留空表示无要求；实例拟署名须包含该文字）</span>
        <input value={value.credit_requirement}
          onChange={(e) => onChange({ ...value, credit_requirement: e.target.value })}
          placeholder="如：照片：©棱镜图片社" />
      </label>
    </div>
  )
}

export function MissingList({ missing }: { missing: Missing[] }) {
  if (!missing.length) return null
  return (
    <ul className="missing-list">
      {missing.map((m, i) => (
        <li key={i}><Badge color="red">{m.label}</Badge> <span>{m.detail}</span></li>
      ))}
    </ul>
  )
}

export function CheckView({ check }: { check: Check }) {
  return (
    <div className="cov-row">
      <div className="cov-head">
        <span className="mono">{check.block_filename}</span>
        {check.covered
          ? <Badge color="green">已覆盖 · 采用 {check.evidence_label}</Badge>
          : <Badge color="red">未覆盖</Badge>}
      </div>
      {!check.covered && <MissingList missing={check.missing} />}
      {check.candidates && check.candidates.length > 0 && !check.covered && (
        <div className="cand-list">
          {check.candidates.map((c) => (
            <div key={`${c.evidence_type}-${c.evidence_id}`} className="small">
              <span className="muted">{c.evidence_label}：</span>
              {c.covered
                ? <Badge color="green">可独立完整覆盖</Badge>
                : <span>缺 {c.missing.map((m) => m.label).join('、')}</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function InstanceCard({ inst, actions, defaultOpen }: {
  inst: Instance
  actions?: ReactNode
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(!!defaultOpen)
  return (
    <div className="item-card" style={{ cursor: 'default' }}>
      <div className="ic-top">
        <div>
          <div className="small muted mono">{inst.code} · {inst.position}</div>
          <div className="ic-title" style={{ fontSize: 15 }}>
            《{inst.journal}》{inst.language_label}·{inst.channel_label} · 拟公开 {inst.planned_date}
            {inst.adapted && <> <Badge color="gold">改编使用</Badge></>}
          </div>
        </div>
        <StatusPill label={inst.status_label} color={INST_STATUS_COLOR[inst.status]} />
      </div>
      <div className="ic-meta">
        <span>登记 {inst.created_at.slice(0, 10)}</span>
        {inst.first_covered_at && <span>首次覆盖 {inst.first_covered_at.slice(0, 10)}</span>}
        {inst.released_at && <span>放行 {inst.released_at.slice(0, 10)}</span>}
        {inst.published_at && <span>公开 {inst.published_at.slice(0, 10)}</span>}
        <Badge color={inst.covered ? 'green' : 'red'}>{inst.covered ? '授权覆盖' : '缺证阻塞'}</Badge>
        <span className="muted">图块 {inst.blocks.length} 个</span>
      </div>
      {inst.status_note && <div className="banner banner-warn" style={{ marginTop: 8, marginBottom: 0 }}>{inst.status_note}</div>}
      {inst.pending_removed_count > 0 && (
        <div className="banner banner-error" style={{ marginTop: 8, marginBottom: 0 }}>
          有 {inst.pending_removed_count} 条已移除的图块关联未确认（误删保护）：须恢复关联或确认移除后才能放行。
        </div>
      )}
      <div className="ic-tags">
        <button className="btn btn-ghost btn-sm" onClick={() => setOpen(!open)}>
          {open ? '收起 ▲' : '覆盖证明 / 署名 ▼'}
        </button>
        {actions}
      </div>
      {open && (
        <div className="inst-detail">
          <div className="small" style={{ marginBottom: 8 }}>
            <div>拟署名文字：<span className="mono">{inst.credit_text || '（未填）'}</span></div>
            <div className="muted">按当前图块合成的建议署名：{inst.suggested_credit || '（暂无可合成项）'}</div>
          </div>
          {inst.checks.map((c) => <CheckView key={c.block_id} check={c} />)}
          {inst.removed_links.length > 0 && (
            <div className="cov-row">
              <div className="cov-head"><span className="muted small">已移除关联（留痕）</span></div>
              {inst.removed_links.map((l) => (
                <div key={l.block_id} className="small">
                  <span className="mono">{l.block_filename}</span> · {l.removed_at.slice(0, 10)} 移除 · {l.remove_note}
                  {l.acknowledged ? <Badge color="gray">已确认移除</Badge> : <Badge color="red">未确认</Badge>}
                </div>
              ))}
            </div>
          )}
          {inst.status === 'published' && inst.published_evidence && (
            <div className="cov-row">
              <div className="cov-head"><Badge color="green">公开时证据快照（历史事实，不再回退）</Badge></div>
              {inst.published_evidence.map((e, i) => (
                <div key={i} className="small muted">
                  图块 #{e.block_id} ← {e.evidence_type === 'declaration' ? `作者声明 #${e.evidence_id}` : `许可 #${e.evidence_id}`}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
