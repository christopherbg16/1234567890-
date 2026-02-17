from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timedelta

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='user')
    is_admin = db.Column(db.Boolean, default=False)
    profile_image = db.Column(db.LargeBinary, nullable=True)
    email = db.Column(db.String(255), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    reservations = db.relationship('Reservation', backref='user', lazy=True)

    def get_id(self):
        return str(self.id)


class Room(db.Model):
    __tablename__ = 'rooms'

    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.Integer, unique=True, nullable=False)
    price = db.Column(db.Float, nullable=False)
    type = db.Column(db.String(50), nullable=False)
    beds = db.Column(db.Integer, nullable=True)
    jacuzzi = db.Column(db.Boolean, default=False)
    image_data = db.Column(db.LargeBinary, nullable=True)

    # Relationships
    reservations = db.relationship('Reservation', backref='room', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'number': self.number,
            'price': self.price,
            'type': self.type,
            'beds': self.beds,
            'jacuzzi': self.jacuzzi
        }

    def info(self):
        if self.type == "Standard":
            return f"Room #{self.number} (Standard) - {self.beds} beds - {self.price} €"
        else:
            jac = "Yes" if self.jacuzzi else "No"
            return f"Room #{self.number} (Luxury) - Jacuzzi: {jac} - {self.price} €"


class Reservation(db.Model):
    __tablename__ = 'reservations'

    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=False)
    guest = db.Column(db.String(255), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    start_date = db.Column(db.Date, nullable=False)
    nights = db.Column(db.Integer, nullable=False)

    @property
    def end_date(self):
        return self.start_date + timedelta(days=self.nights)

    def info(self):
        return f"{self.guest} – Room #{self.room.number} – {self.start_date} to {self.end_date()} ({self.nights} nights)"


class Activity(db.Model):
    __tablename__ = 'activities'

    id = db.Column(db.Integer, primary_key=True)
    activity = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)