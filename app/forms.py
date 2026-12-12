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


# ---------------------------------------------------------------- Fatura ve işlem formları

from datetime import date  # noqa: E402
from decimal import Decimal, InvalidOperation  # noqa: E402

from flask_wtf.file import FileField  # noqa: E402
from wtforms import DateField, DateTimeLocalField, SelectField, TextAreaField  # noqa: E402
from wtforms.validators import Optional  # noqa: E402

from .config import CHANNELS, INVOICE_TYPES  # noqa: E402

MAX_AMOUNT = Decimal("10000000")


def parse_amount(text) -> Decimal | None:
    """'1.234,56' / '1234,56' / '1234.56' → Decimal('1234.56'). Geçersizse None (float kullanılmaz)."""
    if text is None:
        return None
    raw = str(text).strip().replace("₺", "").replace("TL", "").replace(" ", "")
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    else:
        raw = raw.replace(",", ".")
    try:
        value = Decimal(raw).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None
    if not value.is_finite() or value <= 0 or value >= MAX_AMOUNT:
        return None
    return value


class MoneyField(StringField):
    """Türkçe ondalık virgülü kabul eden, Decimal üreten tutar alanı."""

    def process_formdata(self, valuelist):
        super().process_formdata(valuelist)
        self.decimal = parse_amount(self.data)

    def pre_validate(self, form):
        if self.data and getattr(self, "decimal", None) is None:
            raise ValidationError("Geçerli bir tutar girin (ör. 1250,50). Tutar 0'dan büyük olmalı.")

    def _value(self):
        if isinstance(self.data, Decimal):
            return f"{self.data:.2f}".replace(".", ",")
        return super()._value()


class InvoiceForm(FlaskForm):
    invoice_type = SelectField("Fatura türü", choices=list(INVOICE_TYPES.items()))
    provider = StringField("Sağlayıcı", validators=[DataRequired(), Length(max=128)])
    subscriber_no = StringField("Abone numarası", validators=[
        Optional(), Length(max=32), Regexp(r"^[A-Za-z0-9-]+$", message="Sadece harf, rakam ve tire.")])
    amount = MoneyField("Tutar (₺)", validators=[DataRequired()])
    period = StringField("Dönem (YYYY-AA)", validators=[
        DataRequired(), Regexp(r"^20\d{2}-(0[1-9]|1[0-2])$", message="Dönem YYYY-AA biçiminde olmalı.")])
    issue_date = DateField("Düzenlenme tarihi", validators=[DataRequired()], default=date.today)
    due_date = DateField("Son ödeme tarihi", validators=[DataRequired()])
    notes = TextAreaField("Notlar", validators=[Optional(), Length(max=1000)])
    attachment = FileField("Ek (PDF/PNG/JPG, en fazla 5 MB)")
    submit = SubmitField("Kaydet")

    def validate_due_date(self, field):
        if self.issue_date.data and field.data and field.data < self.issue_date.data:
            raise ValidationError("Son ödeme tarihi düzenlenme tarihinden önce olamaz.")


class TransactionForm(FlaskForm):
    type = SelectField("Tür", choices=[("expense", "Gider"), ("income", "Gelir")])
    category_id = SelectField("Kategori", coerce=int)
    amount = MoneyField("Tutar (₺)", validators=[DataRequired()])
    occurred_at = DateTimeLocalField("Tarih ve saat", format="%Y-%m-%dT%H:%M", validators=[DataRequired()])
    description = StringField("Açıklama", validators=[Optional(), Length(max=255)])
    merchant = StringField("İşyeri / alıcı", validators=[Optional(), Length(max=128)])
    channel = SelectField("Kanal", choices=list(CHANNELS.items()))
    city = StringField("Şehir", validators=[Optional(), Length(max=64)])
    submit = SubmitField("Kaydet")


class CsvImportForm(FlaskForm):
    file = FileField("CSV dosyası", validators=[DataRequired(message="Bir CSV dosyası seçin.")])
    submit = SubmitField("İçe aktar")
