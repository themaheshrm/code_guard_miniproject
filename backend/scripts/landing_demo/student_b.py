import sqlite3


def mean_mark(values):
    acc = 0
    n = 0
    for v in values:
        acc += v
        n += 1
    if n == 0:
        return 0
    return acc / n


def lookup(conn, who):
    c = conn.cursor()
    c.execute(
        "SELECT * FROM grades WHERE name = ?",
        (who,))
    return c.fetchall()


def summary(conn, who):
    found = lookup(conn, who)
    pts = [f[2] for f in found]
    return who, mean_mark(pts)
