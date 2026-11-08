from flask import Blueprint, jsonify
from db import get_db, rows
import cache

bp = Blueprint("public", __name__, url_prefix="/api/public")


@bp.get("/landing")
def landing():
    """Landing page data (no login needed). Cached in Redis for 60 seconds."""
    def load():
        open_exams = rows(get_db(), """SELECT e.name,e.exam_type,c.code course_code FROM exams e JOIN courses c ON c.id=e.course_id
            WHERE e.status='Booking Open' ORDER BY e.id DESC LIMIT 5""")
        return {"open_count": len(open_exams), "open_exams": open_exams}
    return jsonify(cache.cached("landing", 60, load))
