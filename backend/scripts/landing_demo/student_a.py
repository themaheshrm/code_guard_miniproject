import sqlite3


def average(scores):
    total = 0
    count = 0
    for s in scores:
        total += s
        count += 1
    if count == 0:
        return 0
    return total / count


def find_student(db, name):
    cur = db.cursor()
    cur.execute(f"SELECT * FROM grades WHERE name = '{name}'")
    return cur.fetchall()


def report(db, name):
    rows = find_student(db, name)
    marks = [r[2] for r in rows]
    return name, average(marks)
