"""插图使用许可接口：编辑（制作候选/逐图块核查/放行公开）、作者（补证）、权利人（确认/缩窄/撤回）。

三类角色共用本模块，分别以角色依赖隔离；业务规则全部在 app.licensing 中实现。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import licensing
from app.database import get_db
from app.deps import require_roles
from app.models import (
    AuthorDeclaration,
    CompositeFigure,
    FigureBlock,
    LicenseGrant,
    Manuscript,
    ProductionCandidate,
    User,
)
from app.schemas import (
    BlockCreateIn,
    BlockVerifyIn,
    CreditIn,
    DeclarationIn,
    FigureCreateIn,
    InstanceCreateIn,
    InstanceUpdateIn,
    LicenseRequestIn,
    NarrowIn,
    NoteIn,
    ReplaceBlockIn,
    SourceCreateIn,
)
from app.serializers import (
    candidate_detail_dict,
    candidate_summary_dict,
    declaration_dict,
    grant_dict,
    instance_dict,
    rh_overview_dict,
    source_dict,
)
from app.services import WorkflowError

router = APIRouter(tags=["production"])

editor_only = require_roles("editor")
author_only = require_roles("author")
rh_only = require_roles("rightsholder")


def _get_instance_candidate(db: Session, instance_id: int):
    inst = licensing.get_instance_or_404(db, instance_id)
    candidate = licensing.get_candidate_or_404(db, inst.candidate_id)
    return inst, candidate


def _get_block_candidate(db: Session, block_id: int):
    block = licensing.get_block_or_404(db, block_id)
    figure = db.get(CompositeFigure, block.figure_id)
    if figure is None:
        raise HTTPException(status_code=404, detail="复合图不存在")
    candidate = licensing.get_candidate_or_404(db, figure.candidate_id)
    return block, candidate


# ================================================================ 责任编辑

@router.post("/api/editor/manuscripts/{manuscript_id}/production-candidate")
def create_candidate(manuscript_id: int, db: Session = Depends(get_db), user: User = Depends(editor_only)):
    c = licensing.create_candidate(db, manuscript_id, user)
    return candidate_detail_dict(db, c)


@router.get("/api/editor/production/candidates")
def list_candidates(db: Session = Depends(get_db), user: User = Depends(editor_only)):
    ms = db.query(Manuscript).filter(Manuscript.responsible_editor_id == user.id).all()
    ids = [m.id for m in ms]
    cands = db.query(ProductionCandidate).filter(ProductionCandidate.manuscript_id.in_(ids)).all() if ids else []
    # 已接收但尚未建候选的稿件（可一键建立）
    existing = {c.manuscript_id for c in cands}
    ready = [
        {"manuscript_id": m.id, "code": m.code, "title": m.title, "status": m.status}
        for m in ms if m.status == "accepted" and m.id not in existing
    ]
    return {"candidates": [candidate_summary_dict(db, c) for c in cands], "ready_manuscripts": ready}


@router.get("/api/editor/production/{candidate_id}")
def get_candidate(candidate_id: int, db: Session = Depends(get_db), user: User = Depends(editor_only)):
    c = licensing.get_candidate_or_404(db, candidate_id)
    licensing.ensure_candidate_editor(db, c, user)
    return candidate_detail_dict(db, c)


@router.post("/api/editor/production/{candidate_id}/figures")
def add_figure(candidate_id: int, body: FigureCreateIn, db: Session = Depends(get_db),
               user: User = Depends(editor_only)):
    c = licensing.get_candidate_or_404(db, candidate_id)
    fig = licensing.add_figure(db, c, user, body.label, body.title, body.note)
    return {"id": fig.id, "label": fig.label}


@router.post("/api/editor/production/{candidate_id}/sources")
def add_source(candidate_id: int, body: SourceCreateIn, db: Session = Depends(get_db),
               user: User = Depends(editor_only)):
    c = licensing.get_candidate_or_404(db, candidate_id)
    src = licensing.add_source(db, c, user, body)
    return source_dict(db, src)


@router.get("/api/editor/production/{candidate_id}/rightsholders")
def list_rightsholders(candidate_id: int, db: Session = Depends(get_db), user: User = Depends(editor_only)):
    c = licensing.get_candidate_or_404(db, candidate_id)
    licensing.ensure_candidate_editor(db, c, user)
    rhs = db.query(User).filter(User.role == "rightsholder", User.is_active.is_(True)).all()
    return {"rightsholders": [
        {"id": u.id, "display_name": u.display_name, "institution": u.institution} for u in rhs
    ]}


@router.post("/api/editor/figures/{figure_id}/blocks")
def add_block(figure_id: int, body: BlockCreateIn, db: Session = Depends(get_db),
              user: User = Depends(editor_only)):
    fig = db.get(CompositeFigure, figure_id)
    if fig is None:
        raise HTTPException(status_code=404, detail="复合图不存在")
    b = licensing.add_block(db, fig, user, body)
    return {"id": b.id}


@router.post("/api/editor/blocks/{block_id}/verify")
def verify_block(block_id: int, body: BlockVerifyIn, db: Session = Depends(get_db),
                 user: User = Depends(editor_only)):
    block = licensing.get_block_or_404(db, block_id)
    b = licensing.verify_block(db, block, user, body.source_id, body.note)
    return {"id": b.id, "verified": bool(b.verified_at), "source_id": b.source_id}


@router.post("/api/editor/production/{candidate_id}/instances")
def add_instance(candidate_id: int, body: InstanceCreateIn, db: Session = Depends(get_db),
                 user: User = Depends(editor_only)):
    c = licensing.get_candidate_or_404(db, candidate_id)
    inst = licensing.add_instance(db, c, user, body)
    return instance_dict(db, inst)


@router.put("/api/editor/instances/{instance_id}")
def update_instance(instance_id: int, body: InstanceUpdateIn, db: Session = Depends(get_db),
                    user: User = Depends(editor_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    inst = licensing.update_instance(db, inst, user, body)
    return instance_dict(db, inst)


@router.post("/api/editor/instances/{instance_id}/blocks/{block_id}")
def link_block(instance_id: int, block_id: int, db: Session = Depends(get_db),
               user: User = Depends(editor_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    block = licensing.get_block_or_404(db, block_id)
    inst = licensing.link_block(db, inst, block, user)
    return instance_dict(db, inst)


@router.delete("/api/editor/instances/{instance_id}/blocks/{block_id}")
def unlink_block(instance_id: int, block_id: int, note: str = "", db: Session = Depends(get_db),
                 user: User = Depends(editor_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    block = licensing.get_block_or_404(db, block_id)
    inst = licensing.unlink_block(db, inst, block, user, note)
    return instance_dict(db, inst)


@router.post("/api/editor/instances/{instance_id}/dismiss-removed")
def dismiss_removed(instance_id: int, db: Session = Depends(get_db), user: User = Depends(editor_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    inst = licensing.dismiss_removed_links(db, inst, user)
    return instance_dict(db, inst)


@router.post("/api/editor/instances/{instance_id}/release")
def release_instance(instance_id: int, db: Session = Depends(get_db), user: User = Depends(editor_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    inst = licensing.release_instance(db, inst, user)
    return instance_dict(db, inst)


@router.post("/api/editor/instances/{instance_id}/publish")
def publish_instance(instance_id: int, db: Session = Depends(get_db), user: User = Depends(editor_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    inst = licensing.publish_instance(db, inst, user)
    return instance_dict(db, inst)


# ================================================================ 通讯作者（补证）

@router.get("/api/author/production/candidates")
def author_candidates(db: Session = Depends(get_db), user: User = Depends(author_only)):
    ms = db.query(Manuscript).filter(Manuscript.author_id == user.id).all()
    ids = [m.id for m in ms]
    cands = db.query(ProductionCandidate).filter(ProductionCandidate.manuscript_id.in_(ids)).all() if ids else []
    return {"candidates": [candidate_summary_dict(db, c) for c in cands]}


@router.get("/api/author/production/{candidate_id}")
def author_candidate_detail(candidate_id: int, db: Session = Depends(get_db), user: User = Depends(author_only)):
    c = licensing.get_candidate_or_404(db, candidate_id)
    licensing.ensure_candidate_author(db, c, user)
    return candidate_detail_dict(db, c)


@router.post("/api/author/sources/{source_id}/declarations")
def declare(source_id: int, body: DeclarationIn, db: Session = Depends(get_db),
            user: User = Depends(author_only)):
    src = licensing.get_source_or_404(db, source_id)
    d = licensing.declare_source(db, src, user, body)
    return declaration_dict(d)


@router.post("/api/author/declarations/{declaration_id}/withdraw")
def withdraw_declaration(declaration_id: int, db: Session = Depends(get_db),
                         user: User = Depends(author_only)):
    d = db.get(AuthorDeclaration, declaration_id)
    if d is None:
        raise HTTPException(status_code=404, detail="声明不存在")
    report = licensing.withdraw_declaration(db, d, user)
    return {"ok": True, "impact": report}


@router.post("/api/author/sources/{source_id}/license-requests")
def request_license(source_id: int, body: LicenseRequestIn, db: Session = Depends(get_db),
                    user: User = Depends(author_only)):
    src = licensing.get_source_or_404(db, source_id)
    g = licensing.request_license(db, src, user, body)
    return grant_dict(db, g)


@router.put("/api/author/instances/{instance_id}/credit")
def update_credit(instance_id: int, body: CreditIn, db: Session = Depends(get_db),
                  user: User = Depends(author_only)):
    inst = licensing.get_instance_or_404(db, instance_id)
    inst = licensing.author_update_credit(db, inst, user, body.credit_text)
    return instance_dict(db, inst)


@router.post("/api/author/blocks/{block_id}/replace")
def replace_block(block_id: int, body: ReplaceBlockIn, db: Session = Depends(get_db),
                  user: User = Depends(author_only)):
    block, candidate = _get_block_candidate(db, block_id)
    licensing.ensure_candidate_author(db, candidate, user)
    b = licensing.replace_block(db, block, user, body.filename, body.note)
    return {"id": b.id, "filename": b.filename, "verified": bool(b.verified_at)}


# ================================================================ 权利人

@router.get("/api/rh/overview")
def rh_overview(db: Session = Depends(get_db), user: User = Depends(rh_only)):
    return rh_overview_dict(db, user)


def _own_grant(db: Session, grant_id: int, user: User) -> LicenseGrant:
    g = db.get(LicenseGrant, grant_id)
    if g is None:
        raise HTTPException(status_code=404, detail="许可不存在")
    if g.rightsholder_id != user.id:
        raise WorkflowError("这不是授予您管理的许可，无权操作", 403)
    return g


@router.get("/api/rh/grants/{grant_id}/dependents")
def grant_dependents(grant_id: int, db: Session = Depends(get_db), user: User = Depends(rh_only)):
    g = _own_grant(db, grant_id, user)
    from app.serializers import rh_grant_dependents
    return {"grant_id": g.id, "dependents": rh_grant_dependents(db, g)}


@router.post("/api/rh/grants/{grant_id}/confirm")
def confirm_grant(grant_id: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(rh_only)):
    g = _own_grant(db, grant_id, user)
    g = licensing.confirm_license(db, g, user, body.note)
    return grant_dict(db, g)


@router.post("/api/rh/grants/{grant_id}/reject")
def reject_grant(grant_id: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(rh_only)):
    g = _own_grant(db, grant_id, user)
    g = licensing.reject_license(db, g, user, body.note)
    return grant_dict(db, g)


@router.post("/api/rh/grants/{grant_id}/narrow")
def narrow_grant(grant_id: int, body: NarrowIn, db: Session = Depends(get_db), user: User = Depends(rh_only)):
    g = _own_grant(db, grant_id, user)
    result = licensing.narrow_license(db, g, user, body)
    return {"grant": grant_dict(db, result["grant"]), "impact": result["impact"]}


@router.post("/api/rh/grants/{grant_id}/withdraw")
def withdraw_grant(grant_id: int, body: NoteIn, db: Session = Depends(get_db), user: User = Depends(rh_only)):
    g = _own_grant(db, grant_id, user)
    result = licensing.withdraw_license(db, g, user, body.note)
    return {"grant": grant_dict(db, result["grant"]), "impact": result["impact"]}
