from PIL import Image, ImageDraw, ImageFont
import os
import mysql.connector

def crear_conexion():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="pruebas_hilos"
    )

def generar_ticket(usuario):
    template = Image.new("RGB", (400, 200), "white")
    draw = ImageDraw.Draw(template)

    fuente = ImageFont.load_default()

    draw.text((20, 40), f"Usuario: {usuario['nombre']}", fill="black", font=fuente)
    draw.text((20, 80), f"Email: {usuario['email']}", fill="black", font=fuente)
    draw.text((20, 120), f"Fecha: {usuario['fecha_registro']}", fill="black", font=fuente)

    filename = f"tickets/ticket_{usuario['id']}.png"
    template.save(filename)

def generar_tickets():
    conn = crear_conexion()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM usuarios")
    usuarios = cursor.fetchall()

    os.makedirs("tickets", exist_ok=True)

    for u in usuarios:
        generar_ticket(u)

    cursor.close()
    conn.close()

generar_tickets()
