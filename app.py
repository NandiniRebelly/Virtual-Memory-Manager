import csv
import io
import os

from flask import Flask, render_template, request, jsonify, Response, send_file, g

from auth import generate_token, token_required
from database import Database
from memory_manager import VirtualMemoryManager

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

db = Database()

# One VirtualMemoryManager per logged-in user, kept in memory for the
# life of the process. Keyed by user_id. This is intentionally simple
# (no persistence of live frame/TLB state across server restarts) --
# the access *history* is what's persisted, in SQLite.
managers = {}


def get_manager(user_id):
    if user_id not in managers:
        managers[user_id] = VirtualMemoryManager()
    return managers[user_id]


# ----------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/login")
def login_page():
    return render_template("login.html")


# ----------------------------------------------------------------------
# Auth API
# ----------------------------------------------------------------------

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(force=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    created = db.create_user(username, password)

    if not created:
        return jsonify({"error": "That username is already taken"}), 409

    return jsonify({"status": "registered"}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(force=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    user_id = db.verify_user(username, password)

    if user_id is None:
        return jsonify({"error": "Invalid username or password"}), 401

    token = generate_token(user_id, username)

    return jsonify({"token": token, "username": username})


@app.route("/api/me")
@token_required
def me():
    return jsonify({"user_id": g.user_id, "username": g.username})


# ----------------------------------------------------------------------
# Simulator API (all protected)
# ----------------------------------------------------------------------

@app.route("/access", methods=["POST"])
@token_required
def access():
    data = request.get_json(force=True)
    page = int(data["page"])
    algo = data["algo"]

    vmm = get_manager(g.user_id)
    result = vmm.access_page(page, algo, g.user_id, g.username)

    return jsonify(result)


@app.route("/reset", methods=["POST"])
@token_required
def reset():
    get_manager(g.user_id).reset()
    return jsonify({"status": "reset"})


@app.route("/history")
@token_required
def history():

    page = request.args.get("page")
    algorithm = request.args.get("algorithm")
    status = request.args.get("status")

    page_int = int(page) if page not in (None, "") else None

    rows = db.filter_history(g.user_id, page=page_int, algorithm=algorithm, status=status)

    result = [
        {
            "page": row[0],
            "algorithm": row[1],
            "status": row[2],
            "page_faults": row[3],
            "thrashing": row[4],
            "timestamp": row[5],
        }
        for row in rows
    ]

    return jsonify(result)


@app.route("/history/clear", methods=["POST"])
@token_required
def clear_history():
    db.clear_history(g.user_id)
    return jsonify({"status": "cleared"})


@app.route("/analytics")
@token_required
def analytics():

    total = db.total_requests(g.user_id)
    tlb_hits = db.count_status(g.user_id, "TLB HIT")
    memory_hits = db.count_status(g.user_id, "MEMORY HIT")
    page_faults = db.count_status(g.user_id, "PAGE FAULT")

    thrashing_pct = round((page_faults / total) * 100, 1) if total else 0

    return jsonify({
        "total_requests": total,
        "tlb_hits": tlb_hits,
        "memory_hits": memory_hits,
        "page_faults": page_faults,
        "thrashing_percentage": thrashing_pct,
        "top_pages": db.top_pages(g.user_id),
    })


@app.route("/compare", methods=["POST"])
@token_required
def compare():
    """
    Algorithm comparison simulator: run the same access sequence through
    all four algorithms and report how many page faults each produces.
    Does not touch the database or the live per-user session.
    """

    data = request.get_json(force=True) or {}

    raw_sequence = data.get("sequence", "")
    frames = int(data.get("frames", 4))

    if isinstance(raw_sequence, str):
        try:
            sequence = [int(x.strip()) for x in raw_sequence.split(",") if x.strip() != ""]
        except ValueError:
            return jsonify({"error": "Sequence must be comma-separated integers"}), 400
    else:
        sequence = [int(x) for x in raw_sequence]

    if not sequence:
        return jsonify({"error": "Provide at least one page in the sequence"}), 400

    if frames < 1:
        return jsonify({"error": "Frame count must be at least 1"}), 400

    results = VirtualMemoryManager.simulate_all(sequence, frames)

    return jsonify({"sequence": sequence, "frames": frames, "results": results})


# ----------------------------------------------------------------------
# Export
# ----------------------------------------------------------------------

@app.route("/export/csv")
@token_required
def export_csv():

    rows = db.get_history(g.user_id)

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Page", "Algorithm", "Status", "Page Faults", "Thrashing", "Timestamp"])
    for row in rows:
        writer.writerow(row)

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=page_history.csv"},
    )


@app.route("/export/pdf")
@token_required
def export_pdf():

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

    rows = db.get_history(g.user_id)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=landscape(A4), topMargin=1.5 * cm, bottomMargin=1.5 * cm
    )

    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Smart Virtual Memory Manager &mdash; History for {g.username}", styles["Title"]),
        Spacer(1, 12),
    ]

    table_data = [["Page", "Algorithm", "Status", "Page Faults", "Thrashing", "Timestamp"]]
    table_data.extend([list(row) for row in rows])

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))

    elements.append(table)
    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="page_history.pdf",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
