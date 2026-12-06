import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { del, errText, get, post, put } from '../api'
import { Banner, Button, Card, Empty, Field, Loading, Modal, StatusPill, Tabs, useAsync } from '../components/ui'
import {
  GRANT_STATUS_COLOR,
  InstanceCard,
  ScopeView,
  type Block,
  type CandidateDetail,
  type Instance,
  type Source,
} from '../components/licensing'

export default function EditorProduction() {
  const { id } = useParams()
  const cid = Number(id)
  const { data, loading, error, reload } = useAsync<CandidateDetail>(
    () => get(`/editor/production/${cid}`), [cid])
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
      <div className="crumb">编辑工作台 / 制作候选 #{data.id}</div>
      <div className="page-head">
        <h1>制作候选 · {data.manuscript_code}</h1>
        <p>{data.manuscript_title}　·　作者：{data.author_name}　·　实例 {data.instance_count}（已公开 {data.published_count} / 待放行 {data.blocked_count}）</p>
      </div>
      <Banner kind="info">{data.evidence_protocol_text}</Banner>
      {err && <Banner kind="error">{err}</Banner>}

      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'instances', label: '使用实例与制作放行', count: data.instances.length },
        { key: 'figures', label: '复合图与逐图块核查', count: data.figures.length },
        { key: 'sources', label: '来源与授权证据', count: data.sources.length },
      ]} />

      {tab === 'instances' && <InstancesTab data={data} run={run} reload={reload} />}
      {tab === 'figures' && <FiguresTab data={data} run={run} reload={reload} />}
      {tab === 'sources' && <SourcesTab data={data} run={run} reload={reload} />}
    </div>
  )
}

/* ---------------------------------------------------------------- 使用实例与放行 */

function InstancesTab({ data, run, reload }: {
  data: CandidateDetail
  run: (fn: () => Promise<any>) => Promise<void>
  reload: () => void
}) {
  const [showNew, setShowNew] = useState(false)
  const [editInst, setEditInst] = useState<Instance | null>(null)

  return (
    <div>
      <div className="action-bar" style={{ marginTop: 0 }}>
        <Button onClick={() => setShowNew(true)}>＋ 登记使用实例</Button>
        <span className="field-hint">
          放行硬门：图块全部经核查 + 每个图块的有效证据独立覆盖全部维度 + 署名满足要求；缺证材料不能混入正式制作。
        </span>
      </div>
      {!data.instances.length && <Empty text="尚未登记使用实例。" />}
      <div className="item-list">
        {data.instances.map((inst) => (
          <InstanceCard key={inst.id} inst={inst} actions={
            <>
              {inst.status === 'pending' && (
                <>
                  <Button size="sm" variant="success"
                    onClick={() => run(() => post(`/editor/instances/${inst.id}/release`))}>制作放行</Button>
                  <Button size="sm" variant="secondary" onClick={() => setEditInst(inst)}>编辑</Button>
                </>
              )}
              {inst.status === 'released' && (
                <Button size="sm" variant="primary"
                  onClick={() => run(() => post(`/editor/instances/${inst.id}/publish`))}>标记公开</Button>
              )}
              {inst.pending_removed_count > 0 && (
                <Button size="sm" variant="danger"
                  onClick={() => run(() => post(`/editor/instances/${inst.id}/dismiss-removed`))}>确认移除无误</Button>
              )}
              <RelinkSelect inst={inst} run={run} />
            </>
          } />
        ))}
      </div>
      <NewInstanceModal open={showNew} onClose={() => setShowNew(false)} cid={data.id}
        figures={data.figures} onDone={() => { setShowNew(false); reload() }} />
      <EditInstanceModal inst={editInst} onClose={() => setEditInst(null)}
        onDone={() => { setEditInst(null); reload() }} />
    </div>
  )
}

function RelinkSelect({ inst, run }: {
  inst: Instance; run: (fn: () => Promise<any>) => Promise<void>
}) {
  const removed = inst.removed_links.filter((l) => !l.acknowledged)
  if (inst.status === 'published' || !removed.length) return null
  return (
    <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
      {removed.map((l) => (
        <Button key={l.block_id} size="sm" variant="secondary"
          onClick={() => run(() => post(`/editor/instances/${inst.id}/blocks/${l.block_id}`))}>
          恢复关联 {l.block_filename}
        </Button>
      ))}
    </span>
  )
}

function NewInstanceModal({ open, onClose, cid, figures, onDone }: {
  open: boolean; onClose: () => void; cid: number
  figures: CandidateDetail['figures']; onDone: () => void
}) {
  const [position, setPosition] = useState('第3.1节 图1')
  const [planned, setPlanned] = useState('2026-03-20')
  const [journal, setJournal] = useState('图情学报')
  const [language, setLanguage] = useState('zh')
  const [channel, setChannel] = useState('web')
  const [adapted, setAdapted] = useState(false)
  const [credit, setCredit] = useState('')
  const [blockIds, setBlockIds] = useState<number[]>([])
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async () => {
    setErr('')
    if (!blockIds.length) { setErr('请至少关联一个图块'); return }
    setBusy(true)
    try {
      await post(`/editor/production/${cid}/instances`, {
        position, planned_date: planned, journal, language, channel, adapted,
        credit_text: credit, block_ids: blockIds,
      })
      onDone()
    } catch (e) { setErr(errText(e)) } finally { setBusy(false) }
  }

  return (
    <Modal open={open} title="登记使用实例（正文位置 / 拟公开日期 / 期刊 / 语言 / 渠道 / 改编 / 署名）" onClose={onClose} wide>
      {err && <Banner kind="error">{err}</Banner>}
      <div className="form-row">
        <Field label="正文位置 *"><input value={position} onChange={(e) => setPosition(e.target.value)} /></Field>
        <Field label="拟公开日期 *"><input type="date" value={planned} onChange={(e) => setPlanned(e.target.value)} /></Field>
      </div>
      <div className="form-row">
        <Field label="期刊 *"><input value={journal} onChange={(e) => setJournal(e.target.value)} /></Field>
        <Field label="语言 / 渠道">
          <span className="check-row">
            <label><input type="radio" checked={language === 'zh'} onChange={() => setLanguage('zh')} /> 中文</label>
            <label><input type="radio" checked={language === 'en'} onChange={() => setLanguage('en')} /> 英文</label>
            <label><input type="radio" checked={channel === 'web'} onChange={() => setChannel('web')} /> 网页</label>
            <label><input type="radio" checked={channel === 'print'} onChange={() => setChannel('print')} /> 纸本</label>
          </span>
        </Field>
      </div>
      <Field label="是否改编">
        <span className="check-row">
          <label><input type="checkbox" checked={adapted} onChange={(e) => setAdapted(e.target.checked)} /> 改编使用（须证据允许改编）</label>
        </span>
      </Field>
      <Field label="拟署名文字（须包含各证据的署名要求；可先用建议署名）">
        <input value={credit} onChange={(e) => setCredit(e.target.value)} placeholder="如：图：林知远；照片：©棱镜图片社" />
      </Field>
      <div className="field">
        <span className="field-label">关联图块（多对多）*</span>
        {figures.map((f) => (
          <div key={f.id} className="small" style={{ marginBottom: 6 }}>
            <strong>{f.label}</strong>
            {f.blocks.map((b) => (
              <label key={b.id} style={{ marginLeft: 12 }}>
                <input type="checkbox" checked={blockIds.includes(b.id)} onChange={(e) => {
                  setBlockIds(e.target.checked ? [...blockIds, b.id] : blockIds.filter((x) => x !== b.id))
                }} /> {b.filename}（{b.source_label || '未核实来源'}）
              </label>
            ))}
          </div>
        ))}
      </div>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button disabled={busy} onClick={submit}>{busy ? '提交中…' : '登记实例'}</Button>
      </div>
    </Modal>
  )
}

function EditInstanceModal({ inst, onClose, onDone }: {
  inst: Instance | null; onClose: () => void; onDone: () => void
}) {
  const [planned, setPlanned] = useState('')
  const [position, setPosition] = useState('')
  const [credit, setCredit] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  if (inst && planned === '') { setPlanned(inst.planned_date); setPosition(inst.position); setCredit(inst.credit_text) }
  if (!inst) return null

  const submit = async () => {
    setErr(''); setBusy(true)
    try {
      await put(`/editor/instances/${inst.id}`, { planned_date: planned, position, credit_text: credit })
      onDone()
    } catch (e) { setErr(errText(e)) } finally { setBusy(false) }
  }
  return (
    <Modal open={!!inst} title={`编辑实例 ${inst.code}（仅待放行可改）`} onClose={onClose}>
      {err && <Banner kind="error">{err}</Banner>}
      <Field label="正文位置"><input value={position} onChange={(e) => setPosition(e.target.value)} /></Field>
      <Field label="拟公开日期"><input type="date" value={planned} onChange={(e) => setPlanned(e.target.value)} /></Field>
      <Field label="拟署名文字" hint={`建议署名：${inst.suggested_credit || '（无）'}`}>
        <input value={credit} onChange={(e) => setCredit(e.target.value)} />
      </Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button disabled={busy} onClick={submit}>保存</Button>
      </div>
    </Modal>
  )
}

/* ---------------------------------------------------------------- 复合图与逐图块核查 */

function FiguresTab({ data, run, reload }: {
  data: CandidateDetail
  run: (fn: () => Promise<any>) => Promise<void>
  reload: () => void
}) {
  const [showFig, setShowFig] = useState(false)
  const [showBlock, setShowBlock] = useState<number | null>(null)
  const [verifyBlock, setVerifyBlock] = useState<Block | null>(null)
  const [unlink, setUnlink] = useState<{ instId: number; block: Block } | null>(null)

  return (
    <div>
      <div className="action-bar" style={{ marginTop: 0 }}>
        <Button onClick={() => setShowFig(true)}>＋ 登记复合图</Button>
        <span className="field-hint">来源关系由编辑核实录入，不做图像自动识别；同一内容换文件名仍指向同一来源。</span>
      </div>
      {data.figures.map((f) => (
        <Card key={f.id} title={`${f.label} · ${f.title}`} extra={
          <Button size="sm" variant="secondary" onClick={() => setShowBlock(f.id)}>＋ 登记图块</Button>
        }>
          {f.note && <div className="small muted" style={{ marginBottom: 8 }}>{f.note}</div>}
          {!f.blocks.length && <Empty text="该复合图尚未登记图块。" />}
          <div className="item-list">
            {f.blocks.map((b) => (
              <div key={b.id} className="item-card" style={{ cursor: 'default' }}>
                <div className="ic-top">
                  <div>
                    <div className="small muted mono">{b.slot || '未命名槽位'}</div>
                    <div className="ic-title" style={{ fontSize: 14.5 }}>{b.filename}</div>
                  </div>
                  {b.verified
                    ? <StatusPill label={`已核查 · ${b.verified_by}`} color="green" />
                    : <StatusPill label="待核查" color="orange" />}
                </div>
                <div className="ic-meta">
                  <span>来源：{b.source_key ? `${b.source_key} ${b.source_label}` : '未关联'}</span>
                  {b.origin_label && <StatusPill label={b.origin_label} color={b.origin_type === 'author_own' ? 'blue' : 'gold'} />}
                  {b.replace_note && <span className="muted">替换：{b.replace_note}</span>}
                </div>
                {b.note && <div className="small muted" style={{ marginTop: 4 }}>{b.note}</div>}
                <div className="ic-tags">
                  <Button size="sm" variant="primary" onClick={() => setVerifyBlock(b)}>
                    {b.verified ? '重新核查来源' : '核查来源'}
                  </Button>
                  {data.instances.filter((i) => i.blocks.some((x) => x.id === b.id) && i.status !== 'published')
                    .map((i) => (
                      <Button key={i.id} size="sm" variant="ghost"
                        onClick={() => setUnlink({ instId: i.id, block: b })}>
                        从 {i.code} 移除关联
                      </Button>
                    ))}
                </div>
              </div>
            ))}
          </div>
        </Card>
      ))}

      <NewFigureModal open={showFig} onClose={() => setShowFig(false)} cid={data.id}
        onDone={() => { setShowFig(false); reload() }} />
      <NewBlockModal open={showBlock !== null} onClose={() => setShowBlock(null)} figureId={showBlock}
        sources={data.sources} onDone={() => { setShowBlock(null); reload() }} />
      <VerifyBlockModal block={verifyBlock} sources={data.sources} onClose={() => setVerifyBlock(null)}
        onDone={() => { setVerifyBlock(null); reload() }} />
      <UnlinkModal unlink={unlink} onClose={() => setUnlink(null)} run={run} />
    </div>
  )
}

function NewFigureModal({ open, onClose, cid, onDone }: {
  open: boolean; onClose: () => void; cid: number; onDone: () => void
}) {
  const [label, setLabel] = useState('图1')
  const [title, setTitle] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const submit = async () => {
    setErr('')
    try { await post(`/editor/production/${cid}/figures`, { label, title, note }); onDone() }
    catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={open} title="登记复合图" onClose={onClose}>
      {err && <Banner kind="error">{err}</Banner>}
      <Field label="图号 *"><input value={label} onChange={(e) => setLabel(e.target.value)} /></Field>
      <Field label="图题 *"><input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
      <Field label="备注"><textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>登记</Button>
      </div>
    </Modal>
  )
}

function NewBlockModal({ open, onClose, figureId, sources, onDone }: {
  open: boolean; onClose: () => void; figureId: number | null
  sources: Source[]; onDone: () => void
}) {
  const [slot, setSlot] = useState('')
  const [filename, setFilename] = useState('')
  const [note, setNote] = useState('')
  const [sourceId, setSourceId] = useState<number | ''>('')
  const [err, setErr] = useState('')
  const submit = async () => {
    setErr('')
    try {
      await post(`/editor/figures/${figureId}/blocks`, {
        slot, filename, note, source_id: sourceId === '' ? null : sourceId,
      })
      onDone()
    } catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={open} title="登记图块（复合图的一个槽位）" onClose={onClose}>
      {err && <Banner kind="error">{err}</Banner>}
      <div className="form-row">
        <Field label="槽位名"><input value={slot} onChange={(e) => setSlot(e.target.value)} placeholder="如：左·框架图" /></Field>
        <Field label="文件名 *"><input value={filename} onChange={(e) => setFilename(e.target.value)} placeholder="如 framework-v3.svg" /></Field>
      </div>
      <Field label="初步来源（可在核查时调整）">
        <select value={sourceId} onChange={(e) => setSourceId(e.target.value ? Number(e.target.value) : '')}>
          <option value="">暂不关联</option>
          {sources.map((s) => <option key={s.id} value={s.id}>{s.key} {s.label}</option>)}
        </select>
      </Field>
      <Field label="备注"><input value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>登记图块</Button>
      </div>
    </Modal>
  )
}

function VerifyBlockModal({ block, sources, onClose, onDone }: {
  block: Block | null; sources: Source[]; onClose: () => void; onDone: () => void
}) {
  const [sourceId, setSourceId] = useState<number | ''>('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  if (block && sourceId === '' && block.source_id) setSourceId(block.source_id)
  if (!block) return null
  const submit = async () => {
    setErr('')
    if (sourceId === '') { setErr('请选择核实后的内容来源'); return }
    try {
      await post(`/editor/blocks/${block.id}/verify`, { source_id: sourceId, note })
      onDone()
    } catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={!!block} title={`核查图块来源：${block.filename}`} onClose={onClose}>
      {err && <Banner kind="error">{err}</Banner>}
      <Banner kind="info">
        编辑核实录入来源关系（不做图像自动识别）：同一照片换文件名仍指向同一来源，即继承该来源既有证据；
        内容不同则关联新来源，须补齐该来源的授权。
      </Banner>
      {block.replace_note && <Banner kind="warn">作者替换说明：{block.replace_note}</Banner>}
      <Field label="核实后的内容来源 *">
        <select value={sourceId} onChange={(e) => setSourceId(Number(e.target.value))}>
          <option value="">请选择</option>
          {sources.map((s) => <option key={s.id} value={s.id}>{s.key} {s.label}（{s.origin_label}）</option>)}
        </select>
      </Field>
      <Field label="核查备注"><input value={note} onChange={(e) => setNote(e.target.value)}
        placeholder="如：与 lab-photo-A.jpg 为同一照片，仅文件名变更" /></Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>确认核查</Button>
      </div>
    </Modal>
  )
}

function UnlinkModal({ unlink, onClose, run }: {
  unlink: { instId: number; block: Block } | null
  onClose: () => void
  run: (fn: () => Promise<any>) => Promise<void>
}) {
  const [note, setNote] = useState('编辑移除关联')
  if (!unlink) return null
  return (
    <Modal open={!!unlink} title={`移除实例与图块 ${unlink.block.filename} 的关联`} onClose={onClose}>
      <Banner kind="warn">
        移除为软删除留痕：实例立即回退待放行；存在未确认的移除关联时不能放行（防止误删导致缺证材料混入正式制作）。
      </Banner>
      <Field label="移除说明（留痕）"><input value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button variant="danger" onClick={() => {
          run(() => del(`/editor/instances/${unlink.instId}/blocks/${unlink.block.id}?note=${encodeURIComponent(note)}`))
          onClose()
        }}>确认移除（留痕）</Button>
      </div>
    </Modal>
  )
}

/* ---------------------------------------------------------------- 来源与证据 */

function SourcesTab({ data, run, reload }: {
  data: CandidateDetail
  run: (fn: () => Promise<any>) => Promise<void>
  reload: () => void
}) {
  const [showSource, setShowSource] = useState(false)
  return (
    <div>
      <div className="action-bar" style={{ marginTop: 0 }}>
        <Button onClick={() => setShowSource(true)}>＋ 核实录入内容来源</Button>
        <span className="field-hint">作者自有来源由作者声明；第三方来源须权利人许可（可复用总许可）。</span>
      </div>
      {!data.sources.length && <Empty text="尚未录入内容来源。" />}
      {data.sources.map((s) => (
        <Card key={s.id} title={`${s.key} · ${s.label}`} extra={
          <StatusPill label={s.origin_label} color={s.origin_type === 'author_own' ? 'blue' : 'gold'} />
        }>
          <div className="small muted" style={{ marginBottom: 8 }}>
            {s.origin_type === 'author_own'
              ? `权利人：作者 ${s.owner_author_name}`
              : `权利人：${s.rightsholder_name}（${s.rightsholder_institution}）`}
            {s.note && `　·　${s.note}`}
          </div>
          <div className="grid-2">
            <div>
              <div className="field-label" style={{ marginBottom: 6 }}>作者声明</div>
              {!s.declarations?.length && <div className="small muted">暂无声明</div>}
              {s.declarations?.map((d) => (
                <div key={d.id} className="cov-row">
                  <div className="cov-head">
                    <span>声明 #{d.id}</span>
                    <StatusPill label={d.status_label} color={d.status === 'active' ? 'green' : 'gray'} />
                  </div>
                  <ScopeView scope={d.scope} />
                </div>
              ))}
            </div>
            <div>
              <div className="field-label" style={{ marginBottom: 6 }}>权利人许可（总许可）</div>
              {!s.grants?.length && <div className="small muted">暂无许可</div>}
              {s.grants?.map((g) => (
                <div key={g.id} className="cov-row">
                  <div className="cov-head">
                    <span>许可 #{g.id}</span>
                    <StatusPill label={g.status_label} color={GRANT_STATUS_COLOR[g.status]} />
                  </div>
                  <ScopeView scope={g.scope} />
                  {g.revisions && g.revisions.length > 0 && (
                    <div className="small muted" style={{ marginTop: 4 }}>
                      变更留痕：{g.revisions.map((r) => `${r.at.slice(0, 10)} ${r.change_type}`).join('；')}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </Card>
      ))}
      <NewSourceModal open={showSource} onClose={() => setShowSource(false)} cid={data.id}
        onDone={() => { setShowSource(false); reload() }} />
    </div>
  )
}

function NewSourceModal({ open, onClose, cid, onDone }: {
  open: boolean; onClose: () => void; cid: number; onDone: () => void
}) {
  const [label, setLabel] = useState('')
  const [origin, setOrigin] = useState<'author_own' | 'third_party'>('author_own')
  const [rhId, setRhId] = useState<number | ''>('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const { data: rhs } = useAsync<{ rightsholders: { id: number; display_name: string; institution: string }[] }>(
    () => open ? get(`/editor/production/${cid}/rightsholders`) : Promise.resolve({ rightsholders: [] }), [open])

  const submit = async () => {
    setErr('')
    try {
      await post(`/editor/production/${cid}/sources`, {
        label, origin_type: origin, rightsholder_id: origin === 'third_party' ? (rhId || null) : null, note,
      })
      onDone()
    } catch (e) { setErr(errText(e)) }
  }
  return (
    <Modal open={open} title="核实录入内容来源（编辑核实，不做图像自动识别）" onClose={onClose}>
      {err && <Banner kind="error">{err}</Banner>}
      <Field label="来源名称 *"><input value={label} onChange={(e) => setLabel(e.target.value)}
        placeholder="如：实验室场景照片原图" /></Field>
      <Field label="来源类型">
        <span className="check-row">
          <label><input type="radio" checked={origin === 'author_own'} onChange={() => setOrigin('author_own')} /> 作者自有</label>
          <label><input type="radio" checked={origin === 'third_party'} onChange={() => setOrigin('third_party')} /> 第三方素材</label>
        </span>
      </Field>
      {origin === 'third_party' && (
        <Field label="权利人 *">
          <select value={rhId} onChange={(e) => setRhId(e.target.value ? Number(e.target.value) : '')}>
            <option value="">请选择权利人账号</option>
            {rhs?.rightsholders.map((r) => (
              <option key={r.id} value={r.id}>{r.display_name}（{r.institution}）</option>
            ))}
          </select>
        </Field>
      )}
      <Field label="核实备注"><textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      <div className="action-bar">
        <Button variant="secondary" onClick={onClose}>取消</Button>
        <Button onClick={submit}>录入来源</Button>
      </div>
    </Modal>
  )
}
