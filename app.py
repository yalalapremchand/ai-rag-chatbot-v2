from auth.models import db, User
from flask_bcrypt import Bcrypt
from flask import Flask, render_template, request, jsonify, redirect, url_for 
import os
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
documents = load_pdf("data/book.pdf")
chunks = split_documents(documents)
embeddings = get_embeddings()
vectorstore = create_vectorstore(chunks, embeddings)
retriever = vectorstore.as_retriever(
    search_type="similarity",
    search_kwargs={"k": 5}
)
llm = get_llm() 
@app.route("/")
@login_required
def home():
    print("LOADING INDEX.HTML")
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
        print("Registering:", email)

        return redirect(url_for("login"))

    return render_template("register.html")
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()
        print("Searching for:",email)
        print(user)

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            print("LOGIN SUCCESS")
            return redirect(url_for("home"))

        return "Invalid email or password"

    return render_template("login.html")
@app.route("/upload", methods=["POST"])
def upload_pdf():
    global retriever

    if "pdf" not in request.files:
        return jsonify({"message": "No PDF uploaded"})

    file = request.files["pdf"]

    os.makedirs("data", exist_ok=True)
    pdf_path = os.path.join("data", "book.pdf")
    file.save(pdf_path)

    documents = load_pdf(pdf_path)
    chunks = split_documents(documents)
    print("Pages loaded:", len(documents))
    print("Chunks created:", len(chunks))
    embeddings = get_embeddings()
    vectorstore = create_vectorstore(chunks, embeddings)
    retriever = vectorstore.as_retriever(
    search_type="similarity",
    search_kwargs={"k": 5}
    )
    print("PDF indexed successfully!")
    return jsonify({"message": "PDF uploaded successfully!"})
@app.route("/chat", methods=["POST"])
def chat():
    question = request.json["message"]

    docs = retriever.invoke(question)

    print("Retrieved Documents:", len(docs))

    for i, doc in enumerate(docs):
        print(f"\nDocument {i+1}:\n")
        print(doc.page_content[:500])

    context = "\n\n".join([doc.page_content for doc in docs])

    print("\nContext sent to LLM:\n")
    print(context[:1000])

    prompt = f"""
You are a helpful AI assistant.

Answer the user's question ONLY using the context below.

If the answer is not present in the context, reply exactly:
"I couldn't find the answer in the uploaded PDF."

Do not make up information.

Context:
{context}

Question:
{question}

Answer:
"""

    response = llm.invoke(prompt)

 
    print("Gemini Response:")
    print(response.content)

    return jsonify({
        "answer": response.content
    })

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(host="0.0.0.0", port=7860)
