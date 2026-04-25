from flask import Flask, render_template, request, redirect, session
from models import db, User, Artwork, Like, SavedArtwork, Comment, BuyRequest
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///artogram.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = "artogram_secret_key"
app.config["UPLOAD_FOLDER"] = "static/uploads"

db.init_app(app)

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = generate_password_hash(request.form.get("password"))

        new_user = User(username=username, email=email, password=password)
        db.session.add(new_user)
        db.session.commit()

        return redirect("/login")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_input = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter(
            (User.email == login_input) | (User.username == login_input)
        ).first()

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            session["username"] = user.username
            return redirect("/profile")
        else:
            return "Invalid email/username or password"

    return render_template("login.html")

@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect("/login")

    return render_template("profile.html", username=session["username"])

@app.route("/upload", methods=["GET", "POST"])
def upload():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        title = request.form.get("title")
        category = request.form.get("category")
        description = request.form.get("description")
        price = request.form.get("price")
        is_for_sale = request.form.get("is_for_sale")
        file = request.files.get("image")

        if file:
            filename = file.filename
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(filepath)

            new_art = Artwork(
                title=title,
                category=category,
                description=description,
                image=filename,
                user_id=session["user_id"],
                price=price if price else None,
                is_for_sale=True if is_for_sale else False,
                status="Available"
            )

            db.session.add(new_art)
            db.session.commit()

            return redirect("/gallery")

    return render_template("upload.html")

@app.route("/gallery")
def gallery():
    search = request.args.get("search")

    if search:
        artworks = Artwork.query.filter(
            (Artwork.category.contains(search)) |
            (Artwork.title.contains(search))
        ).all()
    else:
        artworks = Artwork.query.all()

    likes = Like.query.all()
    comments = Comment.query.all()
    users = User.query.all()
    requests = BuyRequest.query.all()   # ✅ ADD THIS

    return render_template(
        "gallery.html",
        artworks=artworks,
        likes=likes,
        comments=comments,
        users=users,
        requests=requests,   # ✅ PASS THIS
        search=search
    )

@app.route("/like/<int:art_id>")
def like(art_id):
    if "user_id" not in session:
        return redirect("/login")

    existing_like = Like.query.filter_by(
        user_id=session["user_id"],
        artwork_id=art_id
    ).first()

    if not existing_like:
        new_like = Like(user_id=session["user_id"], artwork_id=art_id)
        db.session.add(new_like)
        db.session.commit()

    return redirect("/gallery")

@app.route("/comment/<int:art_id>", methods=["POST"])
def comment(art_id):
    if "user_id" not in session:
        return redirect("/login")

    text = request.form.get("text")

    if text:
        new_comment = Comment(
            text=text,
            user_id=session["user_id"],
            artwork_id=art_id
        )
        db.session.add(new_comment)
        db.session.commit()

    return redirect("/gallery")

@app.route("/save/<int:art_id>")
def save_artwork(art_id):
    if "user_id" not in session:
        return redirect("/login")

    existing_save = SavedArtwork.query.filter_by(
        user_id=session["user_id"],
        artwork_id=art_id
    ).first()

    if not existing_save:
        new_save = SavedArtwork(
            user_id=session["user_id"],
            artwork_id=art_id
        )
        db.session.add(new_save)
        db.session.commit()

    return redirect("/gallery")

@app.route("/saved")
def saved():
    if "user_id" not in session:
        return redirect("/login")

    saved_items = SavedArtwork.query.filter_by(user_id=session["user_id"]).all()
    artworks = []

    for item in saved_items:
        art = Artwork.query.get(item.artwork_id)
        if art:
            artworks.append(art)

    return render_template("saved.html", artworks=artworks)

@app.route("/unsave/<int:art_id>")
def unsave_artwork(art_id):
    if "user_id" not in session:
        return redirect("/login")

    saved_item = SavedArtwork.query.filter_by(
        user_id=session["user_id"],
        artwork_id=art_id
    ).first()

    if saved_item:
        db.session.delete(saved_item)
        db.session.commit()

    return redirect("/saved")

@app.route("/my_uploads")
def my_uploads():
    if "user_id" not in session:
        return redirect("/login")

    artworks = Artwork.query.filter_by(user_id=session["user_id"]).all()
    return render_template("my_uploads.html", artworks=artworks)

@app.route("/delete_artwork/<int:art_id>")
def delete_artwork(art_id):
    if "user_id" not in session:
        return redirect("/login")

    artwork = Artwork.query.get(art_id)

    if artwork and artwork.user_id == session["user_id"]:
        db.session.delete(artwork)
        db.session.commit()

    return redirect("/my_uploads")

@app.route("/buy/<int:art_id>", methods=["POST"])
def buy_request(art_id):
    if "user_id" not in session:
        return redirect("/login")

    message = request.form.get("message")

    new_request = BuyRequest(
        buyer_id=session["user_id"],
        artwork_id=art_id,
        message=message,
        status="Pending"
    )

    db.session.add(new_request)
    db.session.commit()

    return redirect("/gallery")

@app.route("/buy_requests")
def buy_requests():
    if "user_id" not in session:
        return redirect("/login")

    my_artworks = Artwork.query.filter_by(user_id=session["user_id"]).all()
    requests_data = []

    for art in my_artworks:
        requests = BuyRequest.query.filter_by(artwork_id=art.id).all()

        for req in requests:
            buyer = User.query.get(req.buyer_id)
            requests_data.append({
                "artwork": art,
                "request": req,
                "buyer": buyer
            })

    return render_template("buy_requests.html", requests_data=requests_data)

@app.route("/respond_request/<int:req_id>", methods=["POST"])
def respond_request(req_id):
    if "user_id" not in session:
        return redirect("/login")

    req = BuyRequest.query.get(req_id)

    contact = request.form.get("contact")
    action = request.form.get("action")

    if action == "accept":
        req.status = "Accepted"
        req.contact = contact
    elif action == "reject":
        req.status = "Rejected"

    db.session.commit()

    return redirect("/buy_requests")

@app.route("/edit_artwork/<int:art_id>", methods=["GET", "POST"])
def edit_artwork(art_id):
    if "user_id" not in session:
        return redirect("/login")

    artwork = Artwork.query.get(art_id)

    if not artwork or artwork.user_id != session["user_id"]:
        return "You are not allowed to edit this artwork"

    if request.method == "POST":
        artwork.title = request.form.get("title")
        artwork.category = request.form.get("category")
        artwork.description = request.form.get("description")
        artwork.price = request.form.get("price")
        artwork.is_for_sale = True if request.form.get("is_for_sale") else False

        db.session.commit()

        return redirect("/my_uploads")

    return render_template("edit_artwork.html", artwork=artwork)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(debug=True)