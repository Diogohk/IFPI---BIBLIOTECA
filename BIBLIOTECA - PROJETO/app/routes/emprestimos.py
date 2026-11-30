from datetime import date, timedelta
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased
from app.extensions import db
from app.models.aluno import Aluno
from app.models.devolucao import Devolucao
from app.models.emprestimo import Emprestimo
from app.models.exemplar import Exemplar
from app.models.funcionario import Funcionario
from app.models.livro import Livro
from app.routes.dashboard import login_obrigatorio

emprestimos_bp = Blueprint("emprestimos", __name__, url_prefix="/emprestimos")

@emprestimos_bp.get("/")
@login_obrigatorio
def listar():
    hoje = date.today()
    periodo = request.args.get("periodo", "30")
    if periodo not in {"7", "30", "90", "todos"}:
        periodo = "30"
    dias = {"7": 7, "30": 30, "90": 90, "todos": None}.get(periodo, 30)
    inicio = hoje - timedelta(days=dias) if dias else None
    ativos = (db.session.query(Emprestimo, Aluno, Exemplar, Livro, Funcionario)
        .join(Aluno, Emprestimo.aluno_matricula == Aluno.matricula)
        .join(Exemplar, Emprestimo.exemplar_idexemplar == Exemplar.idexemplar)
        .join(Livro, Exemplar.idlivro == Livro.idlivro)
        .join(Funcionario, Emprestimo.funcionario_idfuncionario == Funcionario.idfuncionario)
        .outerjoin(Devolucao, Devolucao.idemprestimo == Emprestimo.idemprestimo)
        .filter(Devolucao.iddevolucao.is_(None))
        .order_by(Emprestimo.dataprevista.asc()).all())
    funcionario_devolucao = aliased(Funcionario)
    hq = (db.session.query(Emprestimo, Aluno, Exemplar, Livro, Funcionario, Devolucao, funcionario_devolucao)
        .join(Aluno, Emprestimo.aluno_matricula == Aluno.matricula)
        .join(Exemplar, Emprestimo.exemplar_idexemplar == Exemplar.idexemplar)
        .join(Livro, Exemplar.idlivro == Livro.idlivro)
        .join(Funcionario, Emprestimo.funcionario_idfuncionario == Funcionario.idfuncionario)
        .outerjoin(Devolucao, Devolucao.idemprestimo == Emprestimo.idemprestimo)
        .outerjoin(funcionario_devolucao, Devolucao.idfuncionario == funcionario_devolucao.idfuncionario))
    if inicio:
        hq = hq.filter(Emprestimo.dataemprestimo >= inicio)
    historico = hq.order_by(Emprestimo.dataemprestimo.desc()).limit(100).all()
    atrasados = sum(1 for row in ativos if row[0].dataprevista < hoje)
    dq = db.session.query(func.count(Devolucao.iddevolucao))
    eq = db.session.query(Emprestimo.funcionario_idfuncionario, func.count(Emprestimo.idemprestimo))
    rq = db.session.query(Devolucao.idfuncionario, func.count(Devolucao.iddevolucao))
    if inicio:
        dq = dq.filter(Devolucao.datadevolucao >= inicio)
        eq = eq.filter(Emprestimo.dataemprestimo >= inicio)
        rq = rq.filter(Devolucao.datadevolucao >= inicio)
    por_e = dict(eq.group_by(Emprestimo.funcionario_idfuncionario).all())
    por_r = dict(rq.group_by(Devolucao.idfuncionario).all())
    desempenho = []
    for f in Funcionario.query.order_by(Funcionario.nome.asc()).all():
        ne, nr = por_e.get(f.idfuncionario, 0), por_r.get(f.idfuncionario, 0)
        desempenho.append({"nome": f.nome, "emprestimos": ne, "devolucoes": nr, "total": ne + nr})
    desempenho.sort(key=lambda x: (-x["total"], x["nome"].casefold()))
    return render_template("emprestimos.html", ativos=ativos, historico=historico, hoje=hoje,
        total_ativos=len(ativos), atrasados=atrasados, devolvidos_periodo=dq.scalar() or 0,
        desempenho=desempenho, maior_total=max((x["total"] for x in desempenho), default=0),
        periodo=periodo)

@emprestimos_bp.route("/novo", methods=["GET", "POST"])
@login_obrigatorio
def novo():
    alunos = Aluno.query.order_by(Aluno.nome.asc()).all()
    exemplares = Exemplar.query.join(Livro).filter(Exemplar.status == "disponivel").order_by(Livro.titulo.asc()).all()
    prazo = max(1, int(current_app.config.get("PRAZO_EMPRESTIMO_DIAS", 14)))
    hoje, sugerida = date.today(), date.today() + timedelta(days=prazo)
    if request.method == "POST":
        matricula = request.form.get("aluno_matricula", "").strip()
        idexemplar = request.form.get("exemplar_id", type=int)
        aluno = db.session.get(Aluno, matricula) if matricula else None
        exemplar = (Exemplar.query.filter_by(idexemplar=idexemplar).with_for_update().first() if idexemplar else None)
        try:
            prevista = date.fromisoformat(request.form.get("dataprevista", ""))
        except ValueError:
            prevista = None
        if not aluno or not exemplar:
            flash("Selecione um aluno e um exemplar válido.", "error")
        elif exemplar.status != "disponivel":
            flash("Este exemplar não está disponível para empréstimo.", "error")
        elif (db.session.query(Emprestimo.idemprestimo)
              .outerjoin(Devolucao, Devolucao.idemprestimo == Emprestimo.idemprestimo)
              .filter(Emprestimo.exemplar_idexemplar == exemplar.idexemplar,
                      Devolucao.iddevolucao.is_(None)).first()):
            flash("Este exemplar já possui um empréstimo em aberto.", "error")
        elif not prevista or prevista <= hoje:
            flash("A data prevista deve ser posterior a hoje.", "error")
        else:
            exemplar.status = "emprestado"
            db.session.add(Emprestimo(dataemprestimo=hoje, dataprevista=prevista,
                aluno_matricula=aluno.matricula, exemplar_idexemplar=exemplar.idexemplar,
                funcionario_idfuncionario=int(session["funcionario_id"])))
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Não foi possível registrar. Confira a disponibilidade do exemplar.", "error")
            else:
                flash("Empréstimo registrado com sucesso.", "success")
                return redirect(url_for("emprestimos.listar"))
    return render_template("novo_emprestimo.html", alunos=alunos, exemplares=exemplares,
        data_sugerida=sugerida, data_minima=hoje + timedelta(days=1), prazo=prazo)

@emprestimos_bp.post("/<int:idemprestimo>/devolver")
@login_obrigatorio
def devolver(idemprestimo):
    emprestimo = db.get_or_404(Emprestimo, idemprestimo)
    exemplar = (Exemplar.query.filter_by(idexemplar=emprestimo.exemplar_idexemplar)
                .with_for_update().first())
    if Devolucao.query.filter_by(idemprestimo=idemprestimo).first():
        flash("Este empréstimo já foi devolvido.", "error")
        return redirect(url_for("emprestimos.listar"))
    if not exemplar or exemplar.status != "emprestado":
        flash("A situação do exemplar está inconsistente. Confira o cadastro.", "error")
        return redirect(url_for("emprestimos.listar"))
    exemplar.status = "disponivel"
    db.session.add(Devolucao(idemprestimo=idemprestimo, idfuncionario=int(session["funcionario_id"]), datadevolucao=date.today()))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("A devolução não pôde ser concluída. Atualize a página e confira o registro.", "error")
    else:
        flash("Devolução registrada. Exemplar disponível novamente.", "success")
    return redirect(url_for("emprestimos.listar"))
