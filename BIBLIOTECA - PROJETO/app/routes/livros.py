from flask import Blueprint, render_template, request, redirect, url_for, flash
from app.auth_utils import login_required
from app.extensions import db
from app.models.livro import Livro

livros_bp = Blueprint("livros", __name__, url_prefix="/livros")


@livros_bp.route("/", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        autor = request.form.get("autor", "").strip()
        editora = request.form.get("editora", "").strip() or None
        ano_texto = request.form.get("ano", "").strip()

        if not titulo or not autor:
            flash("Título e autor são obrigatórios.", "error")
        else:
            try:
                ano = int(ano_texto) if ano_texto else None
                if ano is not None and not (1000 <= ano <= 2100):
                    raise ValueError
                livro = Livro(titulo=titulo, autor=autor, editora=editora, ano=ano)
                db.session.add(livro)
                db.session.commit()
                flash("Livro cadastrado com sucesso.", "success")
                return redirect(url_for("livros.index"))
            except ValueError:
                db.session.rollback()
                flash("Informe um ano válido.", "error")

    livros = db.session.execute(
        db.select(Livro).order_by(Livro.titulo)
    ).scalars().all()
    return render_template("livros.html", livros=livros)
