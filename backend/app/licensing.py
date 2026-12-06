"""插图使用许可服务：覆盖引擎、放行硬门、变更影响分析。

证据组织协议（本题只采用这一种）：**可复用总许可**。
- 作者自有来源 → 由对应作者提交自有声明；第三方来源 → 权利人签署总许可。
- 每份证据都具具体范围（期刊/语言/渠道/改编/署名要求）与期限；
  每个使用实例放行前逐图块计算覆盖证明，**单份证据必须独立覆盖全部所需维度**，
  不允许把分别许可不同维度的多份证据拼成一份授权（如“中文网页”+“英文纸本”≠“英文网页”）。
- 每次使用计算覆盖证明（CoverageCheck 落库，重算即更新）。
- 许可缩窄/撤回、作者声明撤回时，找齐所有尚未公开的依赖实例重算：
  已放行未公开的失去覆盖即回退待放行；已公开的历史事实保留（公开时证据快照不动）。
- 不做图像自动识别：来源关系一律由编辑核实录入；同一照片换文件名，
  经编辑核实仍指向同一来源，即继承该来源既有证据。
"""
import json

from sqlalchemy.orm import Session

from app import clock as clock_mod
from app.constants import (
    CH_PRINT,
    CH_WEB,
    DECL_ACTIVE,
    DECL_WITHDRAWN,
    DIM_LABELS,
    INST_PENDING,
    INST_PUBLISHED,
    INST_RELEASED,
    LANG_LABELS,
    CHANNEL_LABELS,
    LIC_CONFIRMED,
    LIC_REJECTED,
    LIC_REQUESTED,
    LIC_WITHDRAWN,
    MS_ACCEPTED,
    ROLE_EDITOR,
    SRC_AUTHOR_OWN,
    SRC_THIRD_PARTY,
)
from app.models import (
    AuthorDeclaration,
    CompositeFigure,
    ContentSource,
    CoverageCheck,
    FigureBlock,
    LicenseGrant,
    LicenseGrantRevision,
    Manuscript,
    ProductionCandidate,
    UseInstance,
    UseInstanceBlock,
    User,
)
from app.serializers import loads_json
from app.services import WorkflowError, event, get_manuscript_or_404, iso_now


# ---------------------------------------------------------------- 基础

def iso_today(db: Session) -> str:
    return clock_mod.to_iso(clock_mod.now(db))[:10]


def get_candidate_or_404(db: Session, candidate_id: int) -> ProductionCandidate:
    c = db.get(ProductionCandidate, candidate_id)
    if c is None:
        raise WorkflowError("制作候选不存在", 404)
    return c


def candidate_manuscript(db: Session, candidate: ProductionCandidate) -> Manuscript:
    return get_manuscript_or_404(db, candidate.manuscript_id)


def ensure_candidate_editor(db: Session, candidate: ProductionCandidate, user: User) -> Manuscript:
    if user.role != ROLE_EDITOR:
        raise WorkflowError("仅责任编辑可执行该操作", 403)
    m = candidate_manuscript(db, candidate)
    if m.responsible_editor_id != user.id:
        raise WorkflowError("您不是该稿件当前的责任编辑，无权操作其制作候选", 403)
    return m


def ensure_candidate_author(db: Session, candidate: ProductionCandidate, user: User) -> Manuscript:
    m = candidate_manuscript(db, candidate)
    if m.author_id != user.id:
        raise WorkflowError("只能操作本人稿件的制作候选", 403)
    return m


def get_instance_or_404(db: Session, instance_id: int) -> UseInstance:
    inst = db.get(UseInstance, instance_id)
    if inst is None:
        raise WorkflowError("使用实例不存在", 404)
    return inst


def get_block_or_404(db: Session, block_id: int) -> FigureBlock:
    b = db.get(FigureBlock, block_id)
    if b is None:
        raise WorkflowError("图块不存在", 404)
    return b


def get_source_or_404(db: Session, source_id: int) -> ContentSource:
    s = db.get(ContentSource, source_id)
    if s is None:
        raise WorkflowError("内容来源不存在", 404)
    return s


def _check_date(value: str, field: str) -> str:
    v = (value or "").strip()
    if len(v) != 10 or v[4] != "-" or v[7] != "-":
        raise WorkflowError(f"{field}须为 YYYY-MM-DD 日期格式", 400)
    try:
        clock_mod.parse_iso(v + "T00:00:00")
    except ValueError:
        raise WorkflowError(f"{field}不是有效日期", 400)
    return v


def _check_scope(journals, languages, channels) -> tuple[list, list, list]:
    journals = [j.strip() for j in (journals or []) if str(j).strip()]
    languages = [l for l in (languages or []) if l in LANG_LABELS]
    channels = [c for c in (channels or []) if c in CHANNEL_LABELS]
    if not journals:
        raise WorkflowError("授权范围须至少包含一个期刊", 400)
    if not languages:
        raise WorkflowError("授权范围须至少包含一种语言", 400)
    if not channels:
        raise WorkflowError("授权范围须至少包含一个渠道（网页/纸本）", 400)
    return journals, languages, channels


# ---------------------------------------------------------------- 建立制作候选 / 图 / 来源 / 图块 / 实例

def create_candidate(db: Session, manuscript_id: int, editor: User) -> ProductionCandidate:
    m = get_manuscript_or_404(db, manuscript_id)
    if m.responsible_editor_id != editor.id:
        raise WorkflowError("您不是该稿件当前的责任编辑，无权建立制作候选", 403)
    if m.status != MS_ACCEPTED:
        raise WorkflowError("仅已接收（主编签发接收决定）的稿件可以建立制作候选", 409)
    if db.query(ProductionCandidate).filter(ProductionCandidate.manuscript_id == m.id).first():
        raise WorkflowError("该稿件已存在制作候选，不重复建立", 409)
    now = iso_now(db)
    c = ProductionCandidate(manuscript_id=m.id, created_by_id=editor.id, created_at=now)
    db.add(c)
    db.flush()
    event(db, type="prod_candidate", title="建立制作候选（插图使用许可办理）",
          detail=f"稿件 {m.code} 已接收，进入制作候选；复合图、图块来源与使用实例在此登记核查",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role, manuscript_id=m.id)
    db.commit()
    db.refresh(c)
    return c


def add_figure(db: Session, candidate: ProductionCandidate, editor: User, label: str, title: str, note: str) -> CompositeFigure:
    ensure_candidate_editor(db, candidate, editor)
    if not label.strip() or not title.strip():
        raise WorkflowError("复合图须填写图题与名称", 400)
    fig = CompositeFigure(candidate_id=candidate.id, label=label.strip(), title=title.strip(),
                          note=note or "", created_at=iso_now(db))
    db.add(fig)
    db.flush()
    event(db, type="figure_add", title=f"登记复合图 {fig.label}",
          detail=f"《{fig.title}》；复合图可含多个有来源标识的图块",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    db.commit()
    db.refresh(fig)
    return fig


def add_source(db: Session, candidate: ProductionCandidate, editor: User, payload) -> ContentSource:
    """编辑核实录入内容来源（不做图像自动识别）。"""
    ensure_candidate_editor(db, candidate, editor)
    if payload.origin_type not in (SRC_AUTHOR_OWN, SRC_THIRD_PARTY):
        raise WorkflowError("来源类型取值无效", 400)
    if payload.origin_type == SRC_AUTHOR_OWN:
        m = candidate_manuscript(db, candidate)
        owner_id = m.author_id
        rh_id = None
    else:
        owner_id = None
        rh_id = payload.rightsholder_id
        rh = db.get(User, rh_id) if rh_id else None
        if rh is None or rh.role != "rightsholder" or not rh.is_active:
            raise WorkflowError("第三方来源须指定有效的权利人账号", 400)
        rh_id = rh.id
    count = db.query(ContentSource).count()
    src = ContentSource(
        key=f"SRC-{count + 1:04d}", label=payload.label.strip(), origin_type=payload.origin_type,
        owner_author_id=owner_id, rightsholder_id=rh_id, note=payload.note or "",
        created_by_id=editor.id, created_at=iso_now(db),
    )
    if not src.label:
        raise WorkflowError("来源须填写名称（如“实验室场景照片原图”）", 400)
    db.add(src)
    db.flush()
    kind = "作者自有" if src.origin_type == SRC_AUTHOR_OWN else "第三方素材"
    event(db, type="source_add", title=f"编辑核实录入内容来源 {src.key}",
          detail=f"{src.label}（{kind}）；来源关系由编辑核实录入，不做图像自动识别",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    db.commit()
    db.refresh(src)
    return src


def add_block(db: Session, figure: CompositeFigure, editor: User, payload) -> FigureBlock:
    candidate = get_candidate_or_404(db, figure.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    if not payload.filename.strip():
        raise WorkflowError("图块须填写文件名", 400)
    source_id = None
    if payload.source_id:
        src = get_source_or_404(db, payload.source_id)
        source_id = src.id
    now = iso_now(db)
    b = FigureBlock(figure_id=figure.id, slot=(payload.slot or "").strip(), filename=payload.filename.strip(),
                    note=payload.note or "", source_id=source_id, created_at=now, updated_at=now)
    db.add(b)
    db.flush()
    event(db, type="block_add", title=f"登记图块 {b.filename}",
          detail=f"复合图 {figure.label} 槽位“{b.slot or '未命名'}”；来源待编辑逐图块核查",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    db.commit()
    db.refresh(b)
    return b


def verify_block(db: Session, block: FigureBlock, editor: User, source_id: int, note: str) -> FigureBlock:
    """编辑逐图块核查：确认/改关联来源并标记已核查；随后重算全部依赖实例。"""
    figure = db.get(CompositeFigure, block.figure_id)
    candidate = get_candidate_or_404(db, figure.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    src = get_source_or_404(db, source_id)
    now = iso_now(db)
    block.source_id = src.id
    block.verified_by_id = editor.id
    block.verified_at = now
    block.updated_at = now
    if note:
        block.note = (block.note + "；" if block.note else "") + note
    event(db, type="block_verify", title=f"编辑核查图块 {block.filename}",
          detail=f"核实来源为 {src.key}（{src.label}）；同一内容换文件名仍指向同一来源，继承既有证据",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    # 核查只确认/调整来源关联：仅在因此失去覆盖时才回退已放行实例
    _recompute_blocks_dependents(db, [block.id], editor, "图块来源核查更新", revert_released=False)
    db.commit()
    db.refresh(block)
    return block


def add_instance(db: Session, candidate: ProductionCandidate, editor: User, payload) -> UseInstance:
    ensure_candidate_editor(db, candidate, editor)
    planned = _check_date(payload.planned_date, "拟公开日期")
    if payload.language not in LANG_LABELS:
        raise WorkflowError("语言取值无效（zh/en）", 400)
    if payload.channel not in CHANNEL_LABELS:
        raise WorkflowError("渠道取值无效（web/print）", 400)
    if not payload.journal.strip() or not payload.position.strip():
        raise WorkflowError("使用实例须填写期刊与正文位置", 400)
    count = db.query(UseInstance).count()
    now = iso_now(db)
    inst = UseInstance(
        candidate_id=candidate.id, code=f"U-{count + 1:04d}",
        position=payload.position.strip(), planned_date=planned, journal=payload.journal.strip(),
        language=payload.language, channel=payload.channel, adapted=bool(payload.adapted),
        credit_text=payload.credit_text or "", status=INST_PENDING,
        created_at=now, updated_at=now,
    )
    db.add(inst)
    db.flush()
    for bid in payload.block_ids or []:
        _link_block(db, inst, get_block_or_404(db, bid), editor, now)
    event(db, type="instance_add", title=f"登记使用实例 {inst.code}",
          detail=f"{inst.position}；拟 {planned} 于《{inst.journal}》{LANG_LABELS[inst.language]}"
                 f"{CHANNEL_LABELS[inst.channel]}公开；{'改编使用' if inst.adapted else '原样使用'}",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    recompute_instance(db, inst)
    db.commit()
    db.refresh(inst)
    return inst


def update_instance(db: Session, inst: UseInstance, editor: User, payload) -> UseInstance:
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    if inst.status != INST_PENDING:
        raise WorkflowError("仅待放行实例可以修改；已放行/已公开实例不可变更", 409)
    if payload.planned_date is not None:
        inst.planned_date = _check_date(payload.planned_date, "拟公开日期")
    if payload.position is not None:
        inst.position = payload.position.strip()
    if payload.journal is not None:
        inst.journal = payload.journal.strip()
    if payload.language is not None:
        if payload.language not in LANG_LABELS:
            raise WorkflowError("语言取值无效", 400)
        inst.language = payload.language
    if payload.channel is not None:
        if payload.channel not in CHANNEL_LABELS:
            raise WorkflowError("渠道取值无效", 400)
        inst.channel = payload.channel
    if payload.adapted is not None:
        inst.adapted = bool(payload.adapted)
    if payload.credit_text is not None:
        inst.credit_text = payload.credit_text
    inst.updated_at = iso_now(db)
    recompute_instance(db, inst)
    db.commit()
    db.refresh(inst)
    return inst


def author_update_credit(db: Session, inst: UseInstance, user: User, credit_text: str) -> UseInstance:
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_author(db, candidate, user)
    if inst.status != INST_PENDING:
        raise WorkflowError("仅待放行实例可以补充拟署名文字", 409)
    inst.credit_text = credit_text or ""
    inst.updated_at = iso_now(db)
    event(db, type="instance_credit", title=f"作者补充 {inst.code} 拟署名文字",
          detail=f"拟署名：{inst.credit_text or '（空）'}",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=candidate.manuscript_id)
    recompute_instance(db, inst)
    db.commit()
    db.refresh(inst)
    return inst


# ---------------------------------------------------------------- 实例—图块关联（多对多，误删留痕）

def _active_links(db: Session, instance_id: int) -> list[UseInstanceBlock]:
    return db.query(UseInstanceBlock).filter(
        UseInstanceBlock.instance_id == instance_id, UseInstanceBlock.removed_at.is_(None)
    ).order_by(UseInstanceBlock.id).all()


def _block_candidate_id(db: Session, block: FigureBlock) -> int | None:
    fig = db.get(CompositeFigure, block.figure_id)
    return fig.candidate_id if fig else None


def _link_block(db: Session, inst: UseInstance, block: FigureBlock, user: User, now: str) -> UseInstanceBlock:
    if _block_candidate_id(db, block) != inst.candidate_id:
        raise WorkflowError("图块不属于本制作候选的复合图，不能关联", 400)
    existing = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.instance_id == inst.id, UseInstanceBlock.block_id == block.id
    ).first()
    if existing is not None and existing.removed_at is None:
        raise WorkflowError("该图块已关联到此实例", 409)
    if existing is not None:
        # 恢复一条此前被移除的关联（误删恢复路径）
        existing.removed_at = None
        existing.removed_by_id = None
        existing.remove_note = ""
        existing.acknowledged = False
        existing.linked_by_id = user.id
        existing.linked_at = now
        return existing
    link = UseInstanceBlock(instance_id=inst.id, block_id=block.id,
                            linked_by_id=user.id, linked_at=now)
    db.add(link)
    db.flush()
    return link


def link_block(db: Session, inst: UseInstance, block: FigureBlock, editor: User) -> UseInstance:
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    if inst.status == INST_PUBLISHED:
        raise WorkflowError("已公开实例是历史事实，不能再变更组成", 409)
    now = iso_now(db)
    had_removed = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.instance_id == inst.id, UseInstanceBlock.block_id == block.id,
        UseInstanceBlock.removed_at.isnot(None),
    ).first() is not None
    _link_block(db, inst, block, editor, now)
    if inst.status == INST_RELEASED:
        _revert_released(db, inst, editor, "实例组成变更（新增/恢复图块关联），须重新核查放行")
    event(db, type="link_add", title=f"实例 {inst.code} 关联图块 {block.filename}",
          detail="恢复此前被移除的关联（误删恢复）" if had_removed else "新增图块关联",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    recompute_instance(db, inst)
    db.commit()
    db.refresh(inst)
    return inst


def unlink_block(db: Session, inst: UseInstance, block: FigureBlock, editor: User, note: str) -> UseInstance:
    """编辑移除实例—图块关联：软删除留痕；已放行实例立即回退待放行。"""
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    if inst.status == INST_PUBLISHED:
        raise WorkflowError("已公开实例是历史事实，不能移除其组成关联", 409)
    link = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.instance_id == inst.id, UseInstanceBlock.block_id == block.id,
        UseInstanceBlock.removed_at.is_(None),
    ).first()
    if link is None:
        raise WorkflowError("该实例与图块之间没有有效关联", 404)
    now = iso_now(db)
    link.removed_at = now
    link.removed_by_id = editor.id
    link.remove_note = note or "编辑移除关联"
    link.acknowledged = False
    if inst.status == INST_RELEASED:
        _revert_released(db, inst, editor, f"图块 {block.filename} 关联被移除，组成变更须重新核查放行")
    event(db, type="link_remove", title=f"实例 {inst.code} 移除图块 {block.filename} 关联（留痕）",
          detail=f"{link.remove_note}；该移除记录保留，恢复关联或确认移除前实例不能放行",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    recompute_instance(db, inst)
    db.commit()
    db.refresh(inst)
    return inst


def dismiss_removed_links(db: Session, inst: UseInstance, editor: User) -> UseInstance:
    """编辑确认“已移除的关联”确属正确组成（误删保护的另一半：确认移除）。"""
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    removed = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.instance_id == inst.id,
        UseInstanceBlock.removed_at.isnot(None),
        UseInstanceBlock.acknowledged.is_(False),
    ).all()
    if not removed:
        raise WorkflowError("没有待确认的已移除关联", 409)
    for link in removed:
        link.acknowledged = True
    event(db, type="link_dismiss", title=f"编辑确认实例 {inst.code} 的组成（{len(removed)} 条移除关联无误）",
          detail="已移除关联经确认不再阻止放行", actor_id=editor.id, actor_name=editor.display_name,
          role=editor.role, manuscript_id=candidate.manuscript_id)
    recompute_instance(db, inst)
    db.commit()
    db.refresh(inst)
    return inst


# ---------------------------------------------------------------- 作者补证：自有声明 / 许可申请 / 替换图块

def declare_source(db: Session, source: ContentSource, user: User, payload) -> AuthorDeclaration:
    if source.origin_type != SRC_AUTHOR_OWN:
        raise WorkflowError("该来源为第三方素材，须由权利人许可，不能使用作者声明", 400)
    if source.owner_author_id != user.id:
        raise WorkflowError("只能对本人自有的来源提交声明", 403)
    journals, languages, channels = _check_scope(payload.journals, payload.languages, payload.channels)
    valid_from = _check_date(payload.valid_from, "有效期起")
    valid_until = _check_date(payload.valid_until, "有效期止")
    if valid_until < valid_from:
        raise WorkflowError("有效期止不能早于有效期起", 400)
    now = iso_now(db)
    d = AuthorDeclaration(
        source_id=source.id, author_id=user.id,
        journals_json=json.dumps(journals, ensure_ascii=False),
        languages_json=json.dumps(languages, ensure_ascii=False),
        channels_json=json.dumps(channels, ensure_ascii=False),
        allow_adaptation=bool(payload.allow_adaptation),
        valid_from=valid_from, valid_until=valid_until,
        credit_requirement=(payload.credit_requirement or "").strip(),
        status=DECL_ACTIVE, created_at=now,
    )
    db.add(d)
    db.flush()
    candidate_ids = _source_candidate_ids(db, source.id)
    event(db, type="decl_submit", title=f"作者提交自有声明（{source.key}）",
          detail=f"范围：{'/'.join(journals)}·{'/'.join(LANG_LABELS[l] for l in languages)}·"
                 f"{'/'.join(CHANNEL_LABELS[c] for c in channels)}；期限 {valid_from}~{valid_until}；"
                 f"{'允许改编' if d.allow_adaptation else '仅原样'}；署名要求：{d.credit_requirement or '无'}",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=candidate_ids[0] if candidate_ids else None)
    _recompute_source_dependents(db, source.id, user, "作者提交自有声明")
    db.commit()
    db.refresh(d)
    return d


def withdraw_declaration(db: Session, decl: AuthorDeclaration, user: User) -> dict:
    if decl.author_id != user.id:
        raise WorkflowError("只能撤回本人的声明", 403)
    if decl.status != DECL_ACTIVE:
        raise WorkflowError("该声明已撤回", 409)
    now = iso_now(db)
    decl.status = DECL_WITHDRAWN
    decl.withdrawn_at = now
    candidate_ids = _source_candidate_ids(db, decl.source_id)
    event(db, type="decl_withdraw", title=f"作者撤回自有声明（来源 #{decl.source_id}）",
          detail="撤回后，依赖该声明且尚未公开的使用实例立即失去对应覆盖；已公开事实保留",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=candidate_ids[0] if candidate_ids else None)
    report = _recompute_source_dependents(db, decl.source_id, user, "作者撤回自有声明")
    db.commit()
    return report


def request_license(db: Session, source: ContentSource, user: User, payload) -> LicenseGrant:
    """作者为第三方来源发起总许可申请（权利人任务）。"""
    if source.origin_type != SRC_THIRD_PARTY:
        raise WorkflowError("该来源为作者自有，请使用作者声明而非许可申请", 400)
    # 该来源须用于本人稿件的制作候选
    candidate_ids = _source_candidate_ids(db, source.id)
    if not candidate_ids:
        raise WorkflowError("该来源尚未用于任何制作候选", 409)
    owns = any(
        get_manuscript_or_404(db, mid).author_id == user.id for mid in candidate_ids
    )
    if not owns:
        raise WorkflowError("只能为本人稿件制作候选涉及的来源申请许可", 403)
    dup = db.query(LicenseGrant).filter(
        LicenseGrant.source_id == source.id, LicenseGrant.status == LIC_REQUESTED
    ).first()
    if dup is not None:
        raise WorkflowError(f"该来源已有一份待确认申请（许可 #{dup.id}），请勿重复发起", 409)
    journals, languages, channels = _check_scope(payload.journals, payload.languages, payload.channels)
    valid_from = _check_date(payload.valid_from, "许可期限起")
    valid_until = _check_date(payload.valid_until, "许可期限止")
    if valid_until < valid_from:
        raise WorkflowError("许可期限止不能早于期限起", 400)
    now = iso_now(db)
    g = LicenseGrant(
        source_id=source.id, rightsholder_id=source.rightsholder_id, requested_by_id=user.id,
        journals_json=json.dumps(journals, ensure_ascii=False),
        languages_json=json.dumps(languages, ensure_ascii=False),
        channels_json=json.dumps(channels, ensure_ascii=False),
        allow_adaptation=bool(payload.allow_adaptation),
        valid_from=valid_from, valid_until=valid_until,
        credit_requirement=(payload.credit_requirement or "").strip(),
        status=LIC_REQUESTED, request_note=(payload.request_note or "").strip(), requested_at=now,
    )
    db.add(g)
    db.flush()
    event(db, type="lic_request", title=f"作者发起总许可申请（{source.key} → 许可 #{g.id}）",
          detail=f"申请范围：{'/'.join(journals)}·{'/'.join(LANG_LABELS[l] for l in languages)}·"
                 f"{'/'.join(CHANNEL_LABELS[c] for c in channels)}；期限 {valid_from}~{valid_until}；"
                 f"等待权利人确认（权利人任务）",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=candidate_ids[0])
    _recompute_source_dependents(db, source.id, user, "发起许可申请")
    db.commit()
    db.refresh(g)
    return g


def replace_block(db: Session, block: FigureBlock, user: User, filename: str, note: str) -> FigureBlock:
    """作者替换复合图中的图块文件：文件名更新、核查标记清除，待编辑重新核实来源。
    以内容来源和实际使用关系重新核该图块；其他图块的独立证据不受影响。"""
    figure = db.get(CompositeFigure, block.figure_id)
    candidate = get_candidate_or_404(db, figure.candidate_id)
    ensure_candidate_author(db, candidate, user)
    if not filename.strip():
        raise WorkflowError("替换须提供新文件名", 400)
    now = iso_now(db)
    old = block.filename
    block.filename = filename.strip()
    block.replace_note = (note or "").strip() or f"由 {old} 替换"
    block.verified_by_id = None
    block.verified_at = None
    block.updated_at = now
    event(db, type="block_replace", title=f"作者替换图块 {old} → {block.filename}",
          detail=f"{block.replace_note}；待编辑核实内容来源后重新核查，依赖该图块的未公开实例已回退待放行",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=candidate.manuscript_id)
    _recompute_blocks_dependents(db, [block.id], user, "图块内容替换，须重新核查", revert_released=True)
    db.commit()
    db.refresh(block)
    return block


# ---------------------------------------------------------------- 权利人：确认 / 拒绝 / 缩窄 / 撤回

def _ensure_grant_owner(grant: LicenseGrant, user: User) -> None:
    if grant.rightsholder_id != user.id:
        raise WorkflowError("这不是授予您确认的许可，无权操作", 403)


def _grant_snapshot(g: LicenseGrant) -> dict:
    return {
        "journals": loads_json(g.journals_json, []),
        "languages": loads_json(g.languages_json, []),
        "channels": loads_json(g.channels_json, []),
        "allow_adaptation": g.allow_adaptation,
        "valid_from": g.valid_from,
        "valid_until": g.valid_until,
        "credit_requirement": g.credit_requirement,
        "status": g.status,
    }


def _write_revision(db: Session, g: LicenseGrant, change_type: str, actor: User, note: str):
    db.add(LicenseGrantRevision(
        grant_id=g.id, change_type=change_type, snapshot_json=json.dumps(_grant_snapshot(g), ensure_ascii=False),
        actor_id=actor.id, at=iso_now(db), note=note or "",
    ))


def confirm_license(db: Session, grant: LicenseGrant, user: User, note: str) -> LicenseGrant:
    _ensure_grant_owner(grant, user)
    if grant.status != LIC_REQUESTED:
        raise WorkflowError("仅待确认的申请可以确认", 409)
    now = iso_now(db)
    grant.status = LIC_CONFIRMED
    grant.responded_at = now
    grant.response_note = (note or "").strip() or "权利人确认，总许可生效"
    _write_revision(db, grant, "confirm", user, grant.response_note)
    event(db, type="lic_confirm", title=f"权利人确认总许可 #{grant.id}（{iso_today(db)} 起生效）",
          detail=f"范围 {grant.valid_from}~{grant.valid_until}；此后同来源新使用实例可立即核范围，无需反复索证",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=_source_candidate_ids(db, grant.source_id)[0])
    _recompute_source_dependents(db, grant.source_id, user, "权利人确认总许可")
    db.commit()
    db.refresh(grant)
    return grant


def reject_license(db: Session, grant: LicenseGrant, user: User, note: str) -> LicenseGrant:
    _ensure_grant_owner(grant, user)
    if grant.status != LIC_REQUESTED:
        raise WorkflowError("仅待确认的申请可以拒绝", 409)
    grant.status = LIC_REJECTED
    grant.responded_at = iso_now(db)
    grant.response_note = (note or "").strip() or "权利人拒绝许可申请"
    _write_revision(db, grant, "reject", user, grant.response_note)
    event(db, type="lic_reject", title=f"权利人拒绝许可申请 #{grant.id}",
          detail=grant.response_note, actor_id=user.id, actor_name=user.display_name,
          role=user.role, manuscript_id=_source_candidate_ids(db, grant.source_id)[0])
    _recompute_source_dependents(db, grant.source_id, user, "权利人拒绝许可申请")
    db.commit()
    db.refresh(grant)
    return grant


def narrow_license(db: Session, grant: LicenseGrant, user: User, payload) -> dict:
    """权利人缩窄总许可范围：只允许缩小（期刊/语言/渠道取子集、期限缩短、取消改编许可）。
    缩窄后立即找齐所有尚未公开的依赖实例重算；已公开事实保留。"""
    _ensure_grant_owner(grant, user)
    if grant.status != LIC_CONFIRMED:
        raise WorkflowError("仅已生效的许可可以缩窄范围", 409)
    cur = _grant_snapshot(grant)
    journals, languages, channels = _check_scope(payload.journals, payload.languages, payload.channels)
    valid_from = _check_date(payload.valid_from, "期限起")
    valid_until = _check_date(payload.valid_until, "期限止")
    if not set(journals) <= set(cur["journals"]):
        raise WorkflowError("缩窄不能扩大期刊范围", 400)
    if not set(languages) <= set(cur["languages"]):
        raise WorkflowError("缩窄不能扩大语言范围", 400)
    if not set(channels) <= set(cur["channels"]):
        raise WorkflowError("缩窄不能扩大渠道范围", 400)
    if valid_from < cur["valid_from"] or valid_until > cur["valid_until"] or valid_until < valid_from:
        raise WorkflowError("缩窄只能缩短许可期限（且期限止不早于期限起）", 400)
    allow_adaptation = bool(payload.allow_adaptation) and cur["allow_adaptation"]
    credit = (payload.credit_requirement or "").strip() or cur["credit_requirement"]

    grant.journals_json = json.dumps(journals, ensure_ascii=False)
    grant.languages_json = json.dumps(languages, ensure_ascii=False)
    grant.channels_json = json.dumps(channels, ensure_ascii=False)
    grant.allow_adaptation = allow_adaptation
    grant.valid_from = valid_from
    grant.valid_until = valid_until
    grant.credit_requirement = credit
    note = (payload.note or "").strip() or "权利人缩窄许可范围"
    _write_revision(db, grant, "narrow", user, note)
    event(db, type="lic_narrow", title=f"权利人缩窄总许可 #{grant.id} 范围",
          detail=f"{note}；新范围：{'/'.join(journals)}·{'/'.join(LANG_LABELS[l] for l in languages)}·"
                 f"{'/'.join(CHANNEL_LABELS[c] for c in channels)}·{valid_from}~{valid_until}；"
                 f"系统已找齐尚未公开的依赖实例逐一重算",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=_source_candidate_ids(db, grant.source_id)[0])
    report = _recompute_source_dependents(db, grant.source_id, user, f"许可 #{grant.id} 范围缩窄")
    db.commit()
    db.refresh(grant)
    return {"grant": grant, "impact": report}


def withdraw_license(db: Session, grant: LicenseGrant, user: User, note: str) -> dict:
    _ensure_grant_owner(grant, user)
    if grant.status != LIC_CONFIRMED:
        raise WorkflowError("仅已生效的许可可以撤回", 409)
    grant.status = LIC_WITHDRAWN
    grant.response_note = (note or "").strip() or "权利人撤回许可"
    _write_revision(db, grant, "withdraw", user, grant.response_note)
    event(db, type="lic_withdraw", title=f"权利人撤回总许可 #{grant.id}",
          detail=f"{grant.response_note}；尚未公开的依赖实例立即失去对应覆盖，已公开事实保留",
          actor_id=user.id, actor_name=user.display_name, role=user.role,
          manuscript_id=_source_candidate_ids(db, grant.source_id)[0])
    report = _recompute_source_dependents(db, grant.source_id, user, f"许可 #{grant.id} 被撤回")
    db.commit()
    return {"grant": grant, "impact": report}


# ---------------------------------------------------------------- 覆盖引擎

def _evidence_dims(obj, kind: str) -> dict:
    """从声明或许可提取统一的授权维度（两种证据结构一致）。"""
    return {
        "journals": loads_json(obj.journals_json, []),
        "languages": loads_json(obj.languages_json, []),
        "channels": loads_json(obj.channels_json, []),
        "allow_adaptation": obj.allow_adaptation,
        "valid_from": obj.valid_from,
        "valid_until": obj.valid_until,
        "credit_requirement": obj.credit_requirement or "",
    }


def evidence_missing(dims: dict, inst: UseInstance) -> list[dict]:
    """单份证据对实例需求的缺失维度。任一维度不满足即整份证据不覆盖（不拼合）。"""
    out = []
    if inst.journal not in dims["journals"]:
        out.append({"dim": "journal", "label": DIM_LABELS["journal"],
                    "detail": f"需《{inst.journal}》，证据范围为：{'、'.join(dims['journals'])}"})
    if inst.language not in dims["languages"]:
        out.append({"dim": "language", "label": DIM_LABELS["language"],
                    "detail": f"需{LANG_LABELS[inst.language]}，证据范围为："
                              f"{'、'.join(LANG_LABELS.get(l, l) for l in dims['languages'])}"})
    if inst.channel not in dims["channels"]:
        out.append({"dim": "channel", "label": DIM_LABELS["channel"],
                    "detail": f"需{CHANNEL_LABELS[inst.channel]}渠道，证据范围为："
                              f"{'、'.join(CHANNEL_LABELS.get(c, c) for c in dims['channels'])}"})
    if not (dims["valid_from"] <= inst.planned_date <= dims["valid_until"]):
        out.append({"dim": "date", "label": DIM_LABELS["date"],
                    "detail": f"拟公开 {inst.planned_date} 不在证据期限 "
                              f"{dims['valid_from']}~{dims['valid_until']} 内"})
    if inst.adapted and not dims["allow_adaptation"]:
        out.append({"dim": "adaptation", "label": DIM_LABELS["adaptation"],
                    "detail": "实例为改编使用，证据未允许改编"})
    req = dims["credit_requirement"]
    if req and req not in (inst.credit_text or ""):
        out.append({"dim": "credit", "label": DIM_LABELS["credit"],
                    "detail": f"拟署名文字须包含证据要求的“{req}”"})
    return out


def active_evidence(db: Session, source: ContentSource) -> list[dict]:
    """来源当前全部有效证据（作者声明 active / 许可 confirmed）。"""
    out = []
    if source.origin_type == SRC_AUTHOR_OWN:
        decls = db.query(AuthorDeclaration).filter(
            AuthorDeclaration.source_id == source.id, AuthorDeclaration.status == DECL_ACTIVE
        ).order_by(AuthorDeclaration.id).all()
        out = [{"type": "declaration", "obj": d, "dims": _evidence_dims(d, "declaration")} for d in decls]
    else:
        grants = db.query(LicenseGrant).filter(
            LicenseGrant.source_id == source.id, LicenseGrant.status == LIC_CONFIRMED
        ).order_by(LicenseGrant.id).all()
        out = [{"type": "license", "obj": g, "dims": _evidence_dims(g, "license")} for g in grants]
    return out


def pending_requests(db: Session, source: ContentSource) -> list[LicenseGrant]:
    return db.query(LicenseGrant).filter(
        LicenseGrant.source_id == source.id, LicenseGrant.status == LIC_REQUESTED
    ).order_by(LicenseGrant.id).all()


def compute_block_coverage(db: Session, inst: UseInstance, block: FigureBlock) -> dict:
    """单个图块对实例的覆盖证明：来源 → 有效证据 → 单份独立覆盖判定。
    覆盖时记录采用证据；未覆盖时给出每份候选证据各自的缺口（便于追到缺失维度）。"""
    base = {"block_id": block.id, "filename": block.filename, "source_id": block.source_id,
            "covered": False, "evidence_type": "", "evidence_id": None, "missing": [],
            "candidates": []}
    if block.source_id is None:
        base["missing"] = [{"dim": "no_source", "label": DIM_LABELS["no_source"],
                            "detail": "图块尚未核实内容来源，须编辑核查录入"}]
        return base
    source = get_source_or_404(db, block.source_id)
    base["source_key"] = source.key
    base["source_label"] = source.label
    base["origin_type"] = source.origin_type
    evidences = active_evidence(db, source)
    if not evidences:
        reqs = pending_requests(db, source)
        hint = f"；已有 {len(reqs)} 份许可申请待权利人确认（许可 #{reqs[0].id}）" if reqs else ""
        kind = "作者声明" if source.origin_type == SRC_AUTHOR_OWN else "权利人许可"
        base["missing"] = [{"dim": "no_evidence", "label": DIM_LABELS["no_evidence"],
                            "detail": f"来源 {source.key} 没有任何生效中的{kind}{hint}"}]
        return base
    candidates = []
    for ev in evidences:
        miss = evidence_missing(ev["dims"], inst)
        candidates.append({"evidence_type": ev["type"], "evidence_id": ev["obj"].id, "missing": miss})
    base["candidates"] = candidates
    covering = [c for c in candidates if not c["missing"]]
    if covering:
        adopted = covering[0]  # 多份各自独立覆盖（范围交叉）时取 id 最小者，确定可复现
        base.update(covered=True, evidence_type=adopted["evidence_type"],
                    evidence_id=adopted["evidence_id"], missing=[])
    else:
        best = min(candidates, key=lambda c: (len(c["missing"]), c["evidence_id"]))
        base["missing"] = best["missing"]
    return base


def recompute_instance(db: Session, inst: UseInstance) -> dict:
    """重算实例当前覆盖证明（删旧写新）；已公开实例不重算（历史事实）。"""
    if inst.status == INST_PUBLISHED:
        return {"covered": True, "published": True, "blocks": []}
    db.flush()  # 会话关闭自动 flush：先把前置修改（许可/声明/关联变更）落库再计算
    now = iso_now(db)
    db.query(CoverageCheck).filter(CoverageCheck.instance_id == inst.id).delete()
    links = _active_links(db, inst.id)
    blocks_out = []
    all_covered = bool(links)
    for link in links:
        block = db.get(FigureBlock, link.block_id)
        cov = compute_block_coverage(db, inst, block)
        all_covered = all_covered and cov["covered"]
        db.add(CoverageCheck(
            instance_id=inst.id, block_id=block.id, source_id=block.source_id,
            evidence_type=cov["evidence_type"], evidence_id=cov["evidence_id"],
            covered=cov["covered"], missing_json=json.dumps(cov["missing"], ensure_ascii=False),
            candidates_json=json.dumps(cov["candidates"], ensure_ascii=False),
            computed_at=now,
        ))
        blocks_out.append(cov)
    if all_covered and links and inst.first_covered_at is None:
        inst.first_covered_at = now
    inst.updated_at = now
    db.flush()
    return {"covered": all_covered, "blocks": blocks_out}


def release_blockers(db: Session, inst: UseInstance) -> list[str]:
    """放行硬门的全部障碍（从阻塞实例可追到缺失维度）。"""
    blockers: list[str] = []
    links = _active_links(db, inst.id)
    if not links:
        blockers.append("实例未关联任何图块，无可见组成部分可核")
    removed_pending = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.instance_id == inst.id,
        UseInstanceBlock.removed_at.isnot(None),
        UseInstanceBlock.acknowledged.is_(False),
    ).all()
    if removed_pending:
        names = []
        for link in removed_pending:
            b = db.get(FigureBlock, link.block_id)
            names.append(f"{b.filename if b else link.block_id}（{link.removed_at[:10]} 移除）")
        blockers.append(
            f"有 {len(removed_pending)} 条已移除的图块关联未确认：{'、'.join(names)}；"
            "请恢复关联或确认移除（防止误删导致缺证材料混入正式制作）"
        )
    for link in links:
        block = db.get(FigureBlock, link.block_id)
        if block is None:
            continue
        if not block.verified_at:
            blockers.append(f"图块 {block.filename} 未经编辑核查来源关系")
    cov = recompute_instance(db, inst)
    for blk in cov["blocks"]:
        if not blk["covered"]:
            dims = "；".join(f"[{m['label']}] {m['detail']}" for m in blk["missing"])
            blockers.append(f"图块 {blk['filename']} 授权未覆盖：{dims}")
    return blockers


def release_instance(db: Session, inst: UseInstance, editor: User) -> UseInstance:
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    if inst.status == INST_PUBLISHED:
        raise WorkflowError("该实例已公开，无需再放行", 409)
    if inst.status == INST_RELEASED:
        return inst  # 幂等
    blockers = release_blockers(db, inst)
    if blockers:
        raise WorkflowError("授权证据不齐，不能放行正式制作：" + "；".join(blockers), 400)
    now = iso_now(db)
    inst.status = INST_RELEASED
    inst.released_at = now
    inst.status_note = ""
    inst.updated_at = now
    event(db, type="inst_release", title=f"实例 {inst.code} 制作放行",
          detail=f"全部可见组成部分的有效证据各自覆盖全部所需维度，署名满足要求；进入正式制作",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    db.commit()
    db.refresh(inst)
    return inst


def publish_instance(db: Session, inst: UseInstance, editor: User) -> UseInstance:
    candidate = get_candidate_or_404(db, inst.candidate_id)
    ensure_candidate_editor(db, candidate, editor)
    if inst.status == INST_PUBLISHED:
        raise WorkflowError("该实例已公开", 409)
    if inst.status != INST_RELEASED:
        raise WorkflowError("仅已放行的实例可以标记公开；缺证材料不能混入正式制作", 409)
    cov = recompute_instance(db, inst)  # 公开前复核：证据在公开时点仍须有效
    if not cov["covered"]:
        _revert_released(db, inst, editor, "公开前复核发现授权证据已失效")
        db.commit()
        raise WorkflowError("公开前复核发现授权证据已失效，实例已回退待放行，不能公开", 409)
    now = iso_now(db)
    inst.status = INST_PUBLISHED
    inst.published_at = now
    inst.updated_at = now
    # 公开时证据快照：此后许可缩窄/撤回/声明撤回都不再影响这一历史事实
    checks = db.query(CoverageCheck).filter(CoverageCheck.instance_id == inst.id).all()
    inst.published_evidence_json = json.dumps([
        {"block_id": c.block_id, "source_id": c.source_id,
         "evidence_type": c.evidence_type, "evidence_id": c.evidence_id}
        for c in checks
    ], ensure_ascii=False)
    event(db, type="inst_publish", title=f"实例 {inst.code} 已公开（历史事实）",
          detail=f"公开时证据快照已归档（{len(checks)} 份覆盖证明）；此后许可变更不影响该公开事实",
          actor_id=editor.id, actor_name=editor.display_name, role=editor.role,
          manuscript_id=candidate.manuscript_id)
    db.commit()
    db.refresh(inst)
    return inst


# ---------------------------------------------------------------- 影响分析（找齐尚未公开的依赖）

def _revert_released(db: Session, inst: UseInstance, actor: User, reason: str):
    if inst.status != INST_RELEASED:
        return
    inst.status = INST_PENDING
    inst.status_note = reason
    inst.updated_at = iso_now(db)
    event(db, type="inst_revert", title=f"实例 {inst.code} 回退待放行",
          detail=reason, actor_id=actor.id, actor_name=actor.display_name, role=actor.role,
          manuscript_id=get_candidate_or_404(db, inst.candidate_id).manuscript_id)


def _source_candidate_ids(db: Session, source_id: int) -> list[int]:
    blocks = db.query(FigureBlock).filter(FigureBlock.source_id == source_id).all()
    out: list[int] = []
    for b in blocks:
        fig = db.get(CompositeFigure, b.figure_id)
        if fig is None:
            continue
        mid = get_candidate_or_404(db, fig.candidate_id).manuscript_id
        if mid not in out:
            out.append(mid)
    return out


def _recompute_source_dependents(db: Session, source_id: int, actor: User, reason: str) -> dict:
    """证据变更后，找齐该来源所有尚未公开的依赖实例并重算。
    返回影响报告：回退 / 仍覆盖 / 仍阻塞 / 已公开保留。"""
    db.flush()  # 确保许可/声明的状态与范围修改对后续查询可见
    blocks = db.query(FigureBlock).filter(FigureBlock.source_id == source_id).all()
    block_ids = {b.id for b in blocks}
    report = {"reason": reason, "reverted": [], "still_covered": [], "now_blocked": [], "published_kept": []}
    if not block_ids:
        return report
    links = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.block_id.in_(block_ids), UseInstanceBlock.removed_at.is_(None)
    ).all()
    inst_ids = sorted({l.instance_id for l in links})
    for iid in inst_ids:
        inst = db.get(UseInstance, iid)
        if inst is None:
            continue
        if inst.status == INST_PUBLISHED:
            report["published_kept"].append(inst.code)
            continue
        cov = recompute_instance(db, inst)
        if inst.status == INST_RELEASED and not cov["covered"]:
            _revert_released(db, inst, actor, f"{reason}，该实例失去覆盖，回退待放行")
            report["reverted"].append(inst.code)
        elif cov["covered"]:
            report["still_covered"].append(inst.code)
        else:
            report["now_blocked"].append(inst.code)
    return report


def _recompute_blocks_dependents(db: Session, block_ids: list[int], actor: User, reason: str,
                                 revert_released: bool = True) -> dict:
    """图块级变更（来源核查/替换）后重算依赖实例；已放行实例组成或内容变了即回退。"""
    db.flush()
    report = {"reason": reason, "reverted": [], "still_covered": [], "now_blocked": [], "published_kept": []}
    if not block_ids:
        return report
    links = db.query(UseInstanceBlock).filter(
        UseInstanceBlock.block_id.in_(block_ids), UseInstanceBlock.removed_at.is_(None)
    ).all()
    for iid in sorted({l.instance_id for l in links}):
        inst = db.get(UseInstance, iid)
        if inst is None or inst.status == INST_PUBLISHED:
            if inst is not None:
                report["published_kept"].append(inst.code)
            continue
        cov = recompute_instance(db, inst)
        if inst.status == INST_RELEASED and (revert_released or not cov["covered"]):
            _revert_released(db, inst, actor, reason)
            report["reverted"].append(inst.code)
        elif cov["covered"]:
            report["still_covered"].append(inst.code)
        else:
            report["now_blocked"].append(inst.code)
    return report


def suggested_credit(db: Session, inst: UseInstance) -> str:
    """按最终选用图块重新合成建议署名：取每个图块来源当前有效证据的署名要求，去重拼接。"""
    reqs: list[str] = []
    for link in _active_links(db, inst.id):
        block = db.get(FigureBlock, link.block_id)
        if block is None or block.source_id is None:
            continue
        source = get_source_or_404(db, block.source_id)
        for ev in active_evidence(db, source):
            req = ev["dims"]["credit_requirement"]
            if req and req not in reqs:
                reqs.append(req)
    return "；".join(reqs)
