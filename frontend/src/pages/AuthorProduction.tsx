import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { errText, get, post, put } from '../api'
import { Banner, Button, Card, Empty, Field, Loading, Modal, StatusPill, Tabs, useAsync } from '../components/ui'
import {
  EMPTY_SCOPE,
  GRANT_STATUS_COLOR,
  InstanceCard,
  ScopeEditor,
  ScopeView,
  scopePayload,
  type Block,
  type CandidateDetail,
  type Instance,
  type ScopeFormState,
  type Source,
} from '../components/licensing'

export default function AuthorProduction() {
  const { id } = useParams()
  const cid = Number(id)
  const { data, loading, error, reload } = useAsync<CandidateDetail>(
    () => get(`/author/production/${cid}`), [cid])
  const [tab, setTab] = useState('instances')
  const [err, setErr] = useState('')

  if (loading) return <Loading />
  if (error) return <Banner kind="error">{error}</Banner>
  if (!data) return <Empty text="制作候选不存在" />

  const run = async (fn: () => Promise<any>) => {
    setErr('')
    try { await fn(); reload() } catch (e) { setErr(errText(e)) }
  }

  return (
    <div>
      <div className="crumb">作者工作台 / 制作许可 #{data.id}</div>
      <div className="page-head">
        <h1>插图使用许可 · 作者补证</h1>
        <p>{data.manuscript_code}《{data.manuscript_title}》　·　实例 {data.instance_count}（已公开 {data.published_count} / 待放行 {data.blocked_count}）</p>
      </div>
      <Banner kind="info">{data.evidence_protocol_text}</Banner>
      {err && <Banner kind="error">{err}</Banner>}

      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'instances', label: '使用实例与署名补证', count: data.instances.length },
        { key: 'sources', label: '来源与证据（声明/许可申请）', count: data.sources.length },
        { key: 'blocks', label: '图块与替换', count: data.figures.reduce((n, f) => n + f.blocks.length, 0) },
      ]} />

      {tab === 'instances' && <AuthorInstances data={data} run={run} />}
      {tab === 'sources' && <AuthorSources data={data} run={run} reload={reload} />}
      {tab === 'blocks' && <AuthorBlocks data={data} run={run} reload={reload} />}
    </div>
  )
}

/* ---------------------------------------------------------------- 实例与署名 */

function AuthorInstances({ data, run }: {
  data: CandidateDetail
  run: (fn: () => Promise<any>) => Promise<void>
}) {
  const [editInst, setEditInst] = useState<Instance | null>(null)
  if (!data.instances.length) return <Empty text="编辑尚未登记使用实例。" />
  return (
    <div className="item-list">
      {data.instances.map((inst) => (
        <InstanceCard key={inst.id} inst={inst} actions={
          inst.status === 'pending' ? (
            <Button size="sm" variant="primary" onClick={() => setEditInst(inst)}>补充拟署名文字</Button>
          ) : undefined
        } />
      ))}
      <CreditModal inst={editInst} onClose={() => setEditInst(null)} run={run} />
    </div>
  )
}

function CreditModal({ inst, onClose, run }: {
  inst: Instance | null
  onClose: () => void
  run: (fn: () => Promise<any>) => Promise<void>
}) {
  const [credit, setCredit] = useState('')
  if (inst && credit === '' && inst.credit_text) setCredit(inst.credit_text)
  if (!inst) return null
  return (
    <Modal open={!!inst} title={`补充 ${inst.code} 拟署名文字`} onClose={onClose}>
      <Banner kind="info">
        拟署名文字须包含每份有效证据的署名要求。当前建议署名：
        <strong>{inst.suggested_credit || '（暂无可合成项）'}</strong>
      </Banner>
      <Field label="拟署名文字">
        <textarea rows={3} value={credit} onChange={(e) => setCredit(e.target.value)} />
      </Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button variant="ghost" onClick={() => setCredit(inst.suggested_credit)}>填入建议署名</Button>
        <Button onClick={() => { run(() => put(`/author/instances/${inst.id}/credit`, { credit_text: credit })); onClose() }}>
          保存署名
        </Button>
      </div>
    </Modal>
  )
}

/* ---------------------------------------------------------------- 来源与证据 */

function AuthorSources({ data, run, reload }: {
  data: CandidateDetail
  run: (fn: () => Promise<any>) => Promise<void>
  reload: () => void
}) {
  const [declSource, setDeclSource] = useState<Source | null>(null)
  const [reqSource, setReqSource] = useState<Source | null>(null)
  if (!data.sources.length) return <Empty text="编辑尚未核实录入来源。" />
  return (
    <div>
      {data.sources.map((s) => (
        <Card key={s.id} title={`${s.key} · ${s.label}`} extra={
          <>
            <StatusPill label={s.origin_label} color={s.origin_type === 'author_own' ? 'blue' : 'gold'} />
            {s.origin_type === 'author_own'
              ? <Button size="sm" variant="primary" onClick={() => setDeclSource(s)}>提交自有声明</Button>
              : <Button size="sm" variant="primary" onClick={() => setReqSource(s)}>申请权利人许可</Button>}
          </>
        }>
          <div className="small muted" style={{ marginBottom: 8 }}>
            {s.origin_type === 'author_own'
              ? '作者自有来源：由您提交自有声明（可撤回；撤回将使未公开实例失去覆盖）'
              : `第三方来源：须权利人 ${s.rightsholder_name}（${s.rightsholder_institution}）明确许可`}
          </div>
          <div className="grid-2">
            <div>
              <div className="field-label" style={{ marginBottom: 6 }}>我的自有声明</div>
              {!s.declarations?.length && <div className="small muted">暂无</div>}
              {s.declarations?.map((d) => (
                <div key={d.id} className="cov-row">
                  <div className="cov-head">
                    <span>声明 #{d.id}</span>
                    <StatusPill label={d.status_label} color={d.status === 'active' ? 'green' : 'gray'} />
                    {d.status === 'active' && (
                      <Button size="sm" variant="danger"
                        onClick={() => {
                          if (window.confirm('撤回声明后，依赖它的未公开实例将失去覆盖并回退待放行；已公开事实保留。确认撤回？'))
                            run(() => post(`/author/declarations/${d.id}/withdraw`))
                        }}>撤回</Button>
                    )}
                  </div>
                  <ScopeView scope={d.scope} />
                </div>
              ))}
            </div>
            <div>
              <div className="field-label" style={{ marginBottom: 6 }}>权利人许可</div>
              {!s.grants?.length && <div className="small muted">暂无</div>}
              {s.grants?.map((g) => (
                <div key={g.id} className="cov-row">
                  <div className="cov-head">
                    <span>许可 #{g.id}</span>
                    <StatusPill label={g.status_label} color={GRANT_STATUS_COLOR[g.status]} />
                  </div>
                  <ScopeView scope={g.scope} />
                  <div className="small muted" style={{ marginTop: 4 }}>
                    申请 {g.requested_at.slice(0, 10)}
                    {g.responded_at && ` · 答复 ${g.responded_at.slice(0, 10)}`}
                    {g.response_note && ` · ${g.response_note}`}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </Card>
      ))}
      <DeclareModal source={declSource} onClose={() => setDeclSource(null)}
        onDone={() => { setDeclSource(null); reload() }} />
      <LicenseRequestModal source={reqSource} onClose={() => setReqSource(null)}
        onDone={() => { setReqSource(null); reload() }} />
    </div>
  )
}

function DeclareModal({ source, onClose, onDone }: {
  source: Source | null; onClose: () => void; onDone: () => void
}) {
  const [form, setForm] = useState<ScopeFormState>({ ...EMPTY_SCOPE, languages: ['zh', 'en'], channels: ['web', 'print'] })
  const [err, setErr] = useState('')
  if (!source) return null
  const submit = async () => {
    setErr('')
    try {
      await post(`/author/sources/${source.id}/declarations`, scopePayload(form))
      onDone()
    } catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={!!source} title={`提交自有声明：${source.key} ${source.label}`} onClose={onClose} wide>
      {err && <Banner kind="error">{err}</Banner>}
      <Banner kind="info">声明该来源为您原创，并授权本刊在下列范围与期限内使用；声明即成为覆盖证明的候选证据。</Banner>
      <ScopeEditor value={form} onChange={setForm} />
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>提交声明</Button>
      </div>
    </Modal>
  )
}

function LicenseRequestModal({ source, onClose, onDone }: {
  source: Source | null; onClose: () => void; onDone: () => void
}) {
  const [form, setForm] = useState<ScopeFormState>({ ...EMPTY_SCOPE, languages: ['zh', 'en'], channels: ['web', 'print'] })
  const [note, setNote] = useState('申请六个月可复用总许可')
  const [err, setErr] = useState('')
  if (!source) return null
  const submit = async () => {
    setErr('')
    try {
      await post(`/author/sources/${source.id}/license-requests`, { ...scopePayload(form), request_note: note })
      onDone()
    } catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={!!source} title={`申请权利人许可：${source.key} ${source.label}`} onClose={onClose} wide>
      {err && <Banner kind="error">{err}</Banner>}
      <Banner kind="info">
        向权利人 {source.rightsholder_name}（{source.rightsholder_institution}）申请可复用总许可；
        确认后同来源的新使用实例可立即核范围，无需反复索证。
      </Banner>
      <ScopeEditor value={form} onChange={setForm} />
      <Field label="申请说明">
        <input value={note} onChange={(e) => setNote(e.target.value)} />
      </Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>发起申请（权利人任务）</Button>
      </div>
    </Modal>
  )
}

/* ---------------------------------------------------------------- 图块与替换 */

function AuthorBlocks({ data, run, reload }: {
  data: CandidateDetail
  run: (fn: () => Promise<any>) => Promise<void>
  reload: () => void
}) {
  const [replaceBlock, setReplaceBlock] = useState<Block | null>(null)
  return (
    <div>
      <Banner kind="info">
        替换图块后：该图块须编辑重新核实来源（同一照片换文件名→继承既有证据；不同内容→须补新证据），
        其他图块的独立证据保留，实例署名按最终选用图块重新合成。
      </Banner>
      {data.figures.map((f) => (
        <Card key={f.id} title={`${f.label} · ${f.title}`}>
          <div className="item-list">
            {f.blocks.map((b) => (
              <div key={b.id} className="item-card" style={{ cursor: 'default' }}>
                <div className="ic-top">
                  <div>
                    <div className="small muted mono">{b.slot || '未命名槽位'}</div>
                    <div className="ic-title" style={{ fontSize: 14.5 }}>{b.filename}</div>
                  </div>
                  <StatusPill label={b.verified ? '已核查' : '待编辑核查'} color={b.verified ? 'green' : 'orange'} />
                </div>
                <div className="ic-meta">
                  <span>来源：{b.source_key ? `${b.source_key} ${b.source_label}` : '未关联'}</span>
                  {b.replace_note && <span className="muted">替换说明：{b.replace_note}</span>}
                </div>
                <div className="ic-tags">
                  <Button size="sm" variant="secondary" onClick={() => setReplaceBlock(b)}>替换该图块</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      ))}
      <ReplaceModal block={replaceBlock} onClose={() => setReplaceBlock(null)}
        onDone={() => { setReplaceBlock(null); reload() }} />
    </div>
  )
}

function ReplaceModal({ block, onClose, onDone }: {
  block: Block | null; onClose: () => void; onDone: () => void
}) {
  const [filename, setFilename] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  if (!block) return null
  const submit = async () => {
    setErr('')
    if (!filename.trim()) { setErr('请填写新文件名'); return }
    try {
      await post(`/author/blocks/${block.id}/replace`, { filename, note })
      onDone()
    } catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={!!block} title={`替换图块：${block.filename}`} onClose={onClose}>
      {err && <Banner kind="error">{err}</Banner>}
      <Banner kind="warn">
        替换后该图块回到“待编辑核查”状态，依赖它的未公开实例回退待放行；
        请说明新文件与原图块的内容关系（同一照片换文件名 / 不同内容），便于编辑核实。
      </Banner>
      <Field label="新文件名 *"><input value={filename} onChange={(e) => setFilename(e.target.value)}
        placeholder="如 photo-final.jpg" /></Field>
      <Field label="替换说明 *"><textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)}
        placeholder="如：同一实验室照片重新导出，仅文件名变更 / 按意见重绘，属新作品" /></Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>提交替换</Button>
      </div>
    </Modal>
  )
}
