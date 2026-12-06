import os, csv, io, re, secrets, hashlib, unicodedata
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, request, session, redirect, url_for, render_template_string, abort, flash, Response
from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError, PyMongoError
from bson import ObjectId
from bson.errors import InvalidId
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key or len(app.secret_key) < 32:
    raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters.")
app.config.update(MAX_CONTENT_LENGTH=2*1024*1024, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=bool(os.getenv("RENDER")),
                  PERMANENT_SESSION_LIFETIME=86400)
client = MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=8000)
db = client[os.getenv("MONGODB_DB", "dhwani")]
db.users.create_index("username", unique=True)
db.comments.create_index("text_hash", unique=True)
db.comments.create_index("record_id", unique=True)
db.annotations.create_index([("comment_id",ASCENDING),("annotator",ASCENDING)], unique=True)
db.reviews.create_index("comment_id", unique=True)
db.login_attempts.create_index("expires", expireAfterSeconds=0)
ADMIN = os.getenv("ADMIN_USERNAME", "admin").strip().lower()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
if len(ADMIN_PASSWORD) < 12:
    raise RuntimeError("Set a strong ADMIN_PASSWORD (12+ characters).")

LABELS = {
 "sentiment": ["positive","negative","neutral","unclear"],
 "emotion": ["anger","disgust","joy","neutral","sadness","out_of_scope","unclear"],
 "emotion_expression": ["explicit","implicit","none","unclear"],
 "language_style": ["native_malayalam","manglish","mixed","out_of_scope"],
}
FEATURES = ["sarcasm","irony","negation","rhetorical_question","emoji","slang","context_dependent"]
META = ["platform","domain","platform_context","source_url","source","source_citation","data_origin","split_group","collector_id","collection_date","dataset_version"]
EMOJI = {"positive":"😊","negative":"🙁","neutral":"➖","anger":"😠","disgust":"🤢","joy":"😄","sadness":"😢","explicit":"📢","implicit":"🔍","none":"➖","unclear":"❔","out_of_scope":"🧩","native_malayalam":"മ","manglish":"Aa","mixed":"മ + Aa"}
TITLES = {"sentiment":"01 · Overall sentiment","emotion":"02 · Dominant emotion","emotion_expression":"03 · How is it expressed?","language_style":"04 · Language style"}
def now(): return datetime.now(timezone.utc)
def oid(value):
    try: return ObjectId(value)
    except (InvalidId, TypeError): abort(404)
def csrf():
    if "_csrf" not in session: session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]
app.jinja_env.globals.update(csrf=csrf, labels=LABELS, features=FEATURES, emoji=EMOJI, titles=TITLES)
@app.before_request
def check_csrf():
    if request.method == "POST" and not secrets.compare_digest(str(request.form.get("_csrf","")),str(session.get("_csrf","missing"))):
        abort(400, "Invalid form token. Reload and try again.")
@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Cache-Control"]="no-store"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self' 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return response
def login_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get("user"): return redirect(url_for("login"))
        if session["user"] != ADMIN and not db.users.find_one({"username":session["user"],"active":True}):
            session.clear(); return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapped
def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*a, **kw):
        if session.get("user") != ADMIN: abort(403)
        return fn(*a, **kw)
    return wrapped

BASE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DHWANI • Annotation Studio</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f1fa;color:#28213c;font:16px/1.6 system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:24px}header{background:#302448;color:white;padding:18px 24px}nav{max-width:1000px;margin:auto;display:flex;align-items:center;gap:18px;flex-wrap:wrap}nav a{color:#f1eaff;text-decoration:none}nav strong{font-size:22px;margin-right:auto}h1,h2,h3,p{margin:0 0 12px}h1{font-size:30px;letter-spacing:-1px}h2{font-size:18px}.card{background:white;border:1px solid #e5def0;border-radius:18px;padding:22px;margin:14px 0;box-shadow:0 4px 16px #32244308}.comment{font-size:25px;line-height:1.85;white-space:pre-wrap;overflow-wrap:anywhere;border-left:5px solid #9277c6;padding:10px 18px;background:#f9f7fd;border-radius:8px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px}.grid .card{margin:0}small,.muted{color:#766c87}label.option{display:block;padding:9px 12px;background:#f7f5fb;border:1px solid #e8e3f1;border-radius:10px;margin:6px 0;cursor:pointer}label.option:has(input:checked){background:#e5d9fa;border-color:#987bc9}input[type=radio],input[type=checkbox]{accent-color:#7754b2;margin-right:8px}input:not([type=radio]):not([type=checkbox]),textarea,select{width:100%;font:inherit;padding:11px;border:1px solid #d8d0e3;border-radius:9px;background:white;color:#28213c}textarea{min-height:86px}button,.button{background:#6c4ca4;color:white;border:0;border-radius:10px;padding:10px 18px;font:600 15px system-ui;cursor:pointer;text-decoration:none;display:inline-block}button.secondary,.secondary{background:#e9e2f3;color:#382857}button:hover,.button:hover{filter:brightness(.95)}.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.notice{background:#e0f3ed;border:1px solid #b8dfd0;border-radius:10px;padding:12px;margin:10px 0}.tag{font-size:12px;font-weight:700;letter-spacing:1.5px;color:#7655a6}.stat{font-size:30px;font-weight:700;color:#67439a}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:10px;text-align:left;border-bottom:1px solid #e9e3f0;overflow-wrap:anywhere}form.inline{display:inline}footer{text-align:center;color:#766c87;font-size:13px;padding:24px}a{color:#6846a1}.scroll{overflow:auto}@media(max-width:550px){main{padding:12px}.card{padding:15px}.comment{font-size:21px}nav{gap:10px}}
</style></head><body><header><nav><strong>dhwani ✳</strong>{% if session.user %}<a href="{{url_for('home')}}">Annotate</a><a href="{{url_for('history')}}">My work</a><a href="{{url_for('statistics')}}">Statistics</a>{% if session.user==admin %}<a href="{{url_for('manage')}}">Admin</a>{% endif %}<form class="inline" method="post" action="{{url_for('logout')}}"><input type="hidden" name="_csrf" value="{{csrf()}}"><button class="secondary">Sign out</button></form>{% endif %}</nav></header><main>{% for message in get_flashed_messages() %}<div class="notice">{{message}}</div>{% endfor %}BODY</main><footer>DHWANI · Malayalam Language Research · Dataset v1.0</footer></body></html>"""
def page(body,**kw): return render_template_string(BASE.replace("BODY",body),admin=ADMIN,**kw)
FORM = """<div class="grid">{% for field,options in labels.items() %}<section class="card"><h2>{{titles[field]}}</h2>{% for option in options %}<label class="option"><input type="radio" required name="{{field}}" value="{{option}}">{{emoji.get(option,'')}} {{option.replace('_',' ').capitalize()}}</label>{% endfor %}</section>{% endfor %}</div><section class="card"><h2>05 · Little clues <small>(optional)</small></h2><div class="row">{% for feature in features %}<label class="option"><input type="checkbox" name="linguistic_features" value="{{feature}}">{{feature.replace('_',' ')}}</label>{% endfor %}</div><h2>06 · Researcher's notes <small>(optional)</small></h2><textarea name="annotation_note" maxlength="2000" placeholder="Explain ambiguity or indirect meaning"></textarea></section><p class="muted">Implicit does not always mean sarcasm. Select unclear rather than guessing. Neutral emotion means no discernible emotion.</p>"""
def fields():
    out={k:request.form.get(k,"") for k in LABELS}
    if any(out[k] not in choices for k,choices in LABELS.items()): abort(400,"Choose every required label.")
    e,x=out["emotion"],out["emotion_expression"]
    if e=="neutral" and x not in {"none","unclear"}: abort(400,"Neutral emotion requires none or unclear expression.")
    if e in {"anger","disgust","joy","sadness"} and x=="none": abort(400,"An identifiable emotion cannot have no expression.")
    out["implicit_emotion"]="yes" if x=="implicit" else "no" if x in {"explicit","none"} else ""
    out["implicit_emotion_type"]=e if x=="implicit" and e in {"anger","disgust","joy","sadness"} else ""
    out["linguistic_features"]=[f for f in FEATURES if f in request.form.getlist("linguistic_features")]
    out["annotation_note"]=request.form.get("annotation_note","").strip()[:2000]
    return out

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        from datetime import timedelta
        user=request.form.get("username","").strip().lower()
        password=request.form.get("password","")
        key=hashlib.sha256((request.remote_addr or "unknown").encode()).hexdigest()
        attempt=db.login_attempts.find_one({"_id":key})
        if attempt and attempt["count"]>=20 and attempt["expires"].replace(tzinfo=timezone.utc)>now():
            abort(429,"Too many login attempts. Try again in 15 minutes.")
        record=db.users.find_one({"username":user,"active":True}) if user!=ADMIN else None
        valid=secrets.compare_digest(password.encode(),ADMIN_PASSWORD.encode()) if user==ADMIN else bool(record and check_password_hash(record["password_hash"],password))
        if valid:
            db.login_attempts.delete_one({"_id":key}); session.clear(); session["user"]=user; session.permanent=True
            return redirect(url_for("home"))
        if not attempt or attempt["expires"].replace(tzinfo=timezone.utc)<=now():
            db.login_attempts.replace_one({"_id":key},{"_id":key,"count":1,"expires":now()+timedelta(minutes=15)},upsert=True)
        else: db.login_attempts.update_one({"_id":key},{"$inc":{"count":1}})
        flash("Incorrect username or password.")
    return page("""<section class="card" style="max-width:430px;margin:40px auto"><p class="tag">RESEARCH STUDIO</p><h1>Welcome back ✨</h1><p class="muted">Every comment tells a story. Discover the emotion behind it.</p><form method="post"><input type="hidden" name="_csrf" value="{{csrf()}}"><p><label>Username<input name="username" required maxlength="64" autocomplete="username"></label></p><p><label>Password<input name="password" type="password" required maxlength="256" autocomplete="current-password"></label></p><button>Sign in</button></form><p class="muted">Ask your project admin for an account.</p></section>""")
@app.post("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.get("/")
@login_required
def home():
    user=session["user"]
    pipeline=[{"$lookup":{"from":"annotations","localField":"_id","foreignField":"comment_id","as":"labels"}},
              {"$match":{"labels.annotator":{"$ne":user}}},
              {"$lookup":{"from":"reviews","localField":"_id","foreignField":"comment_id","as":"review"}},
              {"$match":{"review":{"$size":0}}},
              {"$addFields":{"n":{"$size":"$labels"}}},{"$match":{"n":{"$lt":2}}},
              {"$sort":{"n":1,"_id":1}},{"$project":{"labels":0,"review":0}},{"$limit":100}]
    candidates=list(db.comments.aggregate(pipeline))
    selected=request.args.get("comment")
    if selected:
        comment=next((c for c in candidates if str(c["_id"])==selected),None)
    else: comment=None
    # Skip rotates among eligible comments. No permanent exclusion.
    skip=request.args.get("skip")
    if comment is None and candidates:
        comment=next((c for c in candidates if str(c["_id"])!=skip),candidates[0])
    return page("""<p class="tag">DHWANI / BEHIND THE WORDS</p><h1>Ready to annotate?</h1><div class="grid"><section class="card"><small>My annotations</small><div class="stat">{{mine}}</div></section><section class="card"><small>Collected comments</small><div class="stat">{{total}}</div></section><section class="card"><small>Finalized comments</small><div class="stat">{{reviewed}}</div></section></div>{% if c %}<section class="card"><p class="tag">COMMENT {{c.record_id}}</p><div class="comment">{{c.text}}</div><p class="muted">Read the wording carefully and infer only what the text supports.</p>{% if candidates|length>1 %}<form method="get"><label>Choose another available comment<select name="comment">{% for item in candidates %}<option value="{{item._id}}" {% if item._id==c._id %}selected{% endif %}>{{item.record_id}} · {{item.text[:60]}}</option>{% endfor %}</select></label><button class="secondary">Open</button></form>{% endif %}</section><form method="post" action="{{url_for('annotate',cid=c._id)}}"><input type="hidden" name="_csrf" value="{{csrf()}}">"""+FORM+"""<div class="row"><a class="button secondary" href="{{url_for('home',skip=c._id)}}">Skip</a><button>Submit &amp; next →</button></div></form>{% else %}<section class="card"><h2>All caught up!</h2><p>No eligible comments right now. Each comment needs two independent annotations before review.</p></section>{% endif %}""",c=comment,candidates=candidates,mine=db.annotations.count_documents({"annotator":user}),total=db.comments.count_documents({}),reviewed=db.reviews.count_documents({"annotation_status":"human_validated"}))
@app.post("/annotate/<cid>")
@login_required
def annotate(cid):
    ident=oid(cid)
    if not db.comments.find_one({"_id":ident}): abort(404)
    if db.reviews.find_one({"comment_id":ident}): abort(409,"Already reviewed.")
    if db.annotations.count_documents({"comment_id":ident})>=2: flash("This comment has enough annotations. Please choose another."); return redirect(url_for("home"))
    data=fields()
    try: db.annotations.insert_one({"comment_id":ident,"annotator":session["user"],**data,"submitted_at":now()})
    except DuplicateKeyError: flash("You already annotated that comment.")
    else: flash("Annotation saved. Thank you! ✨")
    return redirect(url_for("home"))
@app.get("/history")
@login_required
def history():
    rows=list(db.annotations.aggregate([{"$match":{"annotator":session["user"]}},{"$sort":{"submitted_at":-1}},{"$limit":200},{"$lookup":{"from":"comments","localField":"comment_id","foreignField":"_id","as":"comment"}},{"$unwind":"$comment"}]))
    return page("""<h1>My work</h1><p class="muted">Your latest 200 annotations. Other annotators' labels stay hidden.</p>{% for a in rows %}<section class="card"><p>{{a.comment.text}}</p><small>{{a.sentiment}} · {{a.emotion}} · {{a.emotion_expression}} · {{a.language_style}}</small></section>{% else %}<p>No annotations yet.</p>{% endfor %}""",rows=rows)
def clean(text):
    text=unicodedata.normalize("NFC",text).strip()
    text=re.sub(r"https?://\S+|www\.\S+","[URL]",text,flags=re.I)
    text=re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b","[EMAIL]",text)
    text=re.sub(r"(?<!\w)@[\w.]+","[USER]",text)
    text=re.sub(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)","[PHONE]",text)
    return text
@app.get("/admin")
@admin_required
def manage():
    users=list(db.users.find({},{"password_hash":0}).sort("username",1))
    queue=list(db.comments.aggregate([{"$lookup":{"from":"annotations","localField":"_id","foreignField":"comment_id","as":"labels"}},{"$match":{"labels.1":{"$exists":True}}},{"$lookup":{"from":"reviews","localField":"_id","foreignField":"comment_id","as":"review"}},{"$match":{"review":{"$size":0}}},{"$limit":100}]))
    return page("""<h1>Research dashboard</h1><div class="grid"><section class="card"><h2>Import comments</h2><p class="muted">UTF-8 CSV, required column: text. Include provenance metadata from the DHWANI schema. Review privacy before uploading. Existing labels are ignored.</p><form method="post" enctype="multipart/form-data" action="{{url_for('upload')}}"><input type="hidden" name="_csrf" value="{{csrf()}}"><input type="file" name="file" accept=".csv" required><p><label><input type="checkbox" name="reviewed" required>I reviewed this file for personal information and reuse permissions.</label></p><button>Import CSV</button></form></section><section class="card"><h2>Create team account</h2><form method="post" action="{{url_for('create_user')}}"><input type="hidden" name="_csrf" value="{{csrf()}}"><p><input name="username" placeholder="Username" required></p><p><input name="password" type="password" placeholder="Strong password (12+ characters)" required minlength="12"></p><button>Create annotator</button></form><p class="muted">Share each password privately; no public signup.</p></section></div><section class="card"><h2>Team progress</h2>{% for u in users %}<p>{{u.username}} · {{u.count}} annotations · {{'active' if u.active else 'disabled'}}</p>{% endfor %}<p>{{admin}} · {{admin_count}} annotations (admin)</p></section><section class="card"><h2>Review queue</h2><p class="muted">Two independent annotations required. Review agreements as well as disagreements.</p>{% for c in queue %}<p><a href="{{url_for('review',cid=c._id)}}">{{c.record_id}} — {{c.text[:100]}}</a></p>{% else %}<p>No comments ready for review.</p>{% endfor %}</section><section class="card"><h2>Export</h2><p>Gold CSV contains finalized human-reviewed records only. Raw annotations retain independent judgments for agreement analysis.</p><div class="row"><a class="button" href="{{url_for('export_gold')}}">Gold dataset CSV</a><a class="button secondary" href="{{url_for('export_raw')}}">Raw annotations CSV</a></div></section>""",users=[{**u,"count":db.annotations.count_documents({"annotator":u["username"]})} for u in users],queue=queue,admin_count=db.annotations.count_documents({"annotator":ADMIN}))
@app.post("/admin/users")
@admin_required
def create_user():
    name=request.form.get("username","").strip().lower()
    password=request.form.get("password","")
    if name==ADMIN or not re.fullmatch(r"[a-z0-9_.-]{2,64}",name) or not 12<=len(password)<=256: abort(400,"Invalid username or password.")
    try: db.users.insert_one({"username":name,"password_hash":generate_password_hash(password),"active":True,"created_at":now()})
    except DuplicateKeyError: flash("Username already exists.")
    else: flash("Account created.")
    return redirect(url_for("manage"))
@app.post("/admin/upload")
@admin_required
def upload():
    if request.form.get("reviewed")!="on": abort(400,"Privacy review required.")
    try: reader=csv.DictReader(io.StringIO(request.files["file"].read().decode("utf-8-sig")))
    except (KeyError,UnicodeDecodeError): abort(400,"Upload a UTF-8 CSV.")
    if not reader.fieldnames or "text" not in reader.fieldnames: abort(400,"CSV requires a text column.")
    added=duplicates=invalid=0
    for row in reader:
        text=clean(row.get("text") or "")
        if not text or len(text)>5000: invalid+=1; continue
        key=hashlib.sha256(" ".join(unicodedata.normalize("NFKC",text).casefold().split()).encode()).hexdigest()
        meta={k:(row.get(k) or "").strip()[:2000] for k in META}
        if meta["data_origin"] not in {"collected","public_dataset","synthetic"}: invalid+=1; continue
        meta["dataset_version"]=meta["dataset_version"] or "DHWANI_v1.0"
        # Do not invent source groups; retain supplied identifiers.
        try: db.comments.insert_one({"text":text,"text_hash":key,"record_id":row.get("record_id","").strip() if row.get("record_id") else "DHWANI-"+key[:20],**meta,"created_at":now()})
        except DuplicateKeyError: duplicates+=1
        else: added+=1
    flash(f"Imported {added}; duplicates or repeated IDs {duplicates}; invalid {invalid}.")
    return redirect(url_for("manage"))
@app.route("/admin/review/<cid>",methods=["GET","POST"])
@admin_required
def review(cid):
    ident=oid(cid); c=db.comments.find_one({"_id":ident})
    if not c: abort(404)
    if db.reviews.find_one({"comment_id":ident}): abort(409,"Already reviewed.")
    annotations=list(db.annotations.find({"comment_id":ident}).sort("submitted_at",1))
    if len(annotations)<2: abort(409,"Two annotations required.")
    if request.method=="POST":
        status=request.form.get("status")
        if status=="excluded":
            data={"annotation_note":request.form.get("exclusion_note","").strip()[:2000]}
            if not data["annotation_note"]: abort(400,"Provide exclusion reason.")
        elif status=="human_validated":
            data=fields()
            if any(v in {"unclear","out_of_scope"} for k,v in data.items() if k in LABELS): abort(400,"Resolve uncertainty or exclude the record.")
        else: abort(400)
        try: db.reviews.insert_one({"comment_id":ident,**data,"annotation_status":status,"reviewer_id":session["user"],"reviewed_at":now()})
        except DuplicateKeyError: abort(409,"Already reviewed.")
        flash("Review saved."); return redirect(url_for("manage"))
    return page("""<h1>Adjudicate {{c.record_id}}</h1><section class="card"><div class="comment">{{c.text}}</div></section><div class="grid">{% for a in annotations %}<section class="card"><h2>{{a.annotator}}</h2><p>{{a.sentiment}} · {{a.emotion}} · {{a.emotion_expression}} · {{a.language_style}}</p><p>{{a.annotation_note}}</p></section>{% endfor %}</div><form method="post"><input type="hidden" name="_csrf" value="{{csrf()}}"><input type="hidden" name="status" value="human_validated">"""+FORM+"""<button>Finalize gold labels</button></form><section class="card"><form method="post"><input type="hidden" name="_csrf" value="{{csrf()}}"><input type="hidden" name="status" value="excluded"><label>Exclusion reason<textarea name="exclusion_note" required></textarea></label><button class="secondary">Exclude comment</button></form></section>""",c=c,annotations=annotations)

GOLD=["record_id","text","sentiment","emotion","implicit_emotion","implicit_emotion_type","emotion_expression","language_style",*META,"annotation_status","annotation_note","linguistic_features","reviewer_id"]
def csv_response(rows,columns,name):
    output=io.StringIO(); writer=csv.DictWriter(output,fieldnames=columns,extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:"|".join(v) if isinstance(v,list) else v for k,v in row.items() if k in columns})
    return Response("\ufeff"+output.getvalue(),mimetype="text/csv; charset=utf-8",headers={"Content-Disposition":f'attachment; filename="{name}"'})
@app.get("/admin/export/gold")
@admin_required
def export_gold():
    rows=db.reviews.aggregate([{"$match":{"annotation_status":"human_validated"}},{"$lookup":{"from":"comments","localField":"comment_id","foreignField":"_id","as":"comment"}},{"$unwind":"$comment"}])
    return csv_response(({**r["comment"],**r} for r in rows),GOLD,"DHWANI_gold.csv")
@app.get("/admin/export/raw")
@admin_required
def export_raw():
    rows=db.annotations.aggregate([{"$lookup":{"from":"comments","localField":"comment_id","foreignField":"_id","as":"comment"}},{"$unwind":"$comment"}])
    return csv_response(({**r["comment"],**r} for r in rows),GOLD+["annotator","submitted_at"],"DHWANI_independent_annotations.csv")

# Shared aggregate dashboard. Raw judgments and gold labels have different
# denominators; neither individual comments nor annotator identities are shown.
STAT_DIMENSIONS = {
    "sentiment": ("Sentiment", LABELS["sentiment"]),
    "emotion": ("Dominant emotion", LABELS["emotion"]),
    "emotion_expression": ("Emotion expression", LABELS["emotion_expression"]),
    "language_style": ("Language style", LABELS["language_style"]),
    "implicit_emotion": ("Implicit emotion presence", ["yes", "no"]),
}
STAT_COLORS = {
    "positive": "#21867a", "negative": "#c65e70", "neutral": "#8992a4",
    "anger": "#c65e70", "disgust": "#768d49", "joy": "#c89527",
    "sadness": "#6386c6", "explicit": "#3b8e87", "implicit": "#8660bd",
    "none": "#8992a4", "yes": "#8660bd", "no": "#8992a4",
    "native_malayalam": "#21867a", "manglish": "#b98836", "mixed": "#8660bd",
    "unclear": "#a8a1b4", "out_of_scope": "#a8a1b4", "other": "#a8a1b4",
}

def stat_snapshot(collection, match=None):
    facets = {
        "total": [{"$count": "n"}],
        "unique": [{"$group": {"_id": "$comment_id"}}, {"$count": "n"}],
    }
    for field in STAT_DIMENSIONS:
        facets[field] = [{"$group": {"_id": "$" + field, "n": {"$sum": 1}}}]
    pipeline = ([{"$match": match}] if match is not None else []) + [{"$facet": facets}]
    result = next(iter(collection.aggregate(pipeline)), {})
    def count(key):
        return result.get(key, [{}])[0].get("n", 0) if result.get(key) else 0
    return result, count("total"), count("unique")

def stat_distributions(snapshot, denominator):
    cards = []
    for field, (heading, options) in STAT_DIMENSIONS.items():
        counts = {option: 0 for option in options}
        counts["other"] = 0
        for group in snapshot.get(field, []):
            key = group.get("_id")
            if isinstance(key, str) and key in options:
                counts[key] += group["n"]
            else:
                counts["other"] += group["n"]
        rows = []
        for key, n in counts.items():
            if key == "other" and not n:
                continue
            label = ("Unclear / not recorded" if field == "implicit_emotion" else "Other / not recorded") if key == "other" else key.replace("_", " ").capitalize()
            rows.append({"label": label, "count": n,
                         "pct": 100 * n / denominator if denominator else 0,
                         "color": STAT_COLORS.get(key, "#8660bd")})
        cards.append({"heading": heading, "rows": rows})
    return cards

@app.get("/statistics")
@login_required
def statistics():
    view = request.args.get("view", "raw")
    if view not in {"raw", "gold"}:
        view = "raw"
    raw, raw_n, unique_n = stat_snapshot(db.annotations)
    gold, gold_n, _ = stat_snapshot(db.reviews, {"annotation_status": "human_validated"})
    total_comments = db.comments.count_documents({})
    coverage = 100 * unique_n / total_comments if total_comments else 0
    snapshot, denominator = (gold, gold_n) if view == "gold" else (raw, raw_n)
    return page("""<p class="tag">DHWANI / DATASET INSIGHTS</p>
<h1>Dataset statistics</h1>
<p class="muted">A shared view of annotation progress and class balance. Counts include every team member.</p>
<div class="grid">
<section class="card"><small>Collected comments</small><div class="stat">{{'{:,}'.format(total_comments)}}</div></section>
<section class="card"><small>Comments annotated at least once</small><div class="stat">{{'{:,}'.format(unique_n)}}</div><small>{{'%.1f'|format(coverage)}}% coverage</small></section>
<section class="card"><small>Independent annotations</small><div class="stat">{{'{:,}'.format(raw_n)}}</div></section>
<section class="card"><small>Finalized comments</small><div class="stat">{{'{:,}'.format(gold_n)}}</div></section>
</div>
<section class="card">
<div class="row"><h2 style="margin:0 auto 0 0">Label distributions</h2><a href="{{url_for('statistics', view=view)}}">Refresh</a></div>
<div class="row" style="margin:12px 0">
<a class="button {% if view!='raw' %}secondary{% endif %}" href="{{url_for('statistics',view='raw')}}" {% if view=='raw' %}aria-current="page"{% endif %}>All annotations</a>
<a class="button {% if view!='gold' %}secondary{% endif %}" href="{{url_for('statistics',view='gold')}}" {% if view=='gold' %}aria-current="page"{% endif %}>Validated dataset</a>
</div>
{% if view=='raw' %}
<p class="muted">Based on {{'{:,}'.format(denominator)}} independent judgments, including unclear and out-of-scope labels. A comment annotated by two people contributes two judgments; these are not final dataset labels.</p>
{% else %}
<p class="muted">Based on {{'{:,}'.format(denominator)}} human-validated comments, counted once each. Excluded and pending comments are not included.</p>
{% endif %}
<p class="muted">All data origins are included. Each percentage uses the selected record count as its denominator. Rounding may cause displayed totals to differ slightly from 100%.</p>
{% if not denominator %}<div class="notice">No records in this view yet. Distributions will update as annotations are submitted or finalized.</div>{% endif %}
</section>
<div class="grid">
{% for card in cards %}
<section class="card">
<h2>{{card.heading}}</h2>
{% for item in card.rows %}
<div style="margin:12px 0">
<div class="row" style="justify-content:space-between;gap:6px"><span>{{item.label}}</span><strong style="font-variant-numeric:tabular-nums">{{'{:,}'.format(item.count)}} <small>({{'%.1f'|format(item.pct)}}%)</small></strong></div>
<div role="img" aria-label="{{item.label}}: {{'%.1f'|format(item.pct)}} percent" style="height:10px;background:#ede8f4;border-radius:10px;overflow:hidden;margin-top:5px"><div style="height:100%;width:{{item.pct}}%;background:{{item.color}};border-radius:10px"></div></div>
</div>
{% endfor %}
</section>
{% endfor %}
</div>
<p class="muted" style="margin-top:18px">Aggregate statistics only. Class frequencies are for monitoring dataset balance, not guidance for labeling individual comments.</p>
""", view=view, raw_n=raw_n, gold_n=gold_n, unique_n=unique_n,
       total_comments=total_comments, coverage=coverage, denominator=denominator,
       cards=stat_distributions(snapshot, denominator))

@app.get("/health")
def health():
    try: client.admin.command("ping")
    except PyMongoError: return "Database unavailable",503
    return "OK",200
@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(409)
@app.errorhandler(429)
def error(e):
    return page('<section class="card"><h1>{{code}}</h1><p>{{message}}</p><a class="button" href="{{url_for(\'home\')}}">Return to studio</a></section>',code=e.code,message=e.description),e.code
if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.getenv("PORT","8000")),debug=False)
