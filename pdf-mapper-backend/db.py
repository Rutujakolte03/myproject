# db.py
import sqlite3, json, os

DB_PATH = os.path.join(os.path.dirname(__file__), "annotations.db")

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pdf_annotations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            process INTEGER,
            form_id INTEGER,
            field_id INTEGER,
            field_name TEXT,
            field_header TEXT,
            bbox TEXT,              -- JSON string (e.g., [x1,y1,x2,y2] or {x1:..., ...})
            page INTEGER,
            scale REAL,
            field_type TEXT,
            metadata TEXT           -- JSON string
        );
    """)
    conn.commit()
    conn.close()

def insert_annotations(items):
    conn = get_conn()
    cur = conn.cursor()
    for item in items:
        cur.execute("""
            INSERT INTO pdf_annotations
            (process, form_id, field_id, field_name, field_header, bbox, page, scale, field_type, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["process"],
            item["form_id"],
            item["field_id"],
            item["field_name"],
            item.get("field_header",""),
            json.dumps(item["bbox"]),            # store as JSON string
            item["page"],
            float(item.get("scale", 1.0)),
            item.get("field_type",""),
            json.dumps(item.get("metadata", {})) # store as JSON string
        ))
    conn.commit()
    conn.close()

def fetch_annotations(process_id, form_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, process, form_id, field_id, field_name, field_header, bbox, page, scale, field_type, metadata
        FROM pdf_annotations
        WHERE process=? AND form_id=?
        ORDER BY id ASC
    """, (process_id, form_id))
    rows = cur.fetchall()
    conn.close()

    results = []
    for r in rows:
        (rid, process, form_id, field_id, field_name, field_header, bbox, page, scale, field_type, metadata) = r
        # Build response item compatible with your sample structure
        results.append({
            "id": rid,
            "annotation": {
                # if you want normalized coords later, you can store dicts; here we just return what we saved
                "bbox": json.loads(bbox),
                "page": page,
                "field_id": field_id,
                "field_name": field_name,
                "field_header": field_header,
                "process": process,
                "form_id": form_id
            },
            "table_name": f"table_{process}_qc",
            "field_name": field_name,
            "field_type": field_type,
            "max_length": 0,
            "relation_type": "",
            "related_table_name": "",
            "related_field": "",
            "group": 1,
            "field_header": field_header,
            "placeholder": field_name.replace("_"," "),
            "required": False,
            "field_options": "[]",
            "types": field_type.lower().replace("field","") if field_type else "",
            "validation_code": None,
            "required_if": None,
            "regex_ptn": None,
            "form_id": form_id,
            "process_id": str(process)
        })
    return results
