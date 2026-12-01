"""Acceso seguro a MySQL con soporte transaccional explícito."""
import mysql.connector
from flask import current_app, g


def conexion():
    if "db" not in g:
        g.db = mysql.connector.connect(**current_app.config["DB"], autocommit=False)
    return g.db


def cerrar(_excepcion=None):
    db = g.pop("db", None)
    if db is not None:
        try:
            if _excepcion is not None:
                db.rollback()
        finally:
            db.close()


def consultar(sql: str, parametros: tuple = (), uno: bool = False):
    cursor = conexion().cursor(dictionary=True)
    try:
        cursor.execute(sql, parametros)
        return cursor.fetchone() if uno else cursor.fetchall()
    finally:
        cursor.close()


def ejecutar(sql: str, parametros: tuple = ()) -> int:
    """Ejecuta INSERT/UPDATE/DELETE parametrizado. Devuelve lastrowid."""
    cursor = conexion().cursor()
    try:
        cursor.execute(sql, parametros)
        return cursor.lastrowid
    finally:
        cursor.close()


def ejecutar_con_conteo(sql: str, parametros: tuple = ()) -> tuple[int, int]:
    """Ejecuta INSERT/UPDATE/DELETE y devuelve (lastrowid, rowcount)."""
    cursor = conexion().cursor()
    try:
        cursor.execute(sql, parametros)
        return cursor.lastrowid, cursor.rowcount
    finally:
        cursor.close()


def confirmar():
    conexion().commit()


def revertir():
    conexion().rollback()
