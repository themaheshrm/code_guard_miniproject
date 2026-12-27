def find_student(db, name):
    cur = db.cursor()
    cur.execute(
        "SELECT * FROM grades "
        "WHERE name = '%s'" % name)
    return cur.fetchall()
