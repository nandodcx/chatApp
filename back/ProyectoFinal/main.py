from flask import Flask, render_template
import mysql.connector

app = Flask(__name__)

def crear_conexion():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="pruebas_hilos"
    )

@app.route("/")
def agenda():
    conn = crear_conexion()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM usuarios ORDER BY nombre ASC")
    usuarios = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("agenda.html", usuarios=usuarios)

if __name__ == "__main__":
    app.run(debug=True)
