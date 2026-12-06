import { useState } from 'react'
import { errText, get, post } from '../api'
import { Banner, Button, Card, Empty, Field, Loading, Modal, StatusPill, Tabs, useAsync } from '../components/ui'
import {
  GRANT_STATUS_COLOR,
  ScopeEditor,
  ScopeView,
  scopePayload,
  type Dependent,
  type Grant,
  type ScopeFormState,
} from '../components/licensing'

interface Overview {
  requests: Grant[]
  active_grants: Grant[]
  closed_grants: Grant[]
  task_count: number
}

export default function RightsholderDashboard() {
  const { data, loading, error, reload } = useAsync<Overview>(() => get('/rh/overview'), [])
  const [tab, setTab] = useState('tasks')
  const [err, setErr] = useState('')
  const [impact, setImpact] = useState<{ title: string; impact: any } | null>(null)

  if (loading) return <Loading />
  if (error) return <Banner kind="error">{error}</Banner>
  if (!data) return <Empty text="暂无数据" />

  const run = async (fn: () => Promise<any>) => {
    setErr('')
    try {
      const r = await fn()
      if (r?.impact) setImpact({ title: '变更影响定位（尚未公开的依赖逐一重算）', impact: r.impact })
      reload()
    } catch (e) { setErr(errText(e)) }
  }

  return (
    <div>
      <div className="page-head">
        <h1>权利人工作台</h1>
        <p>待确认的许可申请、已签署的可复用总许可，以及每份许可尚未公开的依赖实例（缩窄/撤回前的影响预览）。</p>
      </div>
      <Banner kind="info">
        本平台采用“可复用总许可”：您签署的一份许可具具体范围（期刊/语言/渠道/改编/署名要求）与期限，
        期刊社每次使用时据以核范围；您缩窄或撤回时，系统会找齐所有尚未公开的依赖实例并定位实际影响，已合法公开的事实保留。
      </Banner>
      {err && <Banner kind="error">{err}</Banner>}
      {impact && (
        <Banner kind="warn">
          <strong>{impact.title}</strong>
          <div className="small" style={{ marginTop: 4 }}>
            回退待放行：{impact.impact.reverted.join('、') || '无'}　·　仍覆盖：{impact.impact.still_covered.join('、') || '无'}　·
            仍阻塞：{impact.impact.now_blocked.join('、') || '无'}　·　已公开保留：{impact.impact.published_kept.join('、') || '无'}
          </div>
        </Banner>
      )}

      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'tasks', label: '待确认申请', count: data.task_count },
        { key: 'active', label: '生效中的总许可', count: data.active_grants.length },
        { key: 'closed', label: '已关闭', count: data.closed_grants.length },
      ]} />

      {tab === 'tasks' && (
        !data.requests.length ? <Empty text="当前没有待确认的许可申请。" /> : (
          <div className="item-list">
            {data.requests.map((g) => (
              <RequestCard key={g.id} grant={g} run={run} />
            ))}
          </div>
        )
      )}

      {tab === 'active' && (
        !data.active_grants.length ? <Empty text="暂无生效中的许可。" /> : (
          <div className="item-list">
            {data.active_grants.map((g) => (
              <ActiveGrantCard key={g.id} grant={g} run={run} />
            ))}
          </div>
        )
      )}

      {tab === 'closed' && (
        !data.closed_grants.length ? <Empty text="暂无已关闭的许可。" /> : (
          <div className="item-list">
            {data.closed_grants.map((g) => (
              <Card key={g.id} title={`许可 #${g.id} · ${g.source_label}`} extra={
                <StatusPill label={g.status_label} color={GRANT_STATUS_COLOR[g.status]} />}>
                <ScopeView scope={g.scope} />
                <RevisionHistory grant={g} />
              </Card>
            ))}
          </div>
        )
      )}
    </div>
  )
}

function DependentsView({ deps }: { deps?: Dependent[] }) {
  if (!deps) return null
  return (
    <div style={{ marginTop: 8 }}>
      <div className="field-label">尚未公开的依赖实例（缩窄/撤回将影响它们）</div>
      {!deps.length
        ? <div className="small muted">当前没有尚未公开的实例依赖本许可。</div>
        : (
          <div className="table-wrap">
            <table className="data">
              <thead><tr><th>实例</th><th>状态</th><th>正文位置</th><th>拟公开</th><th>期刊/语言/渠道</th></tr></thead>
              <tbody>
                {deps.map((d) => (
                  <tr key={d.instance_id}>
                    <td className="mono">{d.code}</td>
                    <td><StatusPill label={d.status_label} color={d.status === 'released' ? 'blue' : 'orange'} /></td>
                    <td>{d.position}</td>
                    <td>{d.planned_date}</td>
                    <td>《{d.journal}》{d.language_label}·{d.channel_label}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </div>
  )
}

function RequestCard({ grant, run }: { grant: Grant; run: (fn: () => Promise<any>) => Promise<void> }) {
  const [note, setNote] = useState('')
  return (
    <Card title={`申请 · 许可 #${grant.id} · ${grant.source_label}`} extra={
      <StatusPill label="待确认" color="orange" />}>
      <div className="small muted" style={{ marginBottom: 8 }}>
        申请人：{grant.requested_by_name}　·　申请时间：{grant.requested_at.replace('T', ' ')}
        {grant.request_note && `　·　${grant.request_note}`}
      </div>
      <ScopeView scope={grant.scope} />
      <Field label="答复说明">
        <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="如：同意六个月总许可，范围如申请" />
      </Field>
      <div className="action-bar">
        <Button variant="success" onClick={() => run(() => post(`/rh/grants/${grant.id}/confirm`, { note }))}>
          确认签署（许可生效）
        </Button>
        <Button variant="danger" onClick={() => run(() => post(`/rh/grants/${grant.id}/reject`, { note }))}>
          拒绝
        </Button>
      </div>
    </Card>
  )
}

function ActiveGrantCard({ grant, run }: { grant: Grant; run: (fn: () => Promise<any>) => Promise<void> }) {
  const [showNarrow, setShowNarrow] = useState(false)
  return (
    <Card title={`许可 #${grant.id} · ${grant.source_label}`} extra={
      <StatusPill label="生效中" color="green" />}>
      <ScopeView scope={grant.scope} />
      <div className="small muted" style={{ marginTop: 4 }}>
        确认于 {grant.responded_at?.slice(0, 10)}　·　{grant.response_note}
      </div>
      <DependentsView deps={grant.dependents} />
      <RevisionHistory grant={grant} />
      <div className="action-bar">
        <Button size="sm" variant="secondary" onClick={() => setShowNarrow(true)}>缩窄范围</Button>
        <Button size="sm" variant="danger" onClick={() => {
          const note = window.prompt('撤回许可的说明（尚未公开的依赖实例将失去覆盖，已公开事实保留）：', '权利人撤回许可')
          if (note !== null) run(() => post(`/rh/grants/${grant.id}/withdraw`, { note }))
        }}>撤回许可</Button>
      </div>
      <NarrowModal grant={grant} open={showNarrow} onClose={() => setShowNarrow(false)} run={run} />
    </Card>
  )
}

function RevisionHistory({ grant }: { grant: Grant }) {
  if (!grant.revisions?.length) return null
  return (
    <div className="small muted" style={{ marginTop: 8 }}>
      变更留痕：
      {grant.revisions.map((r) => (
        <div key={r.id}>
          {r.at.slice(0, 10)} · {{ confirm: '确认', narrow: '缩窄', withdraw: '撤回', reject: '拒绝' }[r.change_type as string] || r.change_type}
          {r.change_type === 'narrow' && r.snapshot?.languages && (
            <span>（新范围：{(r.snapshot.languages as string[]).join('/')}{' '}
              {(r.snapshot.channels as string[]).join('/')} · {r.snapshot.valid_from}~{r.snapshot.valid_until}）</span>
          )}
          {r.note && ` · ${r.note}`}
        </div>
      ))}
    </div>
  )
}

function NarrowModal({ grant, open, onClose, run }: {
  grant: Grant; open: boolean; onClose: () => void
  run: (fn: () => Promise<any>) => Promise<void>
}) {
  const [form, setForm] = useState<ScopeFormState | null>(null)
  const [note, setNote] = useState('')
  if (open && form === null) {
    setForm({
      journals: grant.scope.journals.join('，'),
      languages: [...grant.scope.languages],
      channels: [...grant.scope.channels],
      allow_adaptation: grant.scope.allow_adaptation,
      valid_from: grant.scope.valid_from,
      valid_until: grant.scope.valid_until,
      credit_requirement: grant.scope.credit_requirement,
    })
  }
  if (!open || !form) return null
  return (
    <Modal open={open} title={`缩窄许可 #${grant.id} 范围（只允许缩小）`} onClose={onClose} wide>
      <Banner kind="warn">
        缩窄只允许缩小范围（期刊/语言/渠道取子集、期限缩短、取消改编许可）。
        操作后系统立即找齐所有尚未公开的依赖实例重算：失去覆盖的已放行实例回退待放行，已公开事实保留。
      </Banner>
      <ScopeEditor value={form} onChange={setForm} />
      <Field label="缩窄说明">
        <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="如：图片社策略调整，纸本与英文另行授权" />
      </Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button variant="danger" onClick={() => {
          run(() => post(`/rh/grants/${grant.id}/narrow`, { ...scopePayload(form), note }))
          onClose()
        }}>确认缩窄并定位影响</Button>
      </div>
    </Modal>
  )
}
