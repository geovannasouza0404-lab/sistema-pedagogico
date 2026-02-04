from flask import Flask, request, redirect, render_template_string, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///escola.db"
app.config["SECRET_KEY"] = "segredo"

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "/login"

class Usuario(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100))
    senha = db.Column(db.String(200))

class Aluno(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100))
    turma = db.Column(db.String(50))

class Registro(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    aluno_id = db.Column(db.Integer)
    tipo = db.Column(db.String(30))
    descricao = db.Column(db.String(200))
    data = db.Column(db.DateTime, default=datetime.datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = Usuario.query.filter_by(nome=request.form["nome"]).first()
        if u and check_password_hash(u.senha, request.form["senha"]):
            login_user(u)
            return redirect("/")
    return render_template_string("""
    <h2>Login</h2>
    <form method="post">
        Usuário:<br>
        <input name="nome"><br>
        Senha:<br>
        <input type="password" name="senha"><br><br>
        <button>Entrar</button>
    </form>
    """)

@app.route("/logout")
def logout():
    logout_user()
    return redirect("/login")

@app.route("/dashboard")
@login_required
def dashboard():
    total_alunos = Aluno.query.count()
    faltas = Registro.query.filter_by(tipo="Falta").count()
    atrasos = Registro.query.filter_by(tipo="Atraso").count()
    advertencias = Registro.query.filter_by(tipo="Advertência").count()

    return render_template_string("""
    <h2>Dashboard</h2>

    Total de alunos: {{total_alunos}}<br>
    Faltas: {{faltas}}<br>
    Atrasos: {{atrasos}}<br>
    Advertências: {{advertencias}}<br>

    <br><a href="/">Voltar</a>
    """, total_alunos=total_alunos, faltas=faltas, atrasos=atrasos, advertencias=advertencias)

@app.route("/", methods=["GET","POST"])
@login_required
def index():
    if request.method == "POST":
        aluno = Aluno(nome=request.form["nome"], turma=request.form["turma"])
        db.session.add(aluno)
        db.session.commit()
        return redirect("/")

    alunos = Aluno.query.all()

    return render_template_string("""
    <h3>Bem-vinda {{current_user.nome}}</h3>
    <a href="/logout">Sair</a>
    <br><a href="/dashboard">Dashboard</a><br><br>

    <h2>Cadastro de Alunos</h2>

    <form method="post">
        Nome: <input name="nome"><br>
        Turma: <input name="turma"><br>
        <button>Salvar</button>
    </form>

    <hr>

    {% for a in alunos %}
        {{a.nome}} - {{a.turma}}
        <a href="/aluno/{{a.id}}">Abrir ficha</a><br>
    {% endfor %}
    """, alunos=alunos)

@app.route("/relatorio/<int:id>")
@login_required
def relatorio(id):
    aluno = Aluno.query.get(id)
    registros = Registro.query.filter_by(aluno_id=id).all()

    arquivo = f"/tmp/relatorio_{aluno.nome}.pdf"

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(arquivo, pagesize=A4)

    conteudo = []
    conteudo.append(Paragraph(f"Relatório do aluno: {aluno.nome}", styles["Title"]))
    conteudo.append(Paragraph(f"Turma: {aluno.turma}", styles["Normal"]))

    for r in registros:
        linha = f"{r.data.strftime('%d/%m/%Y')} - {r.tipo}: {r.descricao}"
        conteudo.append(Paragraph(linha, styles["Normal"]))

    doc.build(conteudo)

    return send_file(arquivo, as_attachment=True)


@app.route("/aluno/<int:id>", methods=["GET","POST"])
@login_required
def aluno(id):
    if request.method == "POST":
        r = Registro(
            aluno_id=id,
            tipo=request.form["tipo"],
            descricao=request.form["descricao"]
        )
        db.session.add(r)
        db.session.commit()

    registros = Registro.query.filter_by(aluno_id=id).all()

    linhas = ""

    for r in registros:
        linhas += f"{r.tipo} - {r.descricao} - {r.data}<br>"

    return f"""
    <h3>Ficha do Aluno</h3>

    <a href='/relatorio/{id}'>Gerar relatório PDF</a><br><br>

    <form method="post">
        <select name="tipo">
            <option>Falta</option>
            <option>Atraso</option>
            <option>Advertência</option>
        </select><br>

        <textarea name="descricao"></textarea><br>
        <button>Registrar</button>
    </form>

    <hr>

    {linhas}

    <br><a href='/'>Voltar</a>
    """

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

        if not Usuario.query.first():
            admin = Usuario(nome="admin", senha=generate_password_hash("1234"))
            db.session.add(admin)
            db.session.commit()

    app.run(debug=True)

