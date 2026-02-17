from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, IntegerField, FloatField, SelectField, BooleanField, DateField, FileField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, NumberRange
from flask_wtf.file import FileAllowed

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=255)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])

class RoomForm(FlaskForm):
    number = IntegerField('Room Number', validators=[DataRequired()])
    price = FloatField('Price per Night (€)', validators=[DataRequired()])
    type = SelectField('Room Type', choices=[('Standard', 'Standard'), ('Luxury', 'Luxury')], validators=[DataRequired()])
    beds = IntegerField('Number of Beds (for Standard)', validators=[NumberRange(min=0)])
    jacuzzi = SelectField('Jacuzzi (for Luxury)', choices=[('n', 'No'), ('y', 'Yes')])
    image = FileField('Room Image', validators=[FileAllowed(['jpg', 'jpeg', 'png', 'gif'], 'Images only!')])

class ReservationForm(FlaskForm):
    guest = StringField('Guest Name', validators=[DataRequired()])
    start_date = DateField('Check-in Date', validators=[DataRequired()])
    nights = IntegerField('Number of Nights', validators=[DataRequired(), NumberRange(min=1, max=30)])
    room_id = SelectField('Select Room', coerce=int, validators=[DataRequired()])

class ProfileForm(FlaskForm):
    email = StringField('Email', validators=[Email(), Length(max=255)])
    phone = StringField('Phone', validators=[Length(max=20)])
    current_password = PasswordField('Current Password')
    new_password = PasswordField('New Password', validators=[Length(min=6)])
    confirm_password = PasswordField('Confirm New Password', validators=[EqualTo('new_password')])
    profile_image = FileField('Profile Photo', validators=[FileAllowed(['jpg', 'jpeg', 'png', 'gif'], 'Images only!')])

class SearchRoomsForm(FlaskForm):
    start_date = DateField('Check-in Date', validators=[DataRequired()])
    nights = IntegerField('Number of Nights', validators=[DataRequired(), NumberRange(min=1, max=30)])