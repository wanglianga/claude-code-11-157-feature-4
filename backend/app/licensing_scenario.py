"""插图使用许可演示剧本：接黄金剧本（J2026-001 已接收）之后运行。

演示时序（本平台只采用“可复用总许可”一种证据组织协议）：
- 第9日  建制作候选；登记复合图/来源/图块；实例 U1；作者自有声明；申请六个月总许可 G1
- 第10日 权利人确认 G1（申请后 1 个逻辑日）；编辑逐图块核查；放行 U1；U2 登记即覆盖
- 第11日 U1 公开（历史事实）；登记 U3 与 U5（中文纸本）
- 第12日 登记 U4；核验“四处同图中文网页分别在四天进入制作”的等待：U1 等 1 天、U2-U4 等 0 天
- 第13日 G1 缩为仅中文网页：U5 回退、U1 已公开保留；U6（英文网页）阻塞——不因“曾经有效”放过；申请 G2
- 第14日 确认 G2；U6 补署名放行；申请 G3（中文网页+纸本，与 G1 范围交叉）
- 第15日 确认 G3：U5 恢复放行；U7（期限止当天）放行、U8（超期一天）阻塞；撤回 G1：交叉范围内实例不受影响
- 第16日 图块替换：同一照片换文件名（核实后继承证据）；换不同内容（新来源须补证，其他图块证据保留）
- 第17日 编辑误删图块关联（误删保护+恢复）；作者撤回自有声明（回退+重新声明恢复）；终态核验
"""
from app.scenario import Flow

JOURNAL = "图情学报"
CREDIT_AUTHOR = "图：林知远"
CREDIT_LENS = "照片：©棱镜图片社"
CREDIT_LENS_EN = "Photo: ©Prism Images"
CREDIT_U1 = f"{CREDIT_AUTHOR}；{CREDIT_LENS}"


def _inst_by_code(detail: dict, code: str) -> dict:
    return [i for i in detail["instances"] if i["code"] == code][0]


def _block_check(inst: dict, block_id: int) -> dict:
    return [c for c in inst["checks"] if c["block_id"] == block_id][0]


def run_licensing_flow(client, log=print, flow: Flow | None = None) -> Flow:
    f = flow or Flow(client, log)
    if "rh_lens" not in f.tokens:
        f.login("rh_lens")
    E = "editor_chen"
    A = "linzy"
    R = "rh_lens"

    log("\n" + "=" * 78)
    log("插图使用许可办理 · 演示剧本（可复用总许可协议）")
    log("=" * 78)

    # ---------------------------------------------------------------- 第9日：建候选 / 登记 / 申请
    f.adv(to="2026-03-10T09:00:00")
    log("\n[第9日] 编辑建立制作候选，登记复合图、来源与图块；作者补证")
    c = f.call("POST", "/api/editor/manuscripts/1/production-candidate", who=E).json()
    cid = c["id"]
    f.check("已接收稿件成功建立制作候选", c["manuscript_code"] == "J2026-001")
    f.call("POST", "/api/editor/manuscripts/1/production-candidate", who=E, expect=409)
    f.check("重复建立制作候选被 409 拒绝", True)

    fig = f.call("POST", f"/api/editor/production/{cid}/figures", who=E,
                 json={"label": "图1", "title": "证据功能概念框架与实验室场景复合图",
                       "note": "左为作者自绘框架图，右为第三方照片"}).json()
    s1 = f.call("POST", f"/api/editor/production/{cid}/sources", who=E,
                json={"label": "自绘概念框架矢量图（作者原创）", "origin_type": "author_own",
                      "note": "编辑核实：作者课堂自绘，无第三方成分"}).json()
    s2 = f.call("POST", f"/api/editor/production/{cid}/sources", who=E,
                json={"label": "实验室场景照片（棱镜图片社版权）", "origin_type": "third_party",
                      "rightsholder_id": f.users[R]["id"],
                      "note": "编辑核实：照片来自棱镜图片社图库，权利人为沈望舒"}).json()
    f.check("编辑核实录入两个来源（自有/第三方）", s1["origin_type"] == "author_own"
            and s2["origin_type"] == "third_party" and s2["rightsholder_name"] == "沈望舒")

    b1 = f.call("POST", f"/api/editor/figures/{fig['id']}/blocks", who=E,
                json={"slot": "左·框架图", "filename": "framework-v3.svg", "source_id": s1["id"]}).json()
    b2 = f.call("POST", f"/api/editor/figures/{fig['id']}/blocks", who=E,
                json={"slot": "右·照片", "filename": "lab-photo-A.jpg", "source_id": s2["id"]}).json()
    B1, B2 = b1["id"], b2["id"]

    u1 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "第3.1节 图1", "planned_date": "2026-03-12", "journal": JOURNAL,
                      "language": "zh", "channel": "web", "adapted": False,
                      "credit_text": "", "block_ids": [B1, B2]}).json()
    U1 = u1["id"]
    f.check("U1 登记即阻塞：两个图块均无有效授权证据",
            u1["covered"] is False and all(not c["covered"] for c in u1["checks"]))
    r = f.call("POST", f"/api/editor/instances/{U1}/release", who=E, expect=400)
    f.check("缺证材料不能混入正式制作（放行 400）", "授权证据不齐" in r.json()["detail"],
            r.json()["detail"][:60])

    d1 = f.call("POST", f"/api/author/sources/{s1['id']}/declarations", who=A,
                json={"journals": [JOURNAL], "languages": ["zh", "en"], "channels": ["web", "print"],
                      "allow_adaptation": True, "valid_from": "2026-03-10", "valid_until": "2027-03-10",
                      "credit_requirement": CREDIT_AUTHOR}).json()
    f.check("作者提交自有声明 D1（自有框架图）", d1["status"] == "active")

    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u1v = _inst_by_code(detail, "U-0001")
    b1c = _block_check(u1v, B1)
    f.check("声明后 B1 仅剩“署名文字”维度缺失（拟署名为空）",
            not b1c["covered"] and [m["dim"] for m in b1c["missing"]] == ["credit"])
    f.check("系统按当前图块合成建议署名", CREDIT_AUTHOR in u1v["suggested_credit"])

    f.call("PUT", f"/api/author/instances/{U1}/credit", who=A, json={"credit_text": CREDIT_U1})
    g1 = f.call("POST", f"/api/author/sources/{s2['id']}/license-requests", who=A,
                json={"journals": [JOURNAL], "languages": ["zh", "en"], "channels": ["web", "print"],
                      "allow_adaptation": True, "valid_from": "2026-03-11", "valid_until": "2026-09-11",
                      "credit_requirement": CREDIT_LENS,
                      "request_note": "申请六个月可复用总许可，覆盖本刊中英文网页与纸本"}).json()
    G1 = g1["id"]
    f.check("作者为第三方照片发起六个月总许可申请 G1", g1["status"] == "requested")
    f.call("POST", f"/api/author/sources/{s2['id']}/license-requests", who=A,
           json={"journals": [JOURNAL], "languages": ["zh"], "channels": ["web"],
                 "valid_from": "2026-03-11", "valid_until": "2026-09-11"}, expect=409)
    f.check("同一来源重复申请被 409 拒绝", True)
    ov = f.call("GET", "/api/rh/overview", who=R).json()
    f.check("权利人任务列表出现 1 份待确认申请", ov["task_count"] == 1
            and ov["requests"][0]["id"] == G1)
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u1v = _inst_by_code(detail, "U-0001")
    b2c = _block_check(u1v, B2)
    f.check("B2 仍阻塞并提示有待确认申请（可从阻塞实例追到缺失维度）",
            not b2c["covered"] and b2c["missing"][0]["dim"] == "no_evidence"
            and "待权利人确认" in b2c["missing"][0]["detail"])

    # ---------------------------------------------------------------- 第10日：确认 G1 → U1 放行；U2 立即覆盖
    f.adv(to="2026-03-11T09:00:00")
    log("\n[第10日] 权利人确认总许可 G1（申请后 1 个逻辑日）；编辑核查图块并放行 U1；登记 U2")
    g1c = f.call("POST", f"/api/rh/grants/{G1}/confirm", who=R,
                 json={"note": "同意六个月总许可，范围如申请"}).json()
    f.check("权利人确认 G1，许可生效", g1c["status"] == "confirmed"
            and g1c["responded_at"].startswith("2026-03-11"))
    ov = f.call("GET", "/api/rh/overview", who=R).json()
    f.check("确认后权利人待办清零", ov["task_count"] == 0 and len(ov["active_grants"]) == 1)

    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u1v = _inst_by_code(detail, "U-0001")
    f.check("U1 全部维度覆盖（声明 D1 + 总许可 G1）", u1v["covered"] is True
            and u1v["first_covered_at"].startswith("2026-03-11"))
    r = f.call("POST", f"/api/editor/instances/{U1}/release", who=E, expect=400)
    f.check("图块未经编辑核查时不能放行", "未经编辑核查" in r.json()["detail"])
    f.call("POST", f"/api/editor/blocks/{B1}/verify", who=E, json={"source_id": s1["id"], "note": "核查通过"})
    f.call("POST", f"/api/editor/blocks/{B2}/verify", who=E, json={"source_id": s2["id"], "note": "核查通过"})
    u1r = f.call("POST", f"/api/editor/instances/{U1}/release", who=E).json()
    f.check("核查后 U1 制作放行", u1r["status"] == "released" and u1r["released_at"].startswith("2026-03-11"))

    u2 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "第4.2节 图1（重排引用）", "planned_date": "2026-03-13",
                      "journal": JOURNAL, "language": "zh", "channel": "web", "adapted": False,
                      "credit_text": CREDIT_U1, "block_ids": [B1, B2]}).json()
    U2 = u2["id"]
    f.check("U2 登记即覆盖：总许可核范围，无需再次索证",
            u2["covered"] is True and u2["first_covered_at"][:10] == u2["created_at"][:10])
    f.call("POST", f"/api/editor/instances/{U2}/release", who=E)
    ov = f.call("GET", "/api/rh/overview", who=R).json()
    f.check("第二处使用没有产生新的权利人任务", ov["task_count"] == 0
            and len(ov["active_grants"]) == 1)

    # ---------------------------------------------------------------- 第11日：U1 公开；U3
    f.adv(to="2026-03-12T09:00:00")
    log("\n[第11日] U1 到达拟公开日期标记公开；登记 U3（中文网页）")
    u1p = f.call("POST", f"/api/editor/instances/{U1}/publish", who=E).json()
    f.check("U1 公开并归档公开时证据快照", u1p["status"] == "published"
            and len(u1p["published_evidence"]) == 2)
    u3 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "网络首发单页", "planned_date": "2026-03-14", "journal": JOURNAL,
                      "language": "zh", "channel": "web", "adapted": False,
                      "credit_text": CREDIT_U1, "block_ids": [B1, B2]}).json()
    U3 = u3["id"]
    f.check("U3 登记即覆盖（总许可核范围）", u3["covered"])
    f.call("POST", f"/api/editor/instances/{U3}/release", who=E)

    # ---------------------------------------------------------------- 第12日：U4、U5（纸本）；等待统计
    f.adv(to="2026-03-13T09:00:00")
    log("\n[第12日] 登记 U4（中文网页）与 U5（中文纸本）；核验四处同图中文网页使用的等待时间")
    u4 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "网页专题集锦", "planned_date": "2026-03-15", "journal": JOURNAL,
                      "language": "zh", "channel": "web", "adapted": False,
                      "credit_text": CREDIT_U1, "block_ids": [B1, B2]}).json()
    U4 = u4["id"]
    u5 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "纸本版 第3.1节", "planned_date": "2026-03-20", "journal": JOURNAL,
                      "language": "zh", "channel": "print", "adapted": False,
                      "credit_text": CREDIT_U1, "block_ids": [B1, B2]}).json()
    U5 = u5["id"]
    f.check("U4（网页）与 U5（纸本）均被总许可覆盖", u4["covered"] and u5["covered"])
    f.call("POST", f"/api/editor/instances/{U4}/release", who=E)
    f.call("POST", f"/api/editor/instances/{U5}/release", who=E)
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    waits = {i["code"]: (i["created_at"][:10], (i["first_covered_at"] or "")[:10]) for i in detail["instances"]}
    f.check("四处同图中文网页使用分别在四天进入制作（U1-U4）",
            [w[0] for w in [waits["U-0001"], waits["U-0002"], waits["U-0003"], waits["U-0004"]]]
            == ["2026-03-10", "2026-03-11", "2026-03-12", "2026-03-13"])
    f.check("总许可路：首处等 1 个逻辑日，后三处登记即覆盖（等 0 天）",
            waits["U-0001"] == ("2026-03-10", "2026-03-11")
            and waits["U-0002"][0] == waits["U-0002"][1]
            and waits["U-0003"][0] == waits["U-0003"][1]
            and waits["U-0004"][0] == waits["U-0004"][1],
            f"waits={waits}")
    f.check("四处使用实际证据为同一份总许可 G1（各附覆盖证明）",
            all(any(c["evidence_type"] == "license" and c["evidence_id"] == G1 for c in i["checks"])
                for i in detail["instances"] if i["code"] in ("U-0001", "U-0002", "U-0003", "U-0004")))

    # ---------------------------------------------------------------- 第13日：G1 缩窄；U6 阻塞；申请 G2
    f.adv(to="2026-03-14T09:00:00")
    log("\n[第13日] 权利人把 G1 缩为仅中文网页；登记英文网页实例 U6（不因曾经有效放过）")
    nar = f.call("POST", f"/api/rh/grants/{G1}/narrow", who=R,
                 json={"journals": [JOURNAL], "languages": ["zh"], "channels": ["web"],
                       "allow_adaptation": True, "valid_from": "2026-03-11", "valid_until": "2026-09-11",
                       "note": "图片社策略调整：纸本与英文另行授权"}).json()
    imp = nar["impact"]
    f.check("缩窄影响定位：U5（中文纸本未公开）回退待放行",
            "U-0005" in imp["reverted"], str(imp))
    f.check("缩窄影响定位：U2/U3/U4（中文网页）不受影响照常制作",
            all(c in imp["still_covered"] for c in ("U-0002", "U-0003", "U-0004")))
    f.check("缩窄影响定位：U1 已公开事实保留", "U-0001" in imp["published_kept"])
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    f.check("U5 状态为待放行并注明回退原因",
            _inst_by_code(detail, "U-0005")["status"] == "pending"
            and "缩窄" in _inst_by_code(detail, "U-0005")["status_note"])
    r = f.call("POST", f"/api/editor/instances/{U5}/release", who=E, expect=400)
    f.check("U5 缺渠道维度不能再放行", "渠道" in r.json()["detail"])

    u6 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "英文网页版 第3.1节", "planned_date": "2026-03-16", "journal": JOURNAL,
                      "language": "en", "channel": "web", "adapted": False,
                      "credit_text": CREDIT_U1, "block_ids": [B1, B2]}).json()
    U6 = u6["id"]
    b2c = _block_check(u6, B2)
    f.check("U6（英文网页）阻塞：G1 已缩为仅中文，不因“曾经有效”放过",
            not b2c["covered"] and any(m["dim"] == "language" for m in b2c["missing"]))
    g1view = [g for g in f.call("GET", "/api/rh/overview", who=R).json()["active_grants"] if g["id"] == G1][0]
    f.check("G1 历史留痕可见“曾经含英文”，但当前范围仅中文",
            any(rev["change_type"] == "confirm" and "en" in rev["snapshot"]["languages"]
                for rev in g1view["revisions"])
            and g1view["scope"]["languages"] == ["zh"])

    g2 = f.call("POST", f"/api/author/sources/{s2['id']}/license-requests", who=A,
                json={"journals": [JOURNAL], "languages": ["en"], "channels": ["web"],
                      "allow_adaptation": True, "valid_from": "2026-03-15", "valid_until": "2026-09-15",
                      "credit_requirement": CREDIT_LENS_EN,
                      "request_note": "补齐英文网页真正授权"}).json()
    G2 = g2["id"]
    f.check("作者为英文网页申请真正授权 G2", g2["status"] == "requested")

    # ---------------------------------------------------------------- 第14日：确认 G2；U6 放行；申请 G3
    f.adv(to="2026-03-15T09:00:00")
    log("\n[第14日] 权利人确认 G2；U6 补署名后放行；申请 G3（与 G1 范围交叉）")
    f.call("POST", f"/api/rh/grants/{G2}/confirm", who=R, json={"note": "同意英文网页许可"})
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u6v = _inst_by_code(detail, "U-0006")
    b2c = _block_check(u6v, B2)
    g2cand = [c for c in b2c["candidates"] if c["evidence_id"] == G2][0]
    f.check("G2 确认后 U6 仅差署名维度（候选证据 G2 缺口可逐项追到）",
            not b2c["covered"] and [m["dim"] for m in g2cand["missing"]] == ["credit"])
    f.call("PUT", f"/api/author/instances/{U6}/credit", who=A,
           json={"credit_text": f"{CREDIT_AUTHOR}；{CREDIT_LENS_EN}"})
    f.call("POST", f"/api/editor/instances/{U6}/release", who=E)
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    f.check("U6 补齐真正授权后放行", _inst_by_code(detail, "U-0006")["status"] == "released")

    g3 = f.call("POST", f"/api/author/sources/{s2['id']}/license-requests", who=A,
                json={"journals": [JOURNAL], "languages": ["zh"], "channels": ["web", "print"],
                      "allow_adaptation": True, "valid_from": "2026-03-10", "valid_until": "2026-06-15",
                      "credit_requirement": CREDIT_LENS,
                      "request_note": "补发中文网页+纸本许可（与 G1 范围交叉）"}).json()
    G3 = g3["id"]

    # ---------------------------------------------------------------- 第15日：确认 G3；到期边界；撤回 G1
    f.adv(to="2026-03-16T09:00:00")
    log("\n[第15日] 确认 G3 → U5 恢复；许可刚好到期边界；撤回 G1（交叉范围互不影响）")
    f.call("POST", f"/api/rh/grants/{G3}/confirm", who=R, json={"note": "同意中文网页与纸本许可"})
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u5v = _inst_by_code(detail, "U-0005")
    b2c = _block_check(u5v, B2)
    f.check("U5 由 G3 单份完整覆盖（非 G1+G3 拼合）",
            u5v["covered"] and b2c["evidence_id"] == G3)
    f.call("POST", f"/api/editor/instances/{U5}/release", who=E)

    u7 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "英文网页存档页", "planned_date": "2026-09-15", "journal": JOURNAL,
                      "language": "en", "channel": "web", "adapted": False,
                      "credit_text": f"{CREDIT_AUTHOR}；{CREDIT_LENS_EN}", "block_ids": [B1, B2]}).json()
    U7 = u7["id"]
    f.check("许可刚好到期当天：拟公开=期限止日判定覆盖", u7["covered"] is True)
    f.call("POST", f"/api/editor/instances/{U7}/release", who=E)
    u8 = f.call("POST", f"/api/editor/production/{cid}/instances", who=E,
                json={"position": "英文网页镜像页", "planned_date": "2026-09-16", "journal": JOURNAL,
                      "language": "en", "channel": "web", "adapted": False,
                      "credit_text": f"{CREDIT_AUTHOR}；{CREDIT_LENS_EN}", "block_ids": [B1, B2]}).json()
    U8 = u8["id"]
    b2c = _block_check(u8, B2)
    f.check("拟公开超出期限一天：缺“公开日期”维度，不能放行",
            not u8["covered"] and any(m["dim"] == "date" for m in b2c["missing"]))
    f.call("POST", f"/api/editor/instances/{U8}/release", who=E, expect=400)

    wd = f.call("POST", f"/api/rh/grants/{G1}/withdraw", who=R,
                json={"note": "旧总许可到期前整合收回"}).json()
    f.check("撤回 G1：交叉范围内的 U2/U3/U4/U5 由 G3 独立支撑，不受影响",
            wd["impact"]["reverted"] == []
            and all(c in wd["impact"]["still_covered"] for c in ("U-0002", "U-0003", "U-0004", "U-0005")))
    f.check("撤回 G1：U1 已公开事实保留", "U-0001" in wd["impact"]["published_kept"])
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u2v = _inst_by_code(detail, "U-0002")
    f.check("U2 的采用证据已切换为 G3（两份交叉各自独立成立）",
            _block_check(u2v, B2)["evidence_id"] == G3)

    # ---------------------------------------------------------------- 第16日：图块替换
    f.adv(to="2026-03-17T09:00:00")
    log("\n[第16日] 图块替换：同一照片换文件名（继承证据）；换不同内容（新来源补证）")
    f.call("POST", f"/api/author/blocks/{B2}/replace", who=A,
           json={"filename": "photo-final.jpg", "note": "同一实验室照片重新导出，仅文件名变更"})
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    back = [i["code"] for i in detail["instances"] if i["status"] == "pending"
            and i["code"] not in ("U-0008",)]
    f.check("替换后依赖 B2 的已放行实例回退待核查（U2-U7）",
            set(back) == {"U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007"}, str(back))
    f.call("POST", f"/api/editor/blocks/{B2}/verify", who=E,
           json={"source_id": s2["id"], "note": "编辑核实：与 lab-photo-A.jpg 为同一照片，仅文件名变更"})
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    f.check("同一照片换文件名：核实同来源后既有许可直接继承，无需重新索证",
            all(i["covered"] for i in detail["instances"] if i["code"] in
                ("U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007")))
    for code in ("U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007"):
        iid = _inst_by_code(detail, code)["id"]
        f.call("POST", f"/api/editor/instances/{iid}/release", who=E)

    f.call("POST", f"/api/author/blocks/{B1}/replace", who=A,
           json={"filename": "framework-v4.svg", "note": "按主编建议重绘框架图（新作品）"})
    s3 = f.call("POST", f"/api/editor/production/{cid}/sources", who=E,
                json={"label": "重绘概念框架图 V4（作者新作品）", "origin_type": "author_own",
                      "note": "编辑核实：内容与 V3 不同，属新来源"}).json()
    f.call("POST", f"/api/editor/blocks/{B1}/verify", who=E,
           json={"source_id": s3["id"], "note": "核实为新作品，关联新来源"})
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    blocked = [i["code"] for i in detail["instances"] if not i["covered"] and i["status"] != "published"]
    f.check("B1 换新来源后相关实例阻塞（S3 尚无声明），B2 许可保留不受影响",
            set(blocked) == {"U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007", "U-0008"},
            str(blocked))
    d2 = f.call("POST", f"/api/author/sources/{s3['id']}/declarations", who=A,
                json={"journals": [JOURNAL], "languages": ["zh", "en"], "channels": ["web", "print"],
                      "allow_adaptation": True, "valid_from": "2026-03-10", "valid_until": "2027-03-10",
                      "credit_requirement": CREDIT_AUTHOR}).json()
    D2 = d2["id"]
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    u2v = _inst_by_code(detail, "U-0002")
    f.check("新来源补声明后恢复覆盖；署名按最终选用图块重新合成",
            u2v["covered"] and CREDIT_AUTHOR in u2v["suggested_credit"]
            and CREDIT_LENS in u2v["suggested_credit"])
    for code in ("U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007"):
        iid = _inst_by_code(detail, code)["id"]
        f.call("POST", f"/api/editor/instances/{iid}/release", who=E)

    # ---------------------------------------------------------------- 第17日：误删关联 / 撤回声明
    f.adv(to="2026-03-18T09:00:00")
    log("\n[第17日] 编辑误删图块关联（保护+恢复）；作者撤回自有声明（回退+重声明）")
    u3r = f.call("DELETE", f"/api/editor/instances/{U3}/blocks/{B2}?note=编辑误删关联（演示）", who=E).json()
    f.check("误删关联：U3 回退待放行并留痕", u3r["status"] == "pending"
            and u3r["pending_removed_count"] == 1)
    r = f.call("POST", f"/api/editor/instances/{U3}/release", who=E, expect=400)
    f.check("误删保护：存在未确认移除关联时不能放行（防缺证混入）", "已移除" in r.json()["detail"])
    u3r = f.call("POST", f"/api/editor/instances/{U3}/blocks/{B2}", who=E).json()
    f.check("恢复关联后重算覆盖并可重新放行", u3r["pending_removed_count"] == 0 and u3r["covered"])
    f.call("POST", f"/api/editor/instances/{U3}/release", who=E)

    wd = f.call("POST", f"/api/author/declarations/{D2}/withdraw", who=A).json()
    f.check("作者撤回自有声明：依赖它的未公开实例全部回退",
            set(wd["impact"]["reverted"]) == {"U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007"},
            str(wd["impact"]))
    f.check("撤回声明：U1 已公开事实保留", "U-0001" in wd["impact"]["published_kept"])
    f.call("POST", f"/api/author/sources/{s3['id']}/declarations", who=A,
           json={"journals": [JOURNAL], "languages": ["zh", "en"], "channels": ["web", "print"],
                 "allow_adaptation": True, "valid_from": "2026-03-10", "valid_until": "2027-03-10",
                 "credit_requirement": CREDIT_AUTHOR})
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    for code in ("U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007"):
        iid = _inst_by_code(detail, code)["id"]
        f.call("POST", f"/api/editor/instances/{iid}/release", who=E)

    # ---------------------------------------------------------------- 终态核验
    log("\n[终态] 全量核验")
    detail = f.call("GET", f"/api/editor/production/{cid}", who=E).json()
    states = {i["code"]: i["status"] for i in detail["instances"]}
    f.check("终态：U1 已公开；U2-U7 已放行；U8 仍阻塞（缺证未混入制作）",
            states["U-0001"] == "published"
            and all(states[c] == "released" for c in ("U-0002", "U-0003", "U-0004", "U-0005", "U-0006", "U-0007"))
            and states["U-0008"] == "pending", str(states))
    u1v = _inst_by_code(detail, "U-0001")
    f.check("U1 公开时证据快照完整（2 份覆盖证明归档）", len(u1v["published_evidence"]) == 2)
    ov = f.call("GET", "/api/rh/overview", who=R).json()
    f.check("权利人终态：无待办；生效中许可为 G2/G3；G1 已撤回",
            ov["task_count"] == 0 and {g["id"] for g in ov["active_grants"]} == {G2, G3}
            and any(g["id"] == G1 for g in ov["closed_grants"]))
    f.check("权利人可见每份许可尚未公开的依赖实例（影响预览）",
            all("dependents" in g for g in ov["active_grants"]))

    # 角色隔离与保密
    f.call("GET", f"/api/editor/production/{cid}", who=A, expect=403)
    f.call("GET", "/api/editor/production/candidates", who=R, expect=403)
    f.call("GET", f"/api/author/production/{cid}", who=R, expect=403)
    f.call("GET", "/api/rh/overview", who=A, expect=403)
    f.check("跨角色越权访问许可接口均被 403 拒绝", True)
    rh_blob = f.call("GET", "/api/rh/overview", who=R).text
    f.check("权利人视图不含稿件正文与匿名评审信息",
            "证据功能与可读性评估" not in rh_blob and "审稿人" not in rh_blob)
    ad = f.call("GET", "/api/author/manuscripts/1", who=A).json()
    f.check("稿件本体状态不受制作许可影响（仍为已录用）", ad["status"] == "accepted")

    log("\n" + "=" * 78)
    log(f"插图使用许可剧本完成：累计 {len(f.checks)} 项检查（含黄金剧本）")
    log("=" * 78)
    return f
