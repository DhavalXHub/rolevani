"""Save every table to one file, or load such a file into an empty database that has the same migrations.

The file holds personal data. Keep it out of git and delete it when it is no longer needed.
From api/:  MIGRATION_DATABASE_URL=... uv run python ../scripts/backup.py save rolevani.backup
            MIGRATION_DATABASE_URL=... uv run python ../scripts/backup.py restore rolevani.backup
"""
import io
import os
import sys
import zipfile

import psycopg
from psycopg import sql

TABLES = """SELECT table_name FROM information_schema.tables
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name"""
# Generated columns are worked out again by the database.
COLUMNS = """SELECT column_name FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = %s AND is_generated = 'NEVER' ORDER BY ordinal_position"""


def names(connection, query, values=()):
    return [row[0] for row in connection.execute(query, values)]


def copy(table, columns, direction):
    return sql.SQL("COPY {} ({}) " + direction).format(sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)))


def save(connection, path):
    connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
        for table in names(connection, TABLES):
            columns = names(connection, COLUMNS, (table,))
            with bundle.open(table, "w", force_zip64=True) as file, connection.cursor().copy(copy(table, columns, "TO STDOUT")) as rows:
                file.write((",".join(columns) + "\n").encode())
                for block in rows:
                    file.write(block)


def restore(connection, path):
    with zipfile.ZipFile(path) as bundle:
        # The migrations fill some tables with first values, which the backup replaces.
        connection.execute(sql.SQL("TRUNCATE {} CASCADE").format(sql.SQL(", ").join(map(sql.Identifier, bundle.namelist()))))
        connection.execute("SET LOCAL session_replication_role = replica")
        for table in bundle.namelist():
            with bundle.open(table) as file, connection.cursor() as cursor:
                columns = file.readline().decode().strip().split(",")
                with cursor.copy(copy(table, columns, "FROM STDIN")) as rows:
                    while block := file.read(io.DEFAULT_BUFFER_SIZE * 64):
                        rows.write(block)
        for table, column, sequence in connection.execute("""
            SELECT table_name, column_name, pg_get_serial_sequence(quote_ident(table_name), column_name)
            FROM information_schema.columns WHERE table_schema = 'public'""").fetchall():
            if sequence:
                highest = sql.SQL("SELECT setval(%s, coalesce(max({}), 0) + 1, false) FROM {}")
                connection.execute(highest.format(sql.Identifier(column), sql.Identifier(table)), (sequence,))


def main():
    action, path = sys.argv[1:]
    with psycopg.connect(os.environ["MIGRATION_DATABASE_URL"]) as connection:
        {"save": save, "restore": restore}[action](connection, path)
        for table in names(connection, TABLES):
            count = connection.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()[0]
            print(f"{table}: {count}")


if __name__ == "__main__":
    main()
