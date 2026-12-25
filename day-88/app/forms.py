"""Formulários do site (Flask-WTF + WTForms): cadastro de cafés e troca de foto."""
from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectChoice, SelectField, StringField, SubmitField, ValidationError
from wtforms.validators import URL, DataRequired, Length, Optional

from . import services

SEAT_CHOICES = [
    SelectChoice("0-10", "0 a 10 lugares"),
    SelectChoice("10-20", "10 a 20 lugares"),
    SelectChoice("20-30", "20 a 30 lugares"),
    SelectChoice("30-40", "30 a 40 lugares"),
    SelectChoice("40-50", "40 a 50 lugares"),
    SelectChoice("50+", "Mais de 50 lugares"),
]


class CafeForm(FlaskForm):
    class Meta(FlaskForm.Meta):
        # Mensagens de erro em português (traduções que já vêm com o WTForms)
        locales = ["pt_BR", "pt"]

    name = StringField("Nome do café", validators=[DataRequired(), Length(max=250)])
    map_url = StringField(
        "Link do Google Maps",
        validators=[DataRequired(), URL(), Length(max=500)],
        description="No Google Maps, abra o café, clique em Compartilhar e copie o link.",
    )
    img_url = StringField(
        "Link de uma foto",
        validators=[DataRequired(), URL(), Length(max=500)],
        description=(
            "Clique com o botão direito na foto e escolha Copiar endereço da imagem. "
            "O site copia a foto inteira e a mostra na lista. Se ela não puder ser copiada, "
            "o café fica com o desenho padrão até você trocar a foto."
        ),
    )
    loc = StringField(
        "Bairro ou região",
        validators=[DataRequired(), Length(max=250)],
        description="Só o bairro ou a região, por exemplo: Peckham. Não use o endereço completo.",
    )
    seats = SelectField("Quantidade de lugares", choices=SEAT_CHOICES, validators=[DataRequired()])
    coffee_price = StringField(
        "Preço de um café preto",
        validators=[Optional(), Length(max=250)],
        description="Exemplo: £2.50 (opcional)",
    )
    sockets = BooleanField("Tem tomadas")
    toilet = BooleanField("Tem banheiro")
    wifi = BooleanField("Tem Wi-Fi")
    calls = BooleanField("Pode fazer ligações")
    submit = SubmitField("Adicionar café")

    def validate_name(self, field):
        if services.name_exists(field.data):
            raise ValidationError("Já existe um café com esse nome.")


class TrocarFotoForm(FlaskForm):
    class Meta(FlaskForm.Meta):
        locales = ["pt_BR", "pt"]

    img_url = StringField(
        "Novo link da foto",
        validators=[DataRequired(), URL(), Length(max=500)],
        description="No Google Maps, clique com o botão direito na foto e escolha Copiar endereço da imagem.",
    )
    submit = SubmitField("Salvar foto")
