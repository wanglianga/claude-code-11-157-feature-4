import { useNavigate } from 'react-router-dom'
import { errText, get, post, MS_STATUS_COLOR } from '../api'
import { Banner, Button, Empty, Loading, StatusPill, useAsync } from '../components/ui'

export default function EditorDashboard() {
  const nav = useNavigate()
  const { data, loading, error } = useAsync<{ manuscripts: any[] }>(() => get('/editor/manuscripts'), [])
  const prod = useAsync<{ candidates: any[]; ready_manuscripts: any[] }>(() => get('/editor/production/candidates'), [])

  const createCandidate = async (mid: number) => {
    try {
      const c = await post<{ id: number }>(`/editor/manuscripts/${mid}/production-candidate`)
      prod.reload()
      nav(`/editor/production/${c.id}`)
    } catch (e) {
      alert(errText(e))
    }
  }

  return (
    <div>
      <div className="page-head">
        <h1>责任编辑工作台</h1>
        <p>仅显示当前分派给我的稿件；责任编辑变更后，原编辑的访问权限即时回收。</p>
      </div>
      {error && <Banner kind="error">{error}</Banner>}
      {loading ? <Loading /> : !data?.manuscripts.length ? <Empty text="当前没有分派给我的稿件。" /> : (
        <div className="item-list">
          {data.manuscripts.map((m) => (
            <div key={m.id} className="item-card" onClick={() => nav(`/editor/manuscripts/${m.id}`)}>
              <div className="ic-top">
                <div>
                  <div className="small muted mono">{m.code} · {m.direction}</div>
                  <div className="ic-title">{m.title}</div>
                </div>
                <StatusPill label={m.status_label} color={MS_STATUS_COLOR[m.status]} />
              </div>
              <div className="ic-meta">
                <span>作者：{m.author_real_name}（{m.author_institution}）</span>
                <span>轮次状态：{m.latest_round_label || '尚未开轮'}</span>
                <span>有效报告：{m.formal_report_count}</span>
              </div>
              <div className="ic-tags">
                <StatusPill label={m.anonymity_findings?.length ? '有匿名发现' : '匿名材料待检/已过'} color={m.anonymity_findings?.length ? 'orange' : 'blue'} />
                <span className="btn btn-secondary btn-sm">进入编务处理 →</span>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="page-head" style={{ marginTop: 28 }}>
        <h1 style={{ fontSize: 20 }}>插图使用许可 · 制作候选</h1>
        <p>已接收稿件可建立制作候选：登记复合图与图块来源、逐图块核查、按使用实例计算覆盖证明并制作放行。</p>
      </div>
      {prod.error && <Banner kind="error">{prod.error}</Banner>}
      {prod.loading ? <Loading /> : (
        <>
          {!!prod.data?.ready_manuscripts.length && (
            <Banner kind="info">
              以下已接收稿件可建立制作候选：
              {prod.data.ready_manuscripts.map((m) => (
                <Button key={m.manuscript_id} size="sm" style={{ marginLeft: 8 }}
                  onClick={() => createCandidate(m.manuscript_id)}>
                  为 {m.code} 建立制作候选
                </Button>
              ))}
            </Banner>
          )}
          {!prod.data?.candidates.length && !prod.data?.ready_manuscripts.length && (
            <Empty text="暂无制作候选；稿件经主编签发接收决定后可在此建立。" />
          )}
          <div className="item-list">
            {prod.data?.candidates.map((c) => (
              <div key={c.id} className="item-card" onClick={() => nav(`/editor/production/${c.id}`)}>
                <div className="ic-top">
                  <div>
                    <div className="small muted mono">制作候选 #{c.id} · {c.manuscript_code}</div>
                    <div className="ic-title">{c.manuscript_title}</div>
                  </div>
                  <StatusPill label={`实例 ${c.instance_count}`} color="blue" />
                </div>
                <div className="ic-meta">
                  <span>建立于 {c.created_at.slice(0, 10)}</span>
                  <span>已公开 {c.published_count}</span>
                  <span>待放行 {c.blocked_count}</span>
                </div>
                <div className="ic-tags">
                  <span className="btn btn-secondary btn-sm">进入核查与放行 →</span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
