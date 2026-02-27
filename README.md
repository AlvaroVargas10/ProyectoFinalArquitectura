# Gestion de Excursiones Escolares (Flask + MongoDB)

Proyecto completo basado en los enunciados:
- Entidades: Alumno, Excursion, Inscripcion, Pago
- Validaciones de fechas (US09)
- Registro y gestion de excursiones (US01)
- Login con rutas privadas

## Requisitos
- Python 3.10+
- MongoDB 6.0+ (o Docker)

## Instalacion
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

## Ejecucion
```bash
python app.py
```

Abre: `http://127.0.0.1:5000`

## Credenciales iniciales
- usuario: `admin`
- password: `admin123`

Se crea automaticamente si la coleccion `usuarios` esta vacia.

## Endpoints API de excursiones
- `POST /api/excursiones`
- `GET /api/excursiones`
- `GET /api/excursiones/<id>`
- `PUT /api/excursiones/<id>`

## Funcionalidades web adicionales
- Listado y búsqueda rápida de alumnos (`/alumnos/listar` acepta `?q=`)  
  (US08: filtra por nombre, apellidos o DNI)
- Interfaces completas para crear alumnos, excursiones, inscripciones y pagos
- Cálculo y mantenimiento automático del estado de pago

## Ejecucion con Docker Compose
```bash
docker compose up --build
```

La app queda en:
- `http://localhost:5000`
- `http://localhost:8081` (mongo-express)

Servicios levantados:
- `app` (Flask)
- `mongo` (MongoDB)
- `mongo-express` (GUI de MongoDB)

Credenciales mongo-express:
- usuario: `mongoexpressuser`
- password: `mongoexpresspass`
