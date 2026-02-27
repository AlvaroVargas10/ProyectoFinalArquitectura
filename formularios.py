from wtforms import DateField, DecimalField, IntegerField, PasswordField, SelectField, StringField, SubmitField
from flask_wtf import FlaskForm
from wtforms.validators import DataRequired, Email, Length, NumberRange, Regexp


class FormularioLogin(FlaskForm):
    usuario = StringField("Usuario", validators=[DataRequired(), Length(min=3, max=40)])
    password = PasswordField("Contrasena", validators=[DataRequired(), Length(min=3, max=40)])
    enviar = SubmitField("Entrar")


class FormularioAlumno(FlaskForm):
    nombre = StringField("Nombre", validators=[DataRequired(), Length(min=2, max=60)])
    apellidos = StringField("Apellidos", validators=[DataRequired(), Length(min=2, max=100)])
    dni = StringField(
        "DNI",
        validators=[
            DataRequired(),
            Regexp(r"^[0-9]{8}[A-Za-z]$", message="Formato de DNI invalido (12345678A)"),
        ],
    )
    fecha_nacimiento = DateField("Fecha de nacimiento", format="%Y-%m-%d", validators=[DataRequired()])
    curso = StringField("Curso", validators=[DataRequired(), Length(min=1, max=30)])
    telefono = StringField(
        "Telefono",
        validators=[DataRequired(), Regexp(r"^[0-9]{9}$", message="Telefono invalido (9 digitos)")],
    )
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    enviar = SubmitField("Guardar alumno")


class FormularioExcursion(FlaskForm):
    nombre = StringField("Nombre", validators=[DataRequired(), Length(min=3, max=120)])
    descripcion = StringField("Descripcion", validators=[Length(max=250)])
    destino = StringField("Destino", validators=[DataRequired(), Length(min=2, max=120)])
    fecha_inicio = DateField("Fecha inicio", format="%Y-%m-%d", validators=[DataRequired()])
    fecha_fin = DateField("Fecha fin", format="%Y-%m-%d", validators=[DataRequired()])
    precio = DecimalField("Precio", validators=[DataRequired(), NumberRange(min=0.01)])
    plazas_totales = IntegerField("Plazas totales", validators=[DataRequired(), NumberRange(min=1)])
    enviar = SubmitField("Guardar excursion")


class FormularioInscripcion(FlaskForm):
    id_alumno = IntegerField("ID Alumno", validators=[DataRequired(), NumberRange(min=1)])
    id_excursion = IntegerField("ID Excursion", validators=[DataRequired(), NumberRange(min=1)])
    enviar = SubmitField("Crear inscripcion")


class FormularioPago(FlaskForm):
    id_inscripcion = IntegerField("ID Inscripcion", validators=[DataRequired(), NumberRange(min=1)])
    fecha_pago = DateField("Fecha pago", format="%Y-%m-%d", validators=[DataRequired()])
    importe = DecimalField("Importe", validators=[DataRequired(), NumberRange(min=0.01)])
    metodo_pago = SelectField(
        "Metodo de pago",
        choices=[
            ("tarjeta", "Tarjeta"),
            ("transferencia", "Transferencia"),
            ("efectivo", "Efectivo"),
        ],
        validators=[DataRequired()],
    )
    enviar = SubmitField("Registrar pago")
