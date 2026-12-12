"""Flask-WTF formları. Her form otomatik olarak CSRF token'ı içerir (G6)."""
from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, Length, Regexp, ValidationError

from .security.passwords import validate_password

USERNAME_PATTERN = r"^[A-Za-z0-9_.-]+$"


class LoginForm(FlaskForm):
    username = StringField("Kullanıcı adı", validators=[DataRequired(), Length(max=64)])
    password = PasswordField("Parola", validators=[DataRequired(), Length(max=256)])
    submit = SubmitField("Giriş yap")


class TotpForm(FlaskForm):
    code = StringField("Doğrulama kodu", validators=[DataRequired(), Length(min=6, max=7)],
                       render_kw={"autocomplete": "one-time-code", "inputmode": "numeric"})
    submit = SubmitField("Doğrula")


class StrongPasswordMixin:
    def _check_policy(self, field, username: str | None):
        errors = validate_password(field.data or "", username)
        if errors:
            raise ValidationError(" ".join(errors))


class RegisterForm(StrongPasswordMixin, FlaskForm):
    username = StringField("Kullanıcı adı", validators=[
        DataRequired(), Length(min=3, max=32),
        Regexp(USERNAME_PATTERN, message="Sadece harf, rakam, nokta, alt çizgi ve tire kullanılabilir.")])
    email = EmailField("E-posta", validators=[DataRequired(), Regexp(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", message="Geçerli bir e-posta adresi girin."), Length(max=255)])
    password = PasswordField("Parola", validators=[DataRequired(), Length(max=256)])
    confirm = PasswordField("Parola (tekrar)", validators=[DataRequired(), EqualTo("password", "Parolalar eşleşmiyor.")])
    submit = SubmitField("Kayıt ol")

    def validate_password(self, field):
        self._check_policy(field, self.username.data)


class ChangePasswordForm(StrongPasswordMixin, FlaskForm):
    current_password = PasswordField("Mevcut parola", validators=[DataRequired(), Length(max=256)])
    new_password = PasswordField("Yeni parola", validators=[DataRequired(), Length(max=256)])
    confirm = PasswordField("Yeni parola (tekrar)",
                            validators=[DataRequired(), EqualTo("new_password", "Parolalar eşleşmiyor.")])
    submit = SubmitField("Parolayı değiştir")

    def __init__(self, username: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._username = username

    def validate_new_password(self, field):
        self._check_policy(field, self._username)


class EnableTotpForm(FlaskForm):
    code = StringField("Uygulamadaki 6 haneli kod", validators=[DataRequired(), Length(min=6, max=7)],
                       render_kw={"autocomplete": "one-time-code", "inputmode": "numeric"})
    submit = SubmitField("2FA'yı etkinleştir")


class DisableTotpForm(FlaskForm):
    password = PasswordField("Parolanız", validators=[DataRequired(), Length(max=256)])
    code = StringField("2FA kodu", validators=[DataRequired(), Length(min=6, max=7)])
    submit = SubmitField("2FA'yı kapat")


class ConfirmForm(FlaskForm):
    """Sadece CSRF token'ı taşıyan basit POST formu (sil, onayla vb.)."""
    submit = SubmitField("Onayla")
