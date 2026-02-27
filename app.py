from datetime import date, datetime
from functools import wraps
from os import getenv

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from pymongo import MongoClient

from formularios import (
    FormularioAlumno,
    FormularioExcursion,
    FormularioInscripcion,
    FormularioLogin,
    FormularioPago,
)

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = getenv("SECRET_KEY", "dev-secret")

# -------------------------------
# CONEXION A MONGODB
# -------------------------------
cliente_mongo = MongoClient(getenv("MONGO_URI", "mongodb://localhost:27017/"))
base_datos = cliente_mongo["gestion_excursiones"]
tabla_alumnos = base_datos["alumnos"]
tabla_excursiones = base_datos["excursiones"]
tabla_inscripciones = base_datos["inscripciones"]
tabla_pagos = base_datos["pagos"]
tabla_usuarios = base_datos["usuarios"]


def inicializar_usuario_admin():
    if tabla_usuarios.count_documents({}) == 0:
        tabla_usuarios.insert_one({"usuario": "admin", "password": "admin123"})


inicializar_usuario_admin()


# -------------------------------
# UTILIDADES
# -------------------------------
def obtener_siguiente_id(coleccion, nombre_campo):
    ultimo = coleccion.find_one(sort=[(nombre_campo, -1)])
    return ultimo[nombre_campo] + 1 if ultimo else 1


def comprobar_login(funcion):
    @wraps(funcion)
    def envoltorio(*args, **kwargs):
        if "usuario" not in session:
            session["mensaje_login"] = "Debes iniciar sesion para acceder a esta pagina"
            return redirect(url_for("login"))
        return funcion(*args, **kwargs)

    return envoltorio


def validar_fechas_excursion(fecha_inicio, fecha_fin):
    if isinstance(fecha_inicio, str):
        fecha_inicio = date.fromisoformat(fecha_inicio)
    if isinstance(fecha_fin, str):
        fecha_fin = date.fromisoformat(fecha_fin)

    hoy = date.today()
    if fecha_inicio < hoy:
        return "La fecha de inicio no puede ser anterior a la fecha actual"
    if fecha_fin <= fecha_inicio:
        return "La fecha de fin debe ser posterior a la fecha de inicio"
    return None


def serializar(documento):
    if not documento:
        return None
    salida = {}
    for clave, valor in documento.items():
        if clave == "_id":
            salida["_id"] = str(valor)
        elif isinstance(valor, (date, datetime)):
            salida[clave] = valor.isoformat()
        else:
            salida[clave] = valor
    return salida


def actualizar_estado_pago(id_inscripcion):
    inscripcion = tabla_inscripciones.find_one({"id_inscripcion": id_inscripcion})
    if not inscripcion:
        return

    total_pagado = 0
    for pago in tabla_pagos.find({"id_inscripcion": id_inscripcion}):
        total_pagado += float(pago.get("importe", 0))

    precio_excursion = 0
    excursion = tabla_excursiones.find_one({"id_excursion": inscripcion["id_excursion"]})
    if excursion:
        precio_excursion = float(excursion.get("precio", 0))

    estado = "pendiente"
    if total_pagado > 0:
        estado = "parcial"
    if total_pagado >= precio_excursion > 0:
        estado = "pagado"

    tabla_inscripciones.update_one(
        {"id_inscripcion": id_inscripcion}, {"$set": {"estado_pago": estado}}
    )


# -------------------------------
# LOGIN / LOGOUT
# -------------------------------
@app.route("/", methods=["GET", "POST"])
def login():
    formulario = FormularioLogin()
    mensaje = session.pop("mensaje_login", None)

    if formulario.validate_on_submit():
        usuario = formulario.usuario.data
        password = formulario.password.data
        usuario_correcto = tabla_usuarios.find_one({"usuario": usuario, "password": password})

        if usuario_correcto:
            session["usuario"] = usuario
            return redirect(url_for("inicio"))
        mensaje = "Usuario o contrasena incorrectos"

    return render_template("login.html", form=formulario, mensaje=mensaje)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# -------------------------------
# INICIO
# -------------------------------
@app.route("/inicio")
def inicio():
    return render_template("inicio.html")


# -------------------------------
# ALUMNOS (WEB)
# -------------------------------
@app.route("/alumnos/listar")
def listar_alumnos():
    # búsqueda rápida de alumnos (US08)
    q = request.args.get("q", "").strip()
    if q:
        # buscar por nombre, apellidos o dni (case insensitive)
        alumnos = list(
            tabla_alumnos
            .find(
                {
                    "$or": [
                        {"nombre": {"$regex": q, "$options": "i"}},
                        {"apellidos": {"$regex": q, "$options": "i"}},
                        {"dni": {"$regex": q, "$options": "i"}},
                    ]
                }
            )
            .sort("id_alumno", 1)
        )
    else:
        alumnos = list(tabla_alumnos.find().sort("id_alumno", 1))
    return render_template("alumnos_listar.html", alumnos=alumnos)


# alias para coincidir con la documentación
@app.route("/alumnos/lista")
def listar_alumnos_alias():
    return redirect(url_for("listar_alumnos"))


@app.route("/alumnos/nuevo", methods=["GET", "POST"])
@comprobar_login
def nuevo_alumno():
    formulario = FormularioAlumno()
    mensaje = None

    if formulario.validate_on_submit():
        dni_existente = tabla_alumnos.find_one({"dni": formulario.dni.data})
        if dni_existente:
            mensaje = "Ya existe un alumno con ese DNI"
        else:
            alumno = {
                "id_alumno": obtener_siguiente_id(tabla_alumnos, "id_alumno"),
                "nombre": formulario.nombre.data,
                "apellidos": formulario.apellidos.data,
                "dni": formulario.dni.data,
                "fecha_nacimiento": formulario.fecha_nacimiento.data.isoformat(),
                "curso": formulario.curso.data,
                "telefono": formulario.telefono.data,
                "email": formulario.email.data,
            }
            tabla_alumnos.insert_one(alumno)
            return redirect(url_for("listar_alumnos"))

    return render_template("alumno_nuevo.html", form=formulario, mensaje=mensaje)


# -------------------------------
# EXCURSIONES (WEB)
# -------------------------------
@app.route("/excursiones/listar")
def listar_excursiones():
    excursiones = list(tabla_excursiones.find().sort("id_excursion", 1))
    return render_template("excursiones_listar.html", excursiones=excursiones)


@app.route("/excursiones/nueva", methods=["GET", "POST"])
@comprobar_login
def nueva_excursion():
    formulario = FormularioExcursion()
    mensaje = None

    if formulario.validate_on_submit():
        error_fechas = validar_fechas_excursion(
            formulario.fecha_inicio.data, formulario.fecha_fin.data
        )
        if error_fechas:
            mensaje = error_fechas
        else:
            excursion = {
                "id_excursion": obtener_siguiente_id(tabla_excursiones, "id_excursion"),
                "nombre": formulario.nombre.data,
                "descripcion": formulario.descripcion.data,
                "destino": formulario.destino.data,
                "fecha_inicio": formulario.fecha_inicio.data.isoformat(),
                "fecha_fin": formulario.fecha_fin.data.isoformat(),
                "precio": float(formulario.precio.data),
                "plazas_totales": formulario.plazas_totales.data,
                "plazas_disponibles": formulario.plazas_totales.data,
            }
            tabla_excursiones.insert_one(excursion)
            return redirect(url_for("listar_excursiones"))

    return render_template("excursion_nueva.html", form=formulario, mensaje=mensaje)


# -------------------------------
# INSCRIPCIONES (WEB)
# -------------------------------
@app.route("/inscripciones/listar")
def listar_inscripciones():
    inscripciones = list(tabla_inscripciones.find().sort("id_inscripcion", 1))
    return render_template("inscripciones_listar.html", inscripciones=inscripciones)


# alias para coincidir con la documentación (
# algunos documentos usan /inscripciones/lista en lugar de /listar)
@app.route("/inscripciones/lista")
def listar_inscripciones_alias():
    return redirect(url_for("listar_inscripciones"))


# también generamos alias de pagos por si el documento usa "lista"
@app.route("/pagos/lista")
def listar_pagos_alias():
    return redirect(url_for("listar_pagos"))


@app.route("/inscripciones/nueva", methods=["GET", "POST"])
@comprobar_login
def nueva_inscripcion():
    formulario = FormularioInscripcion()
    mensaje = None

    if formulario.validate_on_submit():
        id_alumno = formulario.id_alumno.data
        id_excursion = formulario.id_excursion.data

        alumno = tabla_alumnos.find_one({"id_alumno": id_alumno})
        excursion = tabla_excursiones.find_one({"id_excursion": id_excursion})

        if not alumno:
            mensaje = "El alumno indicado no existe"
        elif not excursion:
            mensaje = "La excursion indicada no existe"
        elif excursion["plazas_disponibles"] <= 0:
            mensaje = "No hay plazas disponibles para esta excursion"
        else:
            existente = tabla_inscripciones.find_one(
                {"id_alumno": id_alumno, "id_excursion": id_excursion}
            )
            if existente:
                mensaje = "El alumno ya esta inscrito en esta excursion"
            else:
                inscripcion = {
                    "id_inscripcion": obtener_siguiente_id(
                        tabla_inscripciones, "id_inscripcion"
                    ),
                    "id_alumno": id_alumno,
                    "id_excursion": id_excursion,
                    "fecha_inscripcion": date.today().isoformat(),
                    "estado_pago": "pendiente",
                }
                tabla_inscripciones.insert_one(inscripcion)
                tabla_excursiones.update_one(
                    {"id_excursion": id_excursion}, {"$inc": {"plazas_disponibles": -1}}
                )
                return redirect(url_for("listar_inscripciones"))

    return render_template("inscripcion_nueva.html", form=formulario, mensaje=mensaje)


# -------------------------------
# PAGOS (WEB)
# -------------------------------
@app.route("/pagos/listar")
def listar_pagos():
    pagos = list(tabla_pagos.find().sort("id_pago", 1))
    return render_template("pagos_listar.html", pagos=pagos)


@app.route("/pagos/nuevo", methods=["GET", "POST"])
@comprobar_login
def nuevo_pago():
    formulario = FormularioPago()
    mensaje = None

    if formulario.validate_on_submit():
        id_inscripcion = formulario.id_inscripcion.data
        inscripcion = tabla_inscripciones.find_one({"id_inscripcion": id_inscripcion})

        if not inscripcion:
            mensaje = "La inscripcion indicada no existe"
        else:
            pago = {
                "id_pago": obtener_siguiente_id(tabla_pagos, "id_pago"),
                "id_inscripcion": id_inscripcion,
                "fecha_pago": formulario.fecha_pago.data.isoformat(),
                "importe": float(formulario.importe.data),
                "metodo_pago": formulario.metodo_pago.data,
            }
            tabla_pagos.insert_one(pago)
            actualizar_estado_pago(id_inscripcion)
            return redirect(url_for("listar_pagos"))

    return render_template("pago_nuevo.html", form=formulario, mensaje=mensaje)


# -------------------------------
# API EXCURSIONES (US01 + US09)
# -------------------------------
@app.route("/api/excursiones", methods=["POST"])
def api_crear_excursion():
    data = request.get_json(silent=True) or {}
    campos_obligatorios = [
        "nombre",
        "destino",
        "fecha_inicio",
        "fecha_fin",
        "precio",
        "plazas_totales",
    ]

    for campo in campos_obligatorios:
        if campo not in data:
            return jsonify({"error": f"Falta el campo obligatorio: {campo}"}), 400

    try:
        error_fechas = validar_fechas_excursion(data["fecha_inicio"], data["fecha_fin"])
        if error_fechas:
            return jsonify({"error": error_fechas}), 400

        precio = float(data["precio"])
        plazas_totales = int(data["plazas_totales"])
        if precio <= 0 or plazas_totales <= 0:
            return jsonify({"error": "Precio y plazas_totales deben ser mayores que 0"}), 400
    except ValueError:
        return jsonify({"error": "Formato de datos invalido"}), 400

    excursion = {
        "id_excursion": obtener_siguiente_id(tabla_excursiones, "id_excursion"),
        "nombre": data["nombre"],
        "descripcion": data.get("descripcion", ""),
        "destino": data["destino"],
        "fecha_inicio": data["fecha_inicio"],
        "fecha_fin": data["fecha_fin"],
        "precio": precio,
        "plazas_totales": plazas_totales,
        "plazas_disponibles": plazas_totales,
    }
    tabla_excursiones.insert_one(excursion)
    return jsonify(serializar(excursion)), 201


@app.route("/api/excursiones", methods=["GET"])
def api_listar_excursiones():
    excursiones = [serializar(e) for e in tabla_excursiones.find().sort("id_excursion", 1)]
    return jsonify(excursiones), 200


@app.route("/api/excursiones/<int:id_excursion>", methods=["GET"])
def api_obtener_excursion(id_excursion):
    excursion = tabla_excursiones.find_one({"id_excursion": id_excursion})
    if not excursion:
        return jsonify({"error": "Excursion no encontrada"}), 404
    return jsonify(serializar(excursion)), 200


@app.route("/api/excursiones/<int:id_excursion>", methods=["PUT"])
def api_actualizar_excursion(id_excursion):
    excursion_actual = tabla_excursiones.find_one({"id_excursion": id_excursion})
    if not excursion_actual:
        return jsonify({"error": "Excursion no encontrada"}), 404

    data = request.get_json(silent=True) or {}
    datos_update = {}

    for campo in ["nombre", "descripcion", "destino"]:
        if campo in data:
            datos_update[campo] = data[campo]

    fecha_inicio = data.get("fecha_inicio", excursion_actual["fecha_inicio"])
    fecha_fin = data.get("fecha_fin", excursion_actual["fecha_fin"])
    error_fechas = validar_fechas_excursion(fecha_inicio, fecha_fin)
    if error_fechas:
        return jsonify({"error": error_fechas}), 400

    datos_update["fecha_inicio"] = fecha_inicio
    datos_update["fecha_fin"] = fecha_fin

    if "precio" in data:
        try:
            precio = float(data["precio"])
            if precio <= 0:
                return jsonify({"error": "El precio debe ser mayor que 0"}), 400
            datos_update["precio"] = precio
        except ValueError:
            return jsonify({"error": "Precio invalido"}), 400

    if "plazas_totales" in data:
        try:
            plazas_totales = int(data["plazas_totales"])
            if plazas_totales <= 0:
                return jsonify({"error": "Las plazas totales deben ser mayores que 0"}), 400

            ocupadas = excursion_actual["plazas_totales"] - excursion_actual["plazas_disponibles"]
            if plazas_totales < ocupadas:
                return jsonify({"error": "No puedes fijar plazas por debajo de las ya ocupadas"}), 400

            datos_update["plazas_totales"] = plazas_totales
            datos_update["plazas_disponibles"] = plazas_totales - ocupadas
        except ValueError:
            return jsonify({"error": "Plazas invalidas"}), 400

    tabla_excursiones.update_one({"id_excursion": id_excursion}, {"$set": datos_update})
    actualizada = tabla_excursiones.find_one({"id_excursion": id_excursion})
    return jsonify(serializar(actualizada)), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
