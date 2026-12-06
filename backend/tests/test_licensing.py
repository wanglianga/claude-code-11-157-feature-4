"""插图使用许可（制作候选）规则测试：覆盖引擎、放行硬门、影响分析、权限隔离。"""
import pytest

from app.licensing_scenario import run_licensing_flow
from app.scenario import run_golden_flow
from tests.helpers import (
    accept,
    api,
    fix_and_pass_initial,
    invite,
    login,
    pending_assignment,
    release_all_round_reports,
    simple_report,
    submit_report,
)

JOURNAL = "图情学报"


def fast_accept(client, T, mid: int = 1):
    """把种子稿件快速推进到“已接收”（匿名通过→两人报告→建议→主编接收）。"""
    rv = fix_and_pass_initial(client, T, mid)
    r1 = rv["round_id"]
    invite(client, T, r1, "rev_wang")
    invite(client, T, r1, "rev_li")
    a_w = pending_assignment(client, T, "rev_wang", r1)
    a_l = pending_assignment(client, T, "rev_li", r1)
    accept(client, T, "rev_wang", a_w["assignment_id"])
    accept(client, T, "rev_li", a_l["assignment_id"])
    submit_report(client, T, "rev_wang", a_w["assignment_id"], simple_report("同意接收，图表清晰。"))
    submit_report(client, T, "rev_li", a_l["assignment_id"], simple_report("同意接收，无补充。"))
    release_all_round_reports(client, T, r1)
    api(client, "POST", f"/api/editor/rounds/{r1}/recommendation", T["editor_chen"]["token"],
        json={"recommendation": "accept", "rationale": "两份有效报告齐备，建议接收"})
    api(client, "POST", f"/api/chief/rounds/{r1}/decision", T["chief_zhou"]["token"],
        json={"decision": "accept", "letter": "经评审决定接收。", "requirements": []})


@pytest.fixture()
def prod(client, T):
    """已接收稿件 + 制作候选 + 复合图/来源/图块（B1 自有、B2 第三方）。"""
    fast_accept(client, T)
    tok_e = T["editor_chen"]["token"]
    if "rh_lens" not in T:
        token, user = login(client, "rh_lens")
        T["rh_lens"] = {"token": token, "user": user}
    c = api(client, "POST", "/api/editor/manuscripts/1/production-candidate", tok_e).json()
    cid = c["id"]
    fig = api(client, "POST", f"/api/editor/production/{cid}/figures", tok_e,
              json={"label": "图1", "title": "概念框架与实验室场景复合图"}).json()
    s1 = api(client, "POST", f"/api/editor/production/{cid}/sources", tok_e,
             json={"label": "自绘概念框架矢量图", "origin_type": "author_own"}).json()
    s2 = api(client, "POST", f"/api/editor/production/{cid}/sources", tok_e,
             json={"label": "实验室场景照片", "origin_type": "third_party",
                   "rightsholder_id": T["rh_lens"]["user"]["id"]}).json()
    b1 = api(client, "POST", f"/api/editor/figures/{fig['id']}/blocks", tok_e,
             json={"slot": "左·框架图", "filename": "framework-v3.svg", "source_id": s1["id"]}).json()
    b2 = api(client, "POST", f"/api/editor/figures/{fig['id']}/blocks", tok_e,
             json={"slot": "右·照片", "filename": "lab-photo-A.jpg", "source_id": s2["id"]}).json()
    api(client, "POST", f"/api/editor/blocks/{b1['id']}/verify", tok_e, json={"source_id": s1["id"]})
    api(client, "POST", f"/api/editor/blocks/{b2['id']}/verify", tok_e, json={"source_id": s2["id"]})
    return {"cid": cid, "fig": fig["id"], "s1": s1["id"], "s2": s2["id"],
            "b1": b1["id"], "b2": b2["id"], "T": T}


def declare(client, T, sid, languages=("zh", "en"), channels=("web", "print"),
            credit="", until="2027-03-01", frm="2026-03-01"):
    return api(client, "POST", f"/api/author/sources/{sid}/declarations", T["linzy"]["token"], json={
        "journals": [JOURNAL], "languages": list(languages), "channels": list(channels),
        "allow_adaptation": True, "valid_from": frm, "valid_until": until,
        "credit_requirement": credit,
    })


def request_and_confirm(client, T, sid, languages, channels, frm="2026-03-01", until="2026-12-31",
                        credit="", adaptation=True):
    g = api(client, "POST", f"/api/author/sources/{sid}/license-requests", T["linzy"]["token"], json={
        "journals": [JOURNAL], "languages": list(languages), "channels": list(channels),
        "allow_adaptation": adaptation, "valid_from": frm, "valid_until": until,
        "credit_requirement": credit, "request_note": "测试申请",
    }).json()
    api(client, "POST", f"/api/rh/grants/{g['id']}/confirm", T["rh_lens"]["token"], json={"note": "确认"})
    return g["id"]


def make_instance(client, T, P, language="zh", channel="web", planned="2026-06-01",
                  credit="", adapted=False, blocks=None, expect=200):
    return api(client, "POST", f"/api/editor/production/{P['cid']}/instances", T["editor_chen"]["token"],
               json={"position": "第3.1节 图1", "planned_date": planned, "journal": JOURNAL,
                     "language": language, "channel": channel, "adapted": adapted,
                     "credit_text": credit, "block_ids": blocks or [P["b1"], P["b2"]]}, expect=expect)


def test_candidate_requires_accepted_and_unique(client, T):
    """未接收稿件不能建制作候选；接收后不可重复建立。"""
    r = api(client, "POST", "/api/editor/manuscripts/1/production-candidate",
            T["editor_chen"]["token"], expect=409)
    assert "已接收" in r.json()["detail"]
    fast_accept(client, T)
    api(client, "POST", "/api/editor/manuscripts/1/production-candidate", T["editor_chen"]["token"])
    api(client, "POST", "/api/editor/manuscripts/1/production-candidate", T["editor_chen"]["token"], expect=409)


def test_no_piecing_two_partial_licenses(client, T, prod):
    """分别许可{中文,网页}与{英文,纸本}的两份证据，不能拼成{英文,网页}授权。"""
    declare(client, T, prod["s1"])
    request_and_confirm(client, T, prod["s2"], ("zh",), ("web",))      # 仅中文网页
    request_and_confirm(client, T, prod["s2"], ("en",), ("print",))    # 仅英文纸本
    inst = make_instance(client, T, prod, language="en", channel="web").json()
    assert inst["covered"] is False
    b2_check = [c for c in inst["checks"] if c["block_id"] == prod["b2"]][0]
    assert b2_check["covered"] is False and b2_check["missing"]
    r = api(client, "POST", f"/api/editor/instances/{inst['id']}/release",
            T["editor_chen"]["token"], expect=400)
    assert "授权证据不齐" in r.json()["detail"]


def test_blanket_license_reuse_and_single_evidence_rule(client, T, prod):
    """一份总许可确认后，同来源新实例立即核范围（无需再申请）；覆盖证明记录采用证据。"""
    declare(client, T, prod["s1"])
    gid = request_and_confirm(client, T, prod["s2"], ("zh", "en"), ("web", "print"))
    u1 = make_instance(client, T, prod, language="zh", channel="web").json()
    u2 = make_instance(client, T, prod, language="en", channel="print").json()
    assert u1["covered"] and u2["covered"]
    for u in (u1, u2):
        b2 = [c for c in u["checks"] if c["block_id"] == prod["b2"]][0]
        assert b2["evidence_type"] == "license" and b2["evidence_id"] == gid
    # 权利人无待确认任务（一份总许可服务多处使用）
    ov = api(client, "GET", "/api/rh/overview", T["rh_lens"]["token"]).json()
    assert ov["task_count"] == 0 and len(ov["active_grants"]) == 1


def test_expiry_boundary_inclusive(client, T, prod):
    """拟公开日期=许可期限止当天有效；超出一天即缺“公开日期”维度。"""
    declare(client, T, prod["s1"])
    request_and_confirm(client, T, prod["s2"], ("en",), ("web",), frm="2026-03-10", until="2026-09-10")
    ok = make_instance(client, T, prod, language="en", planned="2026-09-10").json()
    assert ok["covered"], "期限止当天应判定覆盖"
    api(client, "POST", f"/api/editor/instances/{ok['id']}/release", T["editor_chen"]["token"])
    late = make_instance(client, T, prod, language="en", planned="2026-09-11").json()
    assert late["covered"] is False
    b2 = [c for c in late["checks"] if c["block_id"] == prod["b2"]][0]
    assert any(m["dim"] == "date" for m in b2["missing"])
    api(client, "POST", f"/api/editor/instances/{late['id']}/release", T["editor_chen"]["token"], expect=400)


def test_narrow_impact_reverts_unpublished_keeps_published(client, T, prod):
    """总许可缩窄：未公开依赖失去覆盖即回退；已公开事实保留；缩窄不能扩大范围。"""
    declare(client, T, prod["s1"])
    gid = request_and_confirm(client, T, prod["s2"], ("zh", "en"), ("web", "print"))
    u1 = make_instance(client, T, prod, language="zh", channel="web").json()
    u2 = make_instance(client, T, prod, language="zh", channel="print").json()
    for u in (u1, u2):
        api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"])
    api(client, "POST", f"/api/editor/instances/{u1['id']}/publish", T["editor_chen"]["token"])
    # 扩范围缩窄 → 400
    api(client, "POST", f"/api/rh/grants/{gid}/narrow", T["rh_lens"]["token"], json={
        "journals": [JOURNAL, "另一期刊"], "languages": ["zh", "en"], "channels": ["web", "print"],
        "allow_adaptation": True, "valid_from": "2026-03-01", "valid_until": "2026-12-31",
    }, expect=400)
    # 缩为仅中文网页
    r = api(client, "POST", f"/api/rh/grants/{gid}/narrow", T["rh_lens"]["token"], json={
        "journals": [JOURNAL], "languages": ["zh"], "channels": ["web"],
        "allow_adaptation": True, "valid_from": "2026-03-01", "valid_until": "2026-12-31",
        "note": "缩为仅中文网页",
    }).json()
    assert u2["code"] in r["impact"]["reverted"]
    assert u1["code"] in r["impact"]["published_kept"]
    detail = api(client, "GET", f"/api/editor/production/{prod['cid']}", T["editor_chen"]["token"]).json()
    by_code = {i["code"]: i for i in detail["instances"]}
    assert by_code[u2["code"]]["status"] == "pending"
    assert by_code[u1["code"]]["status"] == "published"
    # 回退后的实例不能放行（渠道不再覆盖）
    api(client, "POST", f"/api/editor/instances/{u2['id']}/release", T["editor_chen"]["token"], expect=400)


def test_withdraw_declaration_impact(client, T, prod):
    """作者撤回自有声明：依赖它的未公开实例失去覆盖回退；已公开保留。"""
    d = declare(client, T, prod["s1"]).json()
    request_and_confirm(client, T, prod["s2"], ("zh",), ("web",))
    u1 = make_instance(client, T, prod).json()
    api(client, "POST", f"/api/editor/instances/{u1['id']}/release", T["editor_chen"]["token"])
    r = api(client, "POST", f"/api/author/declarations/{d['id']}/withdraw", T["linzy"]["token"]).json()
    assert u1["code"] in r["impact"]["reverted"]
    inst = api(client, "GET", f"/api/editor/production/{prod['cid']}", T["editor_chen"]["token"]).json()
    assert inst["instances"][0]["status"] == "pending"
    api(client, "POST", f"/api/editor/instances/{u1['id']}/release", T["editor_chen"]["token"], expect=400)


def test_unlink_protection_and_restore(client, T, prod):
    """编辑误删图块关联：已放行实例回退；存在未确认移除关联时不能放行；恢复后可放行。"""
    declare(client, T, prod["s1"])
    request_and_confirm(client, T, prod["s2"], ("zh",), ("web",))
    u = make_instance(client, T, prod).json()
    api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"])
    # 误删关联 → 回退 + 留痕
    r = api(client, "DELETE", f"/api/editor/instances/{u['id']}/blocks/{prod['b2']}?note=误删演示",
            T["editor_chen"]["token"]).json()
    assert r["status"] == "pending" and r["pending_removed_count"] == 1
    # 表面只剩 B1（已覆盖），但放行被误删保护拦截
    blocked = api(client, "POST", f"/api/editor/instances/{u['id']}/release",
                  T["editor_chen"]["token"], expect=400)
    assert "已移除" in blocked.json()["detail"]
    # 恢复关联 → 可放行
    r2 = api(client, "POST", f"/api/editor/instances/{u['id']}/blocks/{prod['b2']}",
             T["editor_chen"]["token"]).json()
    assert r2["pending_removed_count"] == 0 and r2["covered"]
    api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"])
    # 再次移除并“确认移除”→ 组成确定后可放行
    api(client, "DELETE", f"/api/editor/instances/{u['id']}/blocks/{prod['b2']}", T["editor_chen"]["token"])
    api(client, "POST", f"/api/editor/instances/{u['id']}/dismiss-removed", T["editor_chen"]["token"])
    r3 = api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"]).json()
    assert r3["status"] == "released"


def test_replace_block_same_source_inherits_evidence(client, T, prod):
    """同一照片换文件名：编辑核实仍指同一来源→既有证据继承；不同来源→须补新证据。"""
    declare(client, T, prod["s1"])
    request_and_confirm(client, T, prod["s2"], ("zh",), ("web",))
    u = make_instance(client, T, prod).json()
    api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"])
    # 换文件名（实为同一照片）→ 回退待核查
    api(client, "POST", f"/api/author/blocks/{prod['b2']}/replace", T["linzy"]["token"],
        json={"filename": "photo-final.jpg", "note": "同一实验室照片重新导出，仅文件名变更"})
    inst = api(client, "GET", f"/api/editor/production/{prod['cid']}", T["editor_chen"]["token"]).json()
    assert inst["instances"][0]["status"] == "pending"
    # 编辑核实仍为同一来源 → 证据继承，重新放行
    api(client, "POST", f"/api/editor/blocks/{prod['b2']}/verify", T["editor_chen"]["token"],
        json={"source_id": prod["s2"], "note": "核实为同一照片，仅文件名变更"})
    r = api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"]).json()
    assert r["status"] == "released"
    # 替换为不同内容（新来源）→ 须补新证据
    api(client, "POST", f"/api/author/blocks/{prod['b1']}/replace", T["linzy"]["token"],
        json={"filename": "framework-v4.svg", "note": "重绘框架图"})
    s3 = api(client, "POST", f"/api/editor/production/{prod['cid']}/sources", T["editor_chen"]["token"],
             json={"label": "重绘框架图（新作品）", "origin_type": "author_own"}).json()
    api(client, "POST", f"/api/editor/blocks/{prod['b1']}/verify", T["editor_chen"]["token"],
        json={"source_id": s3["id"]})
    blocked = api(client, "POST", f"/api/editor/instances/{u['id']}/release",
                  T["editor_chen"]["token"], expect=400)
    assert "授权证据不齐" in blocked.json()["detail"]
    declare(client, T, s3["id"])
    api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"])


def test_credit_requirement_checked(client, T, prod):
    """拟署名文字须包含证据的署名要求，否则缺“署名文字”维度；建议署名按当前图块合成。"""
    declare(client, T, prod["s1"], credit="图：林知远")
    request_and_confirm(client, T, prod["s2"], ("zh",), ("web",), credit="照片：©棱镜图片社")
    u = make_instance(client, T, prod, credit="").json()
    assert u["covered"] is False
    dims = {m["dim"] for c in u["checks"] for m in c["missing"]}
    assert "credit" in dims
    assert u["suggested_credit"] == "图：林知远；照片：©棱镜图片社"
    api(client, "PUT", f"/api/author/instances/{u['id']}/credit", T["linzy"]["token"],
        json={"credit_text": u["suggested_credit"]})
    r = api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"]).json()
    assert r["status"] == "released"


def test_publish_requires_released_and_survives(client, T, prod):
    """未放行不能公开；公开后许可撤回不影响历史事实；重复公开 409。"""
    declare(client, T, prod["s1"])
    gid = request_and_confirm(client, T, prod["s2"], ("zh",), ("web",))
    u = make_instance(client, T, prod).json()
    api(client, "POST", f"/api/editor/instances/{u['id']}/publish", T["editor_chen"]["token"], expect=409)
    api(client, "POST", f"/api/editor/instances/{u['id']}/release", T["editor_chen"]["token"])
    r = api(client, "POST", f"/api/editor/instances/{u['id']}/publish", T["editor_chen"]["token"]).json()
    assert r["status"] == "published" and len(r["published_evidence"]) == 2
    api(client, "POST", f"/api/editor/instances/{u['id']}/publish", T["editor_chen"]["token"], expect=409)
    wd = api(client, "POST", f"/api/rh/grants/{gid}/withdraw", T["rh_lens"]["token"], json={}).json()
    assert u["code"] in wd["impact"]["published_kept"]
    inst = api(client, "GET", f"/api/editor/production/{prod['cid']}", T["editor_chen"]["token"]).json()
    assert inst["instances"][0]["status"] == "published"


def test_permissions_and_isolation(client, T, prod):
    """角色隔离：作者/权利人不能进编辑接口；非责任编辑 403；权利人只见许可不见正文。"""
    cid = prod["cid"]
    api(client, "GET", f"/api/editor/production/{cid}", T["linzy"]["token"], expect=403)
    api(client, "GET", "/api/editor/production/candidates", T["rh_lens"]["token"], expect=403)
    api(client, "GET", f"/api/editor/production/{cid}", T["editor_gu"]["token"], expect=403)
    api(client, "GET", f"/api/author/production/{cid}", T["editor_chen"]["token"], expect=403)
    api(client, "GET", "/api/rh/overview", T["linzy"]["token"], expect=403)
    # 作者不能替权利人确认许可
    declare(client, T, prod["s1"])
    g = api(client, "POST", f"/api/author/sources/{prod['s2']}/license-requests", T["linzy"]["token"],
            json={"journals": [JOURNAL], "languages": ["zh"], "channels": ["web"],
                  "allow_adaptation": True, "valid_from": "2026-03-01", "valid_until": "2026-12-31"}).json()
    api(client, "POST", f"/api/rh/grants/{g['id']}/confirm", T["linzy"]["token"], expect=403)
    # 权利人视图不含稿件正文
    ov = api(client, "GET", "/api/rh/overview", T["rh_lens"]["token"]).text
    assert "证据功能与可读性" not in ov and "摘要" not in ov
    # 未登录 401
    r = client.get(f"/api/editor/production/{cid}")
    assert r.status_code == 401


def test_licensing_scenario_e2e(client):
    """黄金剧本（接收）+ 插图许可演示剧本全量检查点端到端回归。"""
    flow = run_golden_flow(client, log=lambda *_a, **_k: None)
    flow = run_licensing_flow(client, log=lambda *_a, **_k: None, flow=flow)
    failed = [c for c in flow.checks if not c["ok"]]
    assert not failed, f"许可剧本失败项：{[c['name'] for c in failed]}"
