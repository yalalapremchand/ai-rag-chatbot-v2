from auth.models import db, User
from flask_bcrypt import Bcrypt
from flask import Flask, render_template, request, jsonify
from flask import redirect, url_for
from flask_login import LoginManager
from flask_login import login_required
from flask_login import login_user
from utils.loader import load_pdf
from utils.splitter import split_documents
from utils.embeddings import get_embeddings
from utils.retriever import create_vectorstore
from utils.chatbot import get_llm


app = Flask(__name__)

# Load everything once
app.config["SECRET_KEY"] = "your_secret_key"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

bcrypt = Bcrypt(app)

login_manager = LoginManager(app)
login_manager.init_app(app)
login_manager.login_view = "login"
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
import os
import urllib.request

if not os.path.exists("data/book.pdf"):
    os.makedirs("data", exist_ok=True)
    urllib.request.urlretrieve(
        "https://raw.githubusercontent.com/yalalapremchand/ai-rag-chatbot/main/data/book.pdf",
        "data/book.pdf"
    )

documents = load_pdf("data/book.pdf")
chunks = split_documents(documents)
embeddings = get_embeddings()
vectorstore = create_vectorstore(chunks, embeddings)
retriever = vectorstore.as_retriever()
llm = get_llm()

@app.route("/")
@login_required
def home():
    return render_template("index.html")
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        user = User(
            username=username,
            email=email,
            password=hashed_password
        )

        db.session.add(user)
        db.session.commit()

        return redirect(url_for("login"))

    return render_template("register.html")
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("home"))

        return "Invalid email or password"

    return render_template("login.html")

@app.route("/chat", methods=["POST"])
def chat():
    question = request.json["message"]

    docs = retriever.invoke(question)

    context = "\n\n".join([doc.page_content for doc in docs])

    prompt = f"""
Use only the context below to answer.

Context:
{context}

Question:
{question}
"""

    response = llm.invoke(prompt)

    return jsonify({
        "answer": response.content
    })

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(host="0.0.0.0", port=7860)
