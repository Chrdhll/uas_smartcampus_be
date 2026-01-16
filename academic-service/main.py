from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor
import os
import time

app = FastAPI()

# === KONEKSI DATABASE (Per Request) ===
def get_db_connection():
    retries = 5
    while retries > 0:
        try:
            conn = psycopg2.connect(
                host=os.getenv("DB_HOST"),
                database=os.getenv("DB_NAME"),
                user=os.getenv("DB_USER"),
                password=os.getenv("DB_PASSWORD")
            )
            return conn
        except Exception as e:
            print(f"⏳ Waiting for Postgres... Error: {e}")
            time.sleep(2)
            retries -= 1
    raise Exception("❌ Gagal konek ke DB")

# === SETUP TABEL (Startup) ===
@app.on_event("startup")
def startup():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Buat Tabel Courses
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id SERIAL PRIMARY KEY, 
                code TEXT,
                name TEXT, 
                credits INT,
                lecturer TEXT
            )
        """)
        # Buat Tabel Enrollments
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS enrollments (
                id SERIAL PRIMARY KEY, 
                student_id INT,
                course_id INT,
                FOREIGN KEY (course_id) REFERENCES courses(id)
            )
        """)
        conn.commit()
        print("✅ Database Tables Ready!")
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"⚠️ Error Setup DB: {e}")

# === MODEL DATA ===
class CourseCreate(BaseModel):
    code: str
    name: str
    sks: int
    lecturer: str

class CourseUpdate(BaseModel):
    code: str
    name: str
    sks: int
    lecturer: str

class EnrollmentCreate(BaseModel):
    student_id: int
    course_id: int

# === API ROUTES ===

@app.get("/")
def read_root():
    return {"message": "Academic Service Ready!"}

# 1. AMBIL SEMUA MATKUL
@app.get("/courses")
def get_courses():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor) # Definisi cursor di sini
    try:
        cursor.execute("SELECT id, code, name, credits as sks, lecturer FROM courses ORDER BY id DESC")
        courses = cursor.fetchall()
        return courses
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 2. TAMBAH MATKUL
@app.post("/courses")
def create_course(course: CourseCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO courses (code, name, credits, lecturer) VALUES (%s, %s, %s, %s) RETURNING id",
            (course.code, course.name, course.sks, course.lecturer)
        )
        new_id = cursor.fetchone()[0]
        conn.commit()
        return {"status": "success", "id": new_id}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 3. EDIT MATKUL
@app.put("/courses/{course_id}")
def update_course(course_id: int, course: CourseUpdate):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE courses SET code=%s, name=%s, credits=%s, lecturer=%s WHERE id=%s",
            (course.code, course.name, course.sks, course.lecturer, course_id)
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Matkul tidak ditemukan")
        return {"status": "success", "message": "Matkul berhasil diupdate"}
    except HTTPException as he:
        raise he
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 4. HAPUS MATKUL
@app.delete("/courses/{course_id}")
def delete_course(course_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM enrollments WHERE course_id = %s", (course_id,))
        cursor.execute("DELETE FROM courses WHERE id = %s", (course_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Matkul tidak ditemukan")
        return {"status": "success", "message": "Matkul berhasil dihapus"}
    except HTTPException as he:
        raise he
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 5. AMBIL KRS (ENROLL)
@app.post("/enroll")
def enroll_course(enrollment: EnrollmentCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM enrollments WHERE student_id = %s AND course_id = %s", 
                       (enrollment.student_id, enrollment.course_id))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Kamu sudah ambil mata kuliah ini!")

        cursor.execute("INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s)", 
                       (enrollment.student_id, enrollment.course_id))
        conn.commit()
        return {"status": "success"}
    except HTTPException as he:
        raise he
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()

# 6. LIHAT KRS SAYA
@app.get("/krs/{student_id}")
def get_student_krs(student_id: int):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    try:
        query = """
            SELECT c.id, c.code, c.name, c.credits as sks, c.lecturer 
            FROM courses c
            JOIN enrollments e ON c.id = e.course_id
            WHERE e.student_id = %s
            ORDER BY e.id DESC
        """
        cursor.execute(query, (student_id,))
        courses = cursor.fetchall()
        
        total_sks = sum(c["sks"] for c in courses)
        
        return {
            "student_id": student_id,
            "total_sks": total_sks,
            "courses": courses
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cursor.close()
        conn.close()